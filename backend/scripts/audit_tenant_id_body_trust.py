#!/usr/bin/env python3
"""
Pydantic body-model `tenant_id` audit (Round 1 follow-up).

Catches the second class of tenant-id trust vulnerabilities: handlers
that read `tenant_id` from a Pydantic *body model* instead of from the
JWT. Examples:

    class CreateThingRequest(BaseModel):
        tenant_id: str
        ...

    @router.post("/things")
    async def create_thing(request: CreateThingRequest):
        await service.create(request.tenant_id, ...)   # ⚠ trusts client

Strategy
--------
1.  AST-walk every `*.py` file under `backend/modules/` and
    `backend/shared/services/`.
2.  Identify classes that inherit (directly or transitively in this
    file's text) from `BaseModel` *and* declare a `tenant_id` field.
3.  Identify route handlers (functions decorated with `@router.<verb>`)
    whose signature uses one of those classes as a parameter type.
4.  Cross-reference: each (handler, body-model-class) pair is emitted
    as a finding.

Output
------
* JSON: `/app/test_reports/tenant_id_body_audit.json`.
* Human: per-file summary on stdout.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]  # /app/backend
SCAN_DIRS = [ROOT / "modules", ROOT / "shared" / "services"]
REPORT_PATH = Path("/app/test_reports/tenant_id_body_audit.json")
TEST_DIR_HINT = ("/tests/", "/test_")
HTTP_VERBS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _is_test_path(path: Path) -> bool:
    s = str(path)
    return any(h in s for h in TEST_DIR_HINT)


def _class_inherits_basemodel(node: ast.ClassDef) -> bool:
    for base in node.bases:
        # `BaseModel`, `pydantic.BaseModel`, `something.BaseModel`
        name = ""
        if isinstance(base, ast.Name):
            name = base.id
        elif isinstance(base, ast.Attribute):
            name = base.attr
        if name == "BaseModel":
            return True
    return False


def _class_has_tenant_id_field(node: ast.ClassDef) -> bool:
    for stmt in node.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            if stmt.target.id == "tenant_id":
                return True
    return False


def _is_route_handler(node: ast.AsyncFunctionDef | ast.FunctionDef) -> bool:
    for dec in node.decorator_list:
        # decorator could be `router.post("/foo")` -> Call(func=Attribute(attr='post'))
        call = dec if isinstance(dec, ast.Call) else None
        target = call.func if call else dec
        if isinstance(target, ast.Attribute) and target.attr in HTTP_VERBS:
            # Crudely look for `router.<verb>` / `app.<verb>`
            if isinstance(target.value, ast.Name) and target.value.id in {
                "router", "app"
            }:
                return True
    return False


def scan_file(path: Path) -> List[Dict]:
    rows: List[Dict] = []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return rows

    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError:
        return rows

    # 1) Pydantic body models with tenant_id.
    flagged_classes: Dict[str, ast.ClassDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if _class_inherits_basemodel(node) and _class_has_tenant_id_field(node):
                flagged_classes[node.name] = node

    if not flagged_classes:
        return rows

    # 2) Route handlers using any flagged class as a body param.
    for node in ast.walk(tree):
        if not isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
            continue
        if not _is_route_handler(node):
            continue

        # Body-model params and Depends() params on this handler.
        body_param_models: List[Tuple[str, str]] = []  # (param_name, model_name)
        uses_authoritative_dep = False
        for arg in (node.args.args or []) + (node.args.kwonlyargs or []):
            ann = arg.annotation
            ann_name = None
            if isinstance(ann, ast.Name):
                ann_name = ann.id
            elif isinstance(ann, ast.Attribute):
                ann_name = ann.attr
            if ann_name and ann_name in flagged_classes:
                body_param_models.append((arg.arg, ann_name))

        # Detect Depends(get_authoritative_tenant_id) or admin variant on ANY param default.
        defaults_iter = list(node.args.defaults or []) + list(node.args.kw_defaults or [])
        for default in defaults_iter:
            if default is None:
                continue
            if isinstance(default, ast.Call):
                func = default.func
                fname = func.id if isinstance(func, ast.Name) else (
                    func.attr if isinstance(func, ast.Attribute) else None
                )
                if fname == "Depends" and default.args:
                    inner = default.args[0]
                    inner_name = (
                        inner.id if isinstance(inner, ast.Name)
                        else inner.attr if isinstance(inner, ast.Attribute)
                        else None
                    )
                    if inner_name in {
                        "get_authoritative_tenant_id",
                        "get_admin_authoritative_tenant_id",
                    }:
                        uses_authoritative_dep = True

        # Alternative protection: handler body explicitly raises "Tenant scope mismatch".
        # Catches API-key-authenticated handlers that enforce parity manually
        # (e.g. package_public_api_routes.create_package).
        if not uses_authoritative_dep:
            try:
                fn_src = ast.unparse(node)  # py3.9+
            except Exception:
                fn_src = ""
            if "Tenant scope mismatch" in fn_src:
                uses_authoritative_dep = True

        for param_name, model_name in body_param_models:
            rows.append({
                "file": str(path.relative_to(ROOT)),
                "handler_line": node.lineno,
                "handler": node.name,
                "body_model": model_name,
                "model_line": flagged_classes[model_name].lineno,
                "param_name": param_name,
                "protected": uses_authoritative_dep,
            })
    return rows


def main() -> int:
    all_rows: List[Dict] = []
    for base in SCAN_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if _is_test_path(path):
                continue
            all_rows.extend(scan_file(path))

    # Group for readable summary.
    by_file: Dict[str, List[Dict]] = {}
    for r in all_rows:
        by_file.setdefault(r["file"], []).append(r)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps({
        "total_findings": len(all_rows),
        "files_affected": len(by_file),
        "rows": all_rows,
    }, indent=2))

    flagged = [r for r in all_rows if not r.get("protected")]
    protected = [r for r in all_rows if r.get("protected")]

    print("=== Pydantic Body-Model `tenant_id` Audit ===")
    print(f"Scanned: {[str(p) for p in SCAN_DIRS]}")
    print(
        f"Findings: {len(all_rows)} across {len(by_file)} files "
        f"(unprotected={len(flagged)}, protected={len(protected)})"
    )
    print(f"Report:   {REPORT_PATH}\n")
    for fname, rows in sorted(by_file.items()):
        print(f"--- {fname} ({len(rows)} hit{'s' if len(rows) > 1 else ''}) ---")
        for r in rows:
            tag = "PROTECTED" if r.get("protected") else "UNPROTECTED"
            print(
                f"  L{r['handler_line']:>4}  [{tag:>11}]  "
                f"handler={r['handler']:<40}  "
                f"body_model={r['body_model']}({r['param_name']})"
            )
        print()

    return 0 if not flagged else 1


if __name__ == "__main__":
    sys.exit(main())
