"""
Flow Executor Service — Phase 6 (New Builder Direction).

Orchestrates a `flow_definition` attached to an Intent. Each flow is a list
of nodes ({id, type, config, next, branches}) plus a `start_id`. The
executor walks nodes synchronously per turn, persisting `flow_state` on
the conversation so multi-turn ASKs resume cleanly.

Backwards compatible:
    • Intents without `flow_definition.nodes` continue to use the legacy
      route_type dispatch in chatbots_api.chat_with_bot. The executor is
      called only when `flow_definition.nodes` is non-empty.

Reuses existing services:
    • semantic_retrieval_service       (Search Knowledge node)
    • action_executor_service          (Webhook + CRM Create/Update nodes
                                        — by binding to chatbot_actions
                                        rows when configured)
    • crm_action_handlers              (CRM Lookup node)
    • handoff_service                  (Route/Escalate node)

Node types supported (12):
    start, send_message, ask_field, check_condition,
    crm_lookup, crm_create, crm_update,
    search_knowledge, webhook, book_meeting, route_escalate, end.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Node-type vocabulary
N_START = "start"
N_SEND_MESSAGE = "send_message"
N_ASK_FIELD = "ask_field"
N_CHECK_CONDITION = "check_condition"
N_CRM_LOOKUP = "crm_lookup"
N_CRM_CREATE = "crm_create"
N_CRM_UPDATE = "crm_update"
N_SEARCH_KNOWLEDGE = "search_knowledge"
N_WEBHOOK = "webhook"
N_BOOK_MEETING = "book_meeting"
N_ROUTE_ESCALATE = "route_escalate"
N_END = "end"

ALL_NODE_TYPES = {
    N_START, N_SEND_MESSAGE, N_ASK_FIELD, N_CHECK_CONDITION,
    N_CRM_LOOKUP, N_CRM_CREATE, N_CRM_UPDATE,
    N_SEARCH_KNOWLEDGE, N_WEBHOOK, N_BOOK_MEETING,
    N_ROUTE_ESCALATE, N_END,
}

# Hard cap on nodes traversed per turn (defends against bad authoring).
MAX_NODES_PER_TURN = 25

# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────


def _format_template(text: str, variables: Dict[str, Any]) -> str:
    """Replace `{{var}}` placeholders. Missing vars → blank."""
    if not text:
        return ""
    def repl(m):
        key = m.group(1).strip()
        v = variables.get(key)
        return "" if v is None else str(v)
    return re.sub(r"\{\{\s*([\w\.]+)\s*\}\}", repl, text)


def _node_by_id(flow: Dict[str, Any], nid: str) -> Optional[Dict[str, Any]]:
    for n in flow.get("nodes", []) or []:
        if n.get("id") == nid:
            return n
    return None


def _start_node(flow: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    sid = flow.get("start_id")
    if sid:
        n = _node_by_id(flow, sid)
        if n:
            return n
    for n in flow.get("nodes", []) or []:
        if n.get("type") == N_START:
            return n
    nodes = flow.get("nodes") or []
    return nodes[0] if nodes else None


def _next_node_id(node: Dict[str, Any]) -> Optional[str]:
    return node.get("next")


def _eval_condition(cond: Dict[str, Any], vars_: Dict[str, Any]) -> bool:
    """Evaluate a single condition ({var, op, value})."""
    var = cond.get("var") or cond.get("variable")
    op = (cond.get("op") or "exists").lower()
    val = cond.get("value")
    actual = vars_.get(var) if var else None
    if op == "exists":
        return actual not in (None, "", [])
    if op == "not_exists":
        return actual in (None, "", [])
    if op in ("eq", "equals"):
        return str(actual) == str(val)
    if op in ("ne", "not_equals"):
        return str(actual) != str(val)
    if op == "contains":
        return val is not None and val in (actual or "")
    return False


def _branch_target(node: Dict[str, Any], vars_: Dict[str, Any]) -> Optional[str]:
    """For check_condition nodes — return the next id based on branches."""
    branches = node.get("branches") or []
    for b in branches:
        if _eval_condition(b, vars_):
            return b.get("next")
    return node.get("default_next") or _next_node_id(node)


# ──────────────────────────────────────────────────────────────────────
# CRM field mapping — translate chatbot-collected variables → CRM fields
# ──────────────────────────────────────────────────────────────────────

# Object → CRM action_type
CRM_OBJECT_ACTION_MAP = {
    "lead":    "create_lead",
    "contact": "create_contact",
    "ticket":  "create_ticket",
}

# Object → list of CRM field codes that can be marked required.
# (Used purely to validate that `required_fields` configured on a node
#  references real CRM fields — not to enforce hard-coded business rules.)
CRM_OBJECT_FIELDS = {
    "lead":    {"first_name", "last_name", "email", "phone", "company",
                "job_title", "industry", "lead_source", "status", "city",
                "country", "state", "postal_code", "website", "description",
                "notes"},
    "contact": {"first_name", "last_name", "email", "phone", "job_title",
                "city", "country", "notes"},
    "ticket":  {"subject", "description", "priority", "status", "category",
                "requester_email", "requester_name"},
}


def _resolve_crm_payload(cfg: Dict[str, Any],
                         variables: Dict[str, Any]) -> Dict[str, Any]:
    """Resolve a CRM payload from a node's config.

    Two modes — they merge, with explicit mapping winning over auto-pass:

    1. **Configured field_mapping** (recommended).
       cfg["field_mapping"] = {"first_name": "{{customer_first_name}}",
                               "email":      "{{customer_email}}"}
       Each value is a `{{var}}`-template rendered against the live
       conversation variables.

    2. **Auto-pass** (back-compat).
       Any variable whose name *exactly* matches a CRM field (e.g.
       a flow that asked for `first_name`/`last_name`/`email` directly)
       is passed through unchanged.
    """
    out: Dict[str, Any] = {}

    # Auto-pass: variable names that already match CRM field codes
    for k, v in (variables or {}).items():
        if v in (None, ""):
            continue
        out[k] = v

    # Explicit mapping — overrides any auto-pass collision
    mapping = cfg.get("field_mapping") or {}
    for crm_field, source in mapping.items():
        if isinstance(source, str):
            value = _format_template(source, variables).strip()
            if value:
                out[crm_field] = value
        elif source is not None:
            out[crm_field] = source

    return out


def _validate_crm_required(payload: Dict[str, Any],
                           required_fields: List[str]) -> List[str]:
    """Return the list of required field codes that are missing/blank."""
    missing: List[str] = []
    for f in required_fields or []:
        v = payload.get(f)
        if v in (None, "") or (isinstance(v, str) and not v.strip()):
            missing.append(f)
    return missing


# ──────────────────────────────────────────────────────────────────────
# State helpers
# ──────────────────────────────────────────────────────────────────────


async def _persist_state(db, conversation_id: str, patch: Dict[str, Any],
                         conv_collection: str = "chatbot_conversations"):
    if not patch:
        return
    await db[conv_collection].update_one(
        {"id": conversation_id}, {"$set": patch},
    )


async def _push_event(db, conversation_id: str, event: Dict[str, Any],
                      conv_collection: str = "chatbot_conversations"):
    await db[conv_collection].update_one(
        {"id": conversation_id},
        {"$push": {"flow_event_log": {**event, "at": datetime.now(timezone.utc).isoformat()}}},
    )


# ──────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────


async def start_or_resume_flow(
    db,
    *,
    bot: Dict[str, Any],
    conversation: Dict[str, Any],
    intent: Dict[str, Any],
    user_message: str,
    conv_collection: str = "chatbot_conversations",
) -> Dict[str, Any]:
    """Entry point. Decides whether this is a fresh start or a resume.

    Returns a dict with at minimum:
        { "message": str | None, "ended": bool, "metadata": dict }
    """
    flow = (intent or {}).get("flow_definition") or {}
    nodes = flow.get("nodes") or []
    if not nodes:
        return {"message": None, "ended": False, "metadata": {"reason": "no_flow"}}

    state = conversation.get("flow_state") or {}
    variables: Dict[str, Any] = {**(conversation.get("collected_data") or {}),
                                 **(state.get("variables") or {})}

    # Fresh start when no state OR state references a different intent.
    if not state or state.get("intent_id") != intent.get("id"):
        start = _start_node(flow)
        if not start:
            return {"message": None, "ended": True, "metadata": {"reason": "no_start"}}
        state = {
            "intent_id": intent.get("id"),
            "current_node_id": start.get("id"),
            "awaiting_field": None,
            "variables": variables,
        }

    # If we paused on an ask_field, capture the user's reply into the var.
    if state.get("awaiting_field"):
        slot = state["awaiting_field"]
        var_name = slot.get("variable")
        if var_name:
            variables[var_name] = (user_message or "").strip()
            state["variables"] = variables
        state["awaiting_field"] = None
        # Advance past the ask node
        ask_node = _node_by_id(flow, state["current_node_id"])
        nxt = _next_node_id(ask_node) if ask_node else None
        state["current_node_id"] = nxt

    return await _walk(
        db, bot=bot, conversation=conversation, flow=flow, state=state,
        intent=intent, user_message=user_message,
        conv_collection=conv_collection,
    )


async def _walk(
    db, *, bot, conversation, flow, state, intent, user_message,
    conv_collection: str = "chatbot_conversations",
) -> Dict[str, Any]:
    """Walk forward through the flow until we hit an output (ask/end/route)."""
    from .semantic_retrieval_service import semantic_retrieve
    from .action_executor_service import execute_action
    from .handoff_service import create_handoff_event, LIVE

    bot_id = bot["id"]
    tenant_id = bot["tenant_id"]
    conversation_id = conversation["id"]
    variables: Dict[str, Any] = state.get("variables") or {}
    out_messages: List[str] = []
    metadata: Dict[str, Any] = {"intent": intent.get("name"), "nodes_executed": []}

    steps = 0
    while steps < MAX_NODES_PER_TURN:
        steps += 1
        nid = state.get("current_node_id")
        if not nid:
            break
        node = _node_by_id(flow, nid)
        if not node:
            metadata["nodes_executed"].append({"id": nid, "missing": True})
            break
        ntype = node.get("type")
        cfg = node.get("config") or {}
        metadata["nodes_executed"].append({"id": nid, "type": ntype})

        if ntype == N_START:
            state["current_node_id"] = _next_node_id(node)
            continue

        if ntype == N_SEND_MESSAGE:
            text = _format_template(cfg.get("text") or "", variables)
            if text:
                out_messages.append(text)
            state["current_node_id"] = _next_node_id(node)
            continue

        if ntype == N_ASK_FIELD:
            var_name = cfg.get("variable") or cfg.get("name")
            prompt = _format_template(
                cfg.get("prompt") or f"Could you share your {var_name}?",
                variables,
            )
            # If we already have it AND skip_if_known, advance immediately.
            if cfg.get("skip_if_known") and variables.get(var_name):
                state["current_node_id"] = _next_node_id(node)
                continue
            # Pause here. Persist state and emit the ask.
            state["awaiting_field"] = {"variable": var_name, "type": cfg.get("type", "text")}
            await _persist_state(db, conversation_id, {
                "flow_state": state,
                "collected_data": variables,
            }, conv_collection=conv_collection)
            return {
                "message": prompt,
                "ended": False,
                "metadata": {**metadata, "awaiting": var_name},
                "out_messages": out_messages + [prompt] if out_messages else [prompt],
            }

        if ntype == N_CHECK_CONDITION:
            target = _branch_target(node, variables)
            state["current_node_id"] = target
            continue

        if ntype == N_SEARCH_KNOWLEDGE:
            query = _format_template(cfg.get("query") or user_message or "", variables)
            top_k = int(cfg.get("top_k") or 4)
            try:
                results = await semantic_retrieve(
                    db, tenant_id=tenant_id, bot_id=bot_id,
                    query=query, top_k=top_k,
                )
            except Exception as exc:
                logger.warning("flow:search_knowledge failed: %s", exc)
                results = []
            variables["last_knowledge_results"] = results or []
            metadata.setdefault("knowledge_hits", []).append(len(results or []))
            state["current_node_id"] = _next_node_id(node)
            continue

        if ntype in (N_CRM_LOOKUP, N_CRM_CREATE, N_CRM_UPDATE, N_WEBHOOK):
            # Bind to a chatbot_actions row when an action_id is configured.
            # Otherwise execute inline using the node config.
            action_id = cfg.get("action_id")
            action_doc = None
            if action_id:
                action_doc = await db.chatbot_actions.find_one(
                    {"id": action_id, "tenant_id": tenant_id, "bot_id": bot_id},
                    {"_id": 0},
                )

            # Resolve CRM object_type → action_type for create nodes,
            # honouring per-node configurable mapping (lead/contact/ticket).
            if not action_doc:
                if ntype == N_CRM_CREATE:
                    object_type = (cfg.get("object_type") or "lead").lower()
                    inline_action_type = (
                        cfg.get("action_type")
                        or CRM_OBJECT_ACTION_MAP.get(object_type, "create_lead")
                    )
                else:
                    _action_type_map = {
                        N_CRM_LOOKUP: "create_lead",   # placeholder — resolves
                        N_CRM_UPDATE: "update_lead",
                        N_WEBHOOK: "webhook",
                    }
                    inline_action_type = (
                        cfg.get("action_type")
                        or _action_type_map.get(ntype, "webhook")
                    )
                action_doc = {
                    "id": f"inline-{node.get('id')}",
                    "name": cfg.get("label") or ntype,
                    "action_type": inline_action_type,
                    "config": cfg.get("action_config") or cfg,
                    "enabled": True,
                }

            # Build the runtime payload — for CRM create/update, resolve
            # `field_mapping` against live variables and validate required
            # fields BEFORE invoking the action.
            if ntype in (N_CRM_CREATE, N_CRM_UPDATE):
                resolved_payload = _resolve_crm_payload(cfg, variables)
                # Lookups by id need the id passed through unchanged.
                for id_key in ("lead_id", "record_id", "id"):
                    if variables.get(id_key) and id_key not in resolved_payload:
                        resolved_payload[id_key] = variables[id_key]
                required_fields = list(cfg.get("required_fields") or [])
                missing = _validate_crm_required(resolved_payload, required_fields)
                if missing:
                    outcome = {
                        "success": False,
                        "status": 400,
                        "error": "missing_required_fields",
                        "missing_fields": missing,
                        "required_fields": required_fields,
                        "summary": (
                            f"Cannot {ntype.replace('crm_','')} "
                            f"{cfg.get('object_type', 'record')}: "
                            f"missing required field(s) {', '.join(missing)}."
                        ),
                        "response_summary": (
                            "Validation failed: missing "
                            + ", ".join(missing)
                        ),
                    }
                    metadata.setdefault("actions", []).append({
                        "node": node.get("id"), "type": ntype,
                        "success": False,
                        "error": "missing_required_fields",
                        "missing_fields": missing,
                    })
                    variables[f"{node.get('id')}.success"] = False
                    variables[f"{node.get('id')}.error"] = "missing_required_fields"
                    variables[f"{node.get('id')}.missing_fields"] = missing
                    if cfg.get("on_failure"):
                        state["current_node_id"] = cfg["on_failure"]
                    else:
                        state["current_node_id"] = _next_node_id(node)
                    continue
                extra_payload = {**resolved_payload, "user_message": user_message}
            else:
                extra_payload = {**variables, "user_message": user_message}

            try:
                outcome = await execute_action(
                    db, action=action_doc,
                    tenant_id=tenant_id, bot_id=bot_id,
                    conversation_id=conversation_id,
                    extra_payload=extra_payload,
                )
            except Exception as exc:
                logger.warning("flow:%s failed: %s", ntype, exc)
                outcome = {"success": False, "error": str(exc)}
            # Bind output variables
            if isinstance(outcome.get("data"), dict):
                for k, v in outcome["data"].items():
                    variables[f"{ntype}.{k}"] = v
            if outcome.get("record_id"):
                variables[f"{node.get('id')}.record_id"] = outcome["record_id"]
            variables[f"{node.get('id')}.success"] = bool(outcome.get("success"))
            metadata.setdefault("actions", []).append({
                "node": node.get("id"), "type": ntype,
                "success": outcome.get("success"),
                "record_id": outcome.get("record_id"),
                "error": outcome.get("error"),
            })
            # Branch on success/failure if the node defines those
            if cfg.get("on_success") and outcome.get("success"):
                state["current_node_id"] = cfg["on_success"]
            elif cfg.get("on_failure") and not outcome.get("success"):
                state["current_node_id"] = cfg["on_failure"]
            else:
                state["current_node_id"] = _next_node_id(node)
            continue

        if ntype == N_BOOK_MEETING:
            # Stub MVP: render a confirmation message; deeper Booking API
            # integration is deferred to the next pass.
            label = cfg.get("confirmation_message") or (
                "Your meeting has been requested. We'll send a confirmation by email."
            )
            out_messages.append(_format_template(label, variables))
            metadata.setdefault("actions", []).append({
                "node": node.get("id"), "type": ntype, "success": True, "stubbed": True,
            })
            state["current_node_id"] = _next_node_id(node)
            continue

        if ntype == N_ROUTE_ESCALATE:
            handoff_type = (cfg.get("handoff_type") or LIVE)
            rendered_reason = _format_template(cfg.get("reason") or "", variables) or None
            # Persist live variables BEFORE handoff_service reads the
            # conversation — otherwise variables captured this turn (e.g.
            # the most recent ask_field reply) are absent from the
            # snapshot.
            await _persist_state(db, conversation_id, {
                "collected_data": variables,
            }, conv_collection=conv_collection)
            try:
                event = await create_handoff_event(
                    db, tenant_id=tenant_id, bot_id=bot_id,
                    conversation_id=conversation_id,
                    handoff_type=handoff_type,
                    intent_detected=intent.get("name"),
                    priority=cfg.get("priority") or "normal",
                    reason=rendered_reason,
                    conv_collection=conv_collection,
                )
            except Exception as exc:
                logger.warning("flow:route_escalate failed: %s", exc)
                event = {"id": None, "error": str(exc)}
            scripted = _format_template(
                cfg.get("scripted_response")
                or "I'll connect you with a human agent. Please hold.",
                variables,
            )
            out_messages.append(scripted)
            metadata["handoff_event_id"] = event.get("id")
            metadata["handoff_type"] = handoff_type
            await _persist_state(db, conversation_id, {
                "flow_state": None,
                "collected_data": variables,
                "handoff_requested": True,
            }, conv_collection=conv_collection)
            return {
                "message": scripted,
                "ended": True,
                "metadata": metadata,
                "out_messages": out_messages,
                "requires_handoff": True,
            }

        if ntype == N_END:
            closing = _format_template(cfg.get("closing_message") or "", variables)
            if closing:
                out_messages.append(closing)
            await _persist_state(db, conversation_id, {
                "flow_state": None,
                "collected_data": variables,
            }, conv_collection=conv_collection)
            return {
                "message": closing or (out_messages[-1] if out_messages else None),
                "ended": True,
                "metadata": metadata,
                "out_messages": out_messages,
            }

        # Unknown node — break out safely
        metadata["nodes_executed"][-1]["unknown_type"] = True
        break

    # Reached step cap or fell off the end without explicit End/Ask — persist.
    await _persist_state(db, conversation_id, {
        "flow_state": state if state.get("current_node_id") else None,
        "collected_data": variables,
    }, conv_collection=conv_collection)
    return {
        "message": out_messages[-1] if out_messages else None,
        "ended": not state.get("current_node_id"),
        "metadata": metadata,
        "out_messages": out_messages,
    }


# ──────────────────────────────────────────────────────────────────────
# AI flow generation
# ──────────────────────────────────────────────────────────────────────


def empty_flow() -> Dict[str, Any]:
    """Skeleton flow used when an intent is first promoted to flow mode."""
    start_id = "n-start"
    end_id = "n-end"
    return {
        "start_id": start_id,
        "nodes": [
            {"id": start_id, "type": N_START, "next": end_id},
            {"id": end_id, "type": N_END, "config": {"closing_message": ""}},
        ],
    }


def validate_flow(flow: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Light validation — used by save and AI-generated flows."""
    errors: List[str] = []
    nodes = flow.get("nodes") or []
    ids = {n.get("id") for n in nodes}
    if not nodes:
        errors.append("flow has no nodes")
    if flow.get("start_id") and flow.get("start_id") not in ids:
        errors.append("start_id references unknown node")
    for n in nodes:
        if n.get("type") not in ALL_NODE_TYPES:
            errors.append(f"unknown node type: {n.get('type')}")
        if n.get("next") and n["next"] not in ids:
            errors.append(f"node {n.get('id')} references unknown next={n['next']}")
    return (not errors), errors
