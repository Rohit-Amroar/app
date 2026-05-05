/**
 * Phase 6 — Intent Flows Editor (vertical, list-based, MVP).
 *
 * Edits a single intent's flow_definition: a linear list of nodes with
 * optional branches on check_condition nodes.
 *
 * Shape:
 *   { start_id: "n-start",
 *     nodes: [
 *       { id, type, config, next?,
 *         branches?: [{var,op,value,next}], default_next? } ] }
 *
 * The editor maintains the underlying object directly. To keep UX simple
 * the visual list shows nodes in their array order; reordering updates
 * the chained `next` pointers automatically (linear path). Branch
 * targets remain free-form and are picked from a node selector.
 */
import React, { useState, useMemo } from 'react';
import {
  Plus, Trash2, ArrowDown, ArrowUp, Wand2, Save, AlertTriangle, X,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';

// Business-friendly labels for the 12 node types
const NODE_TYPES = [
  { type: 'start',           label: 'Start',                terminal: true,  hideAdd: true },
  { type: 'send_message',    label: 'Send a message' },
  { type: 'ask_field',       label: 'Ask for information' },
  { type: 'check_condition', label: 'Check condition' },
  { type: 'crm_lookup',      label: 'Look up CRM data' },
  { type: 'crm_create',      label: 'Create CRM record' },
  { type: 'crm_update',      label: 'Update CRM record' },
  { type: 'search_knowledge', label: 'Search knowledge' },
  { type: 'webhook',         label: 'Call webhook' },
  { type: 'book_meeting',    label: 'Book a meeting' },
  { type: 'route_escalate',  label: 'Route to human/support' },
  { type: 'end',             label: 'End conversation',     terminal: true,  hideAdd: true },
];
const TYPE_LABEL = Object.fromEntries(NODE_TYPES.map((n) => [n.type, n.label]));

const newNodeId = () => `n-${Math.random().toString(36).slice(2, 9)}`;

const emptyFlow = () => {
  const start = newNodeId(), end = newNodeId();
  return {
    start_id: start,
    nodes: [
      { id: start, type: 'start', next: end },
      { id: end,   type: 'end',   config: { closing_message: '' } },
    ],
  };
};

// Re-link chained pointers (every middle node points to the next in array,
// last node has no `next`). Branches are NOT touched.
const relinkChain = (flow) => {
  const ns = flow.nodes || [];
  ns.forEach((n, i) => {
    if (n.type === 'check_condition') return; // branching node — leave alone
    if (i < ns.length - 1) n.next = ns[i + 1].id;
    else delete n.next;
  });
  if (ns.length) flow.start_id = ns[0].id;
  return flow;
};

const NodeEditor = ({ node, allNodes, onChange }) => {
  const cfg = node.config || {};
  const set = (patch) => onChange({ ...node, config: { ...cfg, ...patch } });
  const setRoot = (patch) => onChange({ ...node, ...patch });

  switch (node.type) {
    case 'start':
      return <p className="text-xs text-gray-500">Entry point of the flow.</p>;
    case 'send_message':
      return (
        <div>
          <label className="block text-xs text-gray-600 mb-1">Message text (use <code>{`{{variable}}`}</code>)</label>
          <textarea
            data-testid={`node-${node.id}-text`}
            className="w-full px-3 py-2 border rounded text-sm"
            rows={3}
            value={cfg.text || ''}
            onChange={(e) => set({ text: e.target.value })}
            placeholder="e.g. Sure, looking that up for you, {{customer_first_name}}."
          />
        </div>
      );
    case 'ask_field':
      return (
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <input
              data-testid={`node-${node.id}-variable`}
              className="px-3 py-2 border rounded text-sm"
              placeholder="variable name (e.g. customer_email)"
              value={cfg.variable || ''}
              onChange={(e) => set({ variable: e.target.value })}
            />
            <select
              className="px-3 py-2 border rounded text-sm"
              value={cfg.type || 'text'}
              onChange={(e) => set({ type: e.target.value })}
            >
              <option value="text">text</option>
              <option value="email">email</option>
              <option value="phone">phone</option>
              <option value="number">number</option>
              <option value="date">date</option>
              <option value="long_text">long text</option>
            </select>
          </div>
          <textarea
            data-testid={`node-${node.id}-prompt`}
            className="w-full px-3 py-2 border rounded text-sm"
            rows={2}
            placeholder="Prompt to ask the user (e.g. May I have your email?)"
            value={cfg.prompt || ''}
            onChange={(e) => set({ prompt: e.target.value })}
          />
          <label className="text-xs text-gray-600 inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={!!cfg.skip_if_known}
              onChange={(e) => set({ skip_if_known: e.target.checked })}
            />
            Skip if value already captured
          </label>
        </div>
      );
    case 'check_condition':
      return (
        <CheckConditionEditor node={node} allNodes={allNodes} onChange={onChange} />
      );
    case 'search_knowledge':
      return (
        <div>
          <label className="block text-xs text-gray-600 mb-1">Search query (leave blank to use last user message)</label>
          <input
            className="w-full px-3 py-2 border rounded text-sm"
            placeholder="{{customer_email}} order status"
            value={cfg.query || ''}
            onChange={(e) => set({ query: e.target.value })}
          />
        </div>
      );
    case 'crm_lookup':
    case 'crm_create':
    case 'crm_update':
    case 'webhook':
      return (
        <div className="space-y-2">
          <label className="block text-xs text-gray-600 mb-1">
            Bind to existing Action ID (recommended) or leave empty to use inline config
          </label>
          <input
            data-testid={`node-${node.id}-action-id`}
            className="w-full px-3 py-2 border rounded text-sm font-mono text-xs"
            placeholder="action id (uuid)"
            value={cfg.action_id || ''}
            onChange={(e) => set({ action_id: e.target.value })}
          />
        </div>
      );
    case 'book_meeting':
      return (
        <div>
          <label className="block text-xs text-gray-600 mb-1">Confirmation message</label>
          <input
            className="w-full px-3 py-2 border rounded text-sm"
            value={cfg.confirmation_message || ''}
            onChange={(e) => set({ confirmation_message: e.target.value })}
            placeholder="A meeting confirmation has been sent to {{customer_email}}."
          />
        </div>
      );
    case 'route_escalate':
      return (
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <select
              className="px-3 py-2 border rounded text-sm"
              value={cfg.handoff_type || 'live'}
              onChange={(e) => set({ handoff_type: e.target.value })}
            >
              <option value="live">live</option>
              <option value="deferred">deferred</option>
              <option value="ticket">ticket</option>
            </select>
            <select
              className="px-3 py-2 border rounded text-sm"
              value={cfg.priority || 'normal'}
              onChange={(e) => set({ priority: e.target.value })}
            >
              <option value="low">low</option>
              <option value="normal">normal</option>
              <option value="high">high</option>
            </select>
          </div>
          <textarea
            className="w-full px-3 py-2 border rounded text-sm"
            rows={2}
            value={cfg.scripted_response || ''}
            onChange={(e) => set({ scripted_response: e.target.value })}
            placeholder="Connecting you with our support team now."
          />
        </div>
      );
    case 'end':
      return (
        <div>
          <label className="block text-xs text-gray-600 mb-1">Closing message (optional)</label>
          <input
            className="w-full px-3 py-2 border rounded text-sm"
            value={cfg.closing_message || ''}
            onChange={(e) => set({ closing_message: e.target.value })}
            placeholder="Thanks for chatting. Anything else I can help with?"
          />
        </div>
      );
    default:
      return null;
  }
};

const CheckConditionEditor = ({ node, allNodes, onChange }) => {
  const branches = node.branches || [];
  const set = (patch) => onChange({ ...node, ...patch });
  const updateBranch = (idx, patch) =>
    set({ branches: branches.map((b, i) => (i === idx ? { ...b, ...patch } : b)) });
  const addBranch = () =>
    set({ branches: [...branches, { var: '', op: 'exists', value: '', next: '' }] });
  const removeBranch = (idx) => set({ branches: branches.filter((_, i) => i !== idx) });

  return (
    <div className="space-y-2">
      <p className="text-xs text-gray-600">Each branch evaluates in order; first match wins.</p>
      {branches.map((b, i) => (
        <div key={i} className="grid grid-cols-12 gap-2 items-center">
          <input
            className="col-span-3 px-2 py-1.5 border rounded text-xs"
            placeholder="variable"
            value={b.var || ''}
            onChange={(e) => updateBranch(i, { var: e.target.value })}
          />
          <select
            className="col-span-2 px-2 py-1.5 border rounded text-xs"
            value={b.op || 'exists'}
            onChange={(e) => updateBranch(i, { op: e.target.value })}
          >
            <option value="exists">exists</option>
            <option value="not_exists">not exists</option>
            <option value="eq">equals</option>
            <option value="ne">not equals</option>
            <option value="contains">contains</option>
          </select>
          <input
            className="col-span-3 px-2 py-1.5 border rounded text-xs"
            placeholder="value"
            value={b.value || ''}
            onChange={(e) => updateBranch(i, { value: e.target.value })}
          />
          <select
            className="col-span-3 px-2 py-1.5 border rounded text-xs"
            value={b.next || ''}
            onChange={(e) => updateBranch(i, { next: e.target.value })}
          >
            <option value="">→ go to…</option>
            {allNodes.filter((n) => n.id !== node.id).map((n) => (
              <option key={n.id} value={n.id}>{TYPE_LABEL[n.type]} ({n.id.slice(0, 6)})</option>
            ))}
          </select>
          <button onClick={() => removeBranch(i)} className="col-span-1 text-red-600 hover:bg-red-50 p-1 rounded">
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
      <div className="flex items-center gap-2">
        <button
          onClick={addBranch}
          className="text-xs px-2 py-1 border rounded hover:bg-gray-50 inline-flex items-center gap-1"
        >
          <Plus className="h-3 w-3" /> Branch
        </button>
        <span className="text-xs text-gray-500">Default →</span>
        <select
          className="px-2 py-1.5 border rounded text-xs"
          value={node.default_next || ''}
          onChange={(e) => set({ default_next: e.target.value })}
        >
          <option value="">(end flow)</option>
          {allNodes.filter((n) => n.id !== node.id).map((n) => (
            <option key={n.id} value={n.id}>{TYPE_LABEL[n.type]} ({n.id.slice(0, 6)})</option>
          ))}
        </select>
      </div>
    </div>
  );
};

const IntentFlowsEditor = ({ botId, intent, onSaved, onBeforeSave }) => {
  const [flow, setFlow] = useState(
    intent?.flow_definition && (intent.flow_definition.nodes || []).length > 0
      ? structuredClone(intent.flow_definition)
      : emptyFlow()
  );
  const [aiOpen, setAiOpen] = useState(false);
  const [aiPrompt, setAiPrompt] = useState('');
  const [aiBusy, setAiBusy] = useState(false);
  const [saving, setSaving] = useState(false);

  const startIdx = useMemo(
    () => (flow.nodes || []).findIndex((n) => n.type === 'start'),
    [flow.nodes]
  );
  const endIdx = useMemo(
    () => (flow.nodes || []).findIndex((n) => n.type === 'end'),
    [flow.nodes]
  );

  const insertNodeAt = (idx, type) => {
    const newNode = { id: newNodeId(), type, config: {} };
    const ns = [...(flow.nodes || [])];
    ns.splice(idx, 0, newNode);
    setFlow(relinkChain({ ...flow, nodes: ns }));
  };

  const updateNode = (id, next) => {
    setFlow({
      ...flow,
      nodes: (flow.nodes || []).map((n) => (n.id === id ? next : n)),
    });
  };

  const removeNode = (id) => {
    const ns = (flow.nodes || []).filter((n) => n.id !== id);
    setFlow(relinkChain({ ...flow, nodes: ns }));
  };

  const moveNode = (idx, dir) => {
    const ns = [...(flow.nodes || [])];
    const j = idx + dir;
    if (j < 0 || j >= ns.length) return;
    [ns[idx], ns[j]] = [ns[j], ns[idx]];
    setFlow(relinkChain({ ...flow, nodes: ns }));
  };

  const handleSave = async () => {
    if (!intent?.id) return toast.error('No intent selected');
    setSaving(true);
    try {
      // Phase-6 fix: persist intent meta (name, phrases, etc.) BEFORE saving
      // the flow so the backend always has an up-to-date intent record and
      // PUT /intents/{id}/flow can resolve it (was returning 404 when the
      // user only edited locally).
      if (onBeforeSave) {
        const ok = await onBeforeSave();
        if (!ok) {
          setSaving(false);
          return;
        }
      }
      await chatbotService.saveIntentFlow(botId, intent.id, flow);
      toast.success('Flow saved');
      onSaved?.();
    } catch (e) {
      toast.error(e.response?.data?.detail?.message || e.response?.data?.detail || 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const handleAIGenerate = async () => {
    if (!aiPrompt.trim()) return;
    setAiBusy(true);
    try {
      const res = await chatbotService.aiGenerateFlow(botId, intent.id, aiPrompt);
      if (res?.flow_definition) {
        setFlow(res.flow_definition);
        toast.success(res.fallback ? 'Used fallback flow (LLM unavailable)' : 'Draft generated');
      } else {
        toast.error('No flow returned');
      }
    } catch (e) {
      toast.error(e.response?.data?.detail || 'AI generation failed');
    } finally {
      // Always close the modal so the user can see the resulting flow.
      setAiBusy(false);
      setAiOpen(false);
      setAiPrompt('');
    }
  };

  return (
    <div className="space-y-3" data-testid="intent-flow-editor">
      <div className="flex items-center justify-between bg-white border border-gray-200 rounded-lg p-3">
        <div>
          <div className="font-medium text-gray-900">Flow for: {intent?.name || '—'}</div>
          <div className="text-xs text-gray-500">{(flow.nodes || []).length} nodes</div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setAiOpen(true)}
            className="inline-flex items-center gap-1 px-3 py-1.5 border border-indigo-300 bg-indigo-50 text-indigo-700 rounded-lg text-sm hover:bg-indigo-100"
            data-testid="ai-generate-btn"
          >
            <Wand2 className="h-4 w-4" /> AI Generate
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="inline-flex items-center gap-1 px-3 py-1.5 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
            data-testid="flow-save-btn"
          >
            <Save className="h-4 w-4" /> {saving ? 'Saving…' : 'Save Flow'}
          </button>
        </div>
      </div>

      {(flow.nodes || []).map((node, idx) => (
        <React.Fragment key={node.id}>
          <div className="bg-white border border-gray-200 rounded-lg p-3" data-testid={`flow-node-${node.id}`}>
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className={`px-2 py-0.5 text-xs rounded font-medium ${
                  node.type === 'start' ? 'bg-emerald-100 text-emerald-800'
                  : node.type === 'end' ? 'bg-rose-100 text-rose-800'
                  : 'bg-indigo-100 text-indigo-800'
                }`}>
                  {TYPE_LABEL[node.type] || node.type}
                </span>
                <span className="text-xs text-gray-400 font-mono">{node.id.slice(0, 8)}</span>
              </div>
              <div className="flex items-center gap-1">
                {idx > 0 && (
                  <button onClick={() => moveNode(idx, -1)} className="text-gray-500 hover:bg-gray-100 p-1 rounded">
                    <ArrowUp className="h-3.5 w-3.5" />
                  </button>
                )}
                {idx < (flow.nodes || []).length - 1 && (
                  <button onClick={() => moveNode(idx, +1)} className="text-gray-500 hover:bg-gray-100 p-1 rounded">
                    <ArrowDown className="h-3.5 w-3.5" />
                  </button>
                )}
                {node.type !== 'start' && node.type !== 'end' && (
                  <button
                    onClick={() => removeNode(node.id)}
                    className="text-red-600 hover:bg-red-50 p-1 rounded"
                    data-testid={`flow-node-${node.id}-delete`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
            <NodeEditor node={node} allNodes={flow.nodes || []} onChange={(n) => updateNode(node.id, n)} />
          </div>

          {/* Insert-between button (skip after the last END node) */}
          {idx < (flow.nodes || []).length - 1 && (
            <NodeInserter onPick={(t) => insertNodeAt(idx + 1, t)} />
          )}
        </React.Fragment>
      ))}

      {/* AI generate modal */}
      {aiOpen && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg p-6 max-w-2xl w-full">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Wand2 className="h-5 w-5 text-indigo-600" /> AI Generate Flow
              </h3>
              <button onClick={() => setAiOpen(false)} className="text-gray-400 hover:text-gray-600"><X className="h-5 w-5" /></button>
            </div>
            <p className="text-sm text-gray-600 mb-3">
              Describe the conversation you want, and we'll draft a flow for you. You can edit it afterwards.
            </p>
            <textarea
              data-testid="ai-prompt-input"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
              rows={5}
              value={aiPrompt}
              onChange={(e) => setAiPrompt(e.target.value)}
              placeholder="e.g. Ask the user for their email and order number, look up the order in Salesforce, return the shipping status. If not found, escalate to support."
            />
            <div className="flex justify-end gap-2 mt-4">
              <button onClick={() => setAiOpen(false)} className="px-3 py-2 border rounded-lg text-sm">Cancel</button>
              <button
                onClick={handleAIGenerate}
                disabled={aiBusy || !aiPrompt.trim()}
                data-testid="ai-generate-confirm"
                className="px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center gap-1"
              >
                {aiBusy ? 'Generating…' : <><Wand2 className="h-4 w-4" /> Generate</>}
              </button>
            </div>
            <p className="text-xs text-gray-400 mt-3 inline-flex items-center gap-1">
              <AlertTriangle className="h-3 w-3" /> Drafts replace the current flow. Save to persist.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

const NodeInserter = ({ onPick }) => {
  const [open, setOpen] = useState(false);
  const insertableTypes = NODE_TYPES.filter((n) => !n.hideAdd);
  return (
    <div className="flex justify-center my-1 relative">
      <button
        onClick={() => setOpen(!open)}
        className="text-xs text-gray-500 hover:text-indigo-700 hover:bg-indigo-50 inline-flex items-center gap-1 px-2 py-0.5 rounded"
        data-testid="flow-add-node-btn"
      >
        <Plus className="h-3 w-3" /> Add node
      </button>
      {open && (
        <div className="absolute top-full mt-1 z-10 bg-white border border-gray-200 rounded-lg shadow-lg p-1 w-56">
          {insertableTypes.map((nt) => (
            <button
              key={nt.type}
              data-testid={`flow-add-${nt.type}`}
              onClick={() => { onPick(nt.type); setOpen(false); }}
              className="w-full text-left px-3 py-1.5 text-sm hover:bg-indigo-50 rounded"
            >
              {nt.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

export default IntentFlowsEditor;
