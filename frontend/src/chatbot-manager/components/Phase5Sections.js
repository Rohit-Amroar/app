/**
 * Phase 5 — Productization Sections for BotWizardNew.
 *
 * Six self-contained section renderers (Skills, Actions, Forms,
 * Handoff Rules, Deployment, Governance). Each takes (botId, bot, refresh)
 * and posts/gets via chatbotService. No new routes, no top-level pages.
 */
import React, { useEffect, useState } from 'react';
import {
  Plus, Trash2, Play, RefreshCw, Send, ShieldCheck, Copy, Check, AlertTriangle,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';

const Card = ({ title, accent = 'indigo', desc, children }) => (
  <div className="space-y-4">
    <div className={`bg-gradient-to-r from-${accent}-50 to-white border border-${accent}-200 rounded-lg p-4`}>
      <h3 className={`text-lg font-semibold text-${accent}-900`}>{title}</h3>
      {desc ? <p className={`text-sm text-${accent}-700 mt-1`}>{desc}</p> : null}
    </div>
    {children}
  </div>
);

const EmptyHint = ({ children }) => (
  <div className="text-sm text-gray-500 bg-gray-50 border border-gray-200 rounded-lg p-4 text-center">
    {children}
  </div>
);

const Btn = ({ children, onClick, color = 'indigo', size = 'sm', disabled, testId, type }) => {
  const palette = {
    indigo: 'bg-indigo-600 hover:bg-indigo-700 text-white',
    red: 'bg-red-600 hover:bg-red-700 text-white',
    gray: 'bg-white border border-gray-300 hover:bg-gray-50 text-gray-700',
    green: 'bg-emerald-600 hover:bg-emerald-700 text-white',
    amber: 'bg-amber-500 hover:bg-amber-600 text-white',
  }[color];
  const pad = size === 'sm' ? 'px-3 py-1.5 text-sm' : 'px-4 py-2';
  return (
    <button
      type={type || 'button'}
      onClick={onClick}
      disabled={disabled}
      data-testid={testId}
      className={`inline-flex items-center gap-1.5 rounded-lg ${pad} ${palette} disabled:opacity-50 disabled:cursor-not-allowed`}
    >
      {children}
    </button>
  );
};

// ─────────────────────────────────────────────
// 1. SKILLS
// ─────────────────────────────────────────────
export const SkillsSection = ({ botId }) => {
  const [skills, setSkills] = useState([]);
  const [loading, setLoading] = useState(false);
  const [draft, setDraft] = useState({ name: '', skill_type: 'knowledge', config: '{}' });

  const load = async () => {
    if (!botId) return;
    setLoading(true);
    try { setSkills(await chatbotService.listSkills(botId)); }
    catch (e) { toast.error('Failed to load skills'); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, [botId]);

  const handleCreate = async () => {
    if (!draft.name.trim()) return toast.error('Skill name required');
    let cfg = {};
    try { cfg = JSON.parse(draft.config || '{}'); }
    catch { return toast.error('Invalid JSON config'); }
    try {
      await chatbotService.createSkill(botId, {
        name: draft.name, skill_type: draft.skill_type, config: cfg,
      });
      toast.success('Skill created');
      setDraft({ name: '', skill_type: 'knowledge', config: '{}' });
      load();
    } catch (e) { toast.error(e.response?.data?.detail || 'Failed to create skill'); }
  };

  const handleDelete = async (sid) => {
    if (!window.confirm('Delete this skill?')) return;
    try { await chatbotService.deleteSkill(botId, sid); load(); toast.success('Deleted'); }
    catch (e) { toast.error('Failed to delete'); }
  };

  if (!botId) return <EmptyHint>Save the bot to manage Skills.</EmptyHint>;

  return (
    <Card title="Skills" accent="violet" desc="Reusable execution bindings that intents can route to.">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-2 bg-white border border-gray-200 rounded-lg p-4">
        <input
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
          placeholder="Skill name"
          data-testid="skill-name-input"
          className="px-3 py-2 border border-gray-300 rounded-lg col-span-1"
        />
        <select
          value={draft.skill_type}
          onChange={(e) => setDraft({ ...draft, skill_type: e.target.value })}
          data-testid="skill-type-select"
          className="px-3 py-2 border border-gray-300 rounded-lg"
        >
          <option value="knowledge">knowledge</option>
          <option value="crm_lookup">crm_lookup</option>
          <option value="form_collection">form_collection</option>
          <option value="action">action</option>
          <option value="escalation">escalation</option>
        </select>
        <input
          value={draft.config}
          onChange={(e) => setDraft({ ...draft, config: e.target.value })}
          placeholder='{"key":"value"}'
          data-testid="skill-config-input"
          className="px-3 py-2 border border-gray-300 rounded-lg font-mono text-xs col-span-1"
        />
        <Btn onClick={handleCreate} testId="skill-create-btn">
          <Plus className="h-4 w-4" /> Create
        </Btn>
      </div>

      {loading ? <EmptyHint>Loading…</EmptyHint> : skills.length === 0 ? (
        <EmptyHint>No skills yet. Create one above.</EmptyHint>
      ) : (
        <div className="space-y-2" data-testid="skill-list">
          {skills.map((s) => (
            <div key={s.id} className="flex items-center justify-between bg-white border border-gray-200 rounded-lg p-3">
              <div>
                <div className="font-medium text-gray-900">{s.name}</div>
                <div className="text-xs text-gray-500">type: {s.skill_type}</div>
              </div>
              <button onClick={() => handleDelete(s.id)} className="text-red-600 hover:bg-red-50 p-2 rounded">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};

// ─────────────────────────────────────────────
// 2. ACTIONS (incl. test-fire & logs)
// ─────────────────────────────────────────────
export const ActionsSection = ({ botId }) => {
  const [actions, setActions] = useState([]);
  const [logs, setLogs] = useState([]);
  const [draft, setDraft] = useState({ name: '', action_type: 'webhook', config: '{"url":"","method":"POST"}' });

  const load = async () => {
    if (!botId) return;
    try {
      const [a, l] = await Promise.all([
        chatbotService.listActions(botId),
        chatbotService.listActionLogs(botId, 20),
      ]);
      setActions(a); setLogs(l);
    } catch { toast.error('Failed to load actions'); }
  };
  useEffect(() => { load(); }, [botId]);

  const handleCreate = async () => {
    if (!draft.name.trim()) return toast.error('Action name required');
    let cfg = {};
    try { cfg = JSON.parse(draft.config || '{}'); }
    catch { return toast.error('Invalid JSON config'); }
    try {
      await chatbotService.createAction(botId, {
        name: draft.name, action_type: draft.action_type, config: cfg, enabled: true,
      });
      toast.success('Action created');
      setDraft({ name: '', action_type: 'webhook', config: '{"url":"","method":"POST"}' });
      load();
    } catch (e) { toast.error(e.response?.data?.detail || 'Failed to create action'); }
  };

  const handleTest = async (a) => {
    try {
      const r = await chatbotService.testAction(botId, a.id, {});
      if (r?.success) toast.success(`Action OK (${r.response_status || 'n/a'})`);
      else toast.error(`Action failed: ${r?.error_message || 'unknown'}`);
      load();
    } catch (e) { toast.error('Test fire failed'); }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete action?')) return;
    try { await chatbotService.deleteAction(botId, id); load(); toast.success('Deleted'); }
    catch { toast.error('Delete failed'); }
  };

  if (!botId) return <EmptyHint>Save the bot to manage Actions.</EmptyHint>;

  return (
    <Card title="Actions" accent="emerald" desc="Webhook & CRM actions a skill or intent can fire.">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-2 bg-white border border-gray-200 rounded-lg p-4">
        <input
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
          placeholder="Action name"
          data-testid="action-name-input"
          className="px-3 py-2 border border-gray-300 rounded-lg"
        />
        <select
          value={draft.action_type}
          onChange={(e) => setDraft({ ...draft, action_type: e.target.value })}
          data-testid="action-type-select"
          className="px-3 py-2 border border-gray-300 rounded-lg"
        >
          <option value="webhook">webhook</option>
          <option value="create_lead">create_lead</option>
          <option value="update_lead">update_lead</option>
          <option value="create_contact">create_contact</option>
          <option value="create_ticket">create_ticket</option>
          <option value="append_transcript">append_transcript</option>
        </select>
        <input
          value={draft.config}
          onChange={(e) => setDraft({ ...draft, config: e.target.value })}
          placeholder='{"url":"https://..."}'
          data-testid="action-config-input"
          className="px-3 py-2 border border-gray-300 rounded-lg font-mono text-xs"
        />
        <Btn onClick={handleCreate} testId="action-create-btn">
          <Plus className="h-4 w-4" /> Create
        </Btn>
      </div>

      {actions.length === 0 ? (
        <EmptyHint>No actions yet.</EmptyHint>
      ) : (
        <div className="space-y-2" data-testid="action-list">
          {actions.map((a) => (
            <div key={a.id} className="flex items-center justify-between bg-white border border-gray-200 rounded-lg p-3">
              <div>
                <div className="font-medium text-gray-900">{a.name}</div>
                <div className="text-xs text-gray-500">type: {a.action_type} · {a.enabled ? 'enabled' : 'disabled'}</div>
              </div>
              <div className="flex items-center gap-2">
                <Btn color="gray" onClick={() => handleTest(a)} testId={`action-test-${a.id}`}>
                  <Play className="h-4 w-4" /> Test
                </Btn>
                <button onClick={() => handleDelete(a.id)} className="text-red-600 hover:bg-red-50 p-2 rounded">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="mt-4">
        <div className="flex items-center justify-between mb-2">
          <h4 className="font-medium text-gray-900">Recent Action Logs</h4>
          <Btn color="gray" size="sm" onClick={load} testId="action-logs-refresh">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Btn>
        </div>
        {logs.length === 0 ? (
          <EmptyHint>No action logs yet.</EmptyHint>
        ) : (
          <div className="bg-white border border-gray-200 rounded-lg divide-y divide-gray-100 max-h-60 overflow-y-auto">
            {logs.map((l) => (
              <div key={l.id} className="px-3 py-2 text-xs flex items-center justify-between">
                <div className="truncate">
                  <span className={`font-medium ${l.success ? 'text-emerald-700' : 'text-red-700'}`}>
                    {l.success ? 'OK' : 'FAIL'}
                  </span>{' '}
                  <span className="text-gray-700">{l.action_id?.slice(0, 8)}…</span>{' '}
                  <span className="text-gray-500">{l.response_status || ''}</span>
                </div>
                <span className="text-gray-400">{new Date(l.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
};

// ─────────────────────────────────────────────
// 3. FORMS (Pre-chat form)
// ─────────────────────────────────────────────
export const FormsSection = ({ botId, bot, onUpdate }) => {
  const [enabled, setEnabled] = useState(bot?.pre_chat_form_enabled || false);
  const [fields, setFields] = useState(bot?.pre_chat_form_fields || []);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEnabled(bot?.pre_chat_form_enabled || false);
    setFields(bot?.pre_chat_form_fields || []);
  }, [bot]);

  const updateField = (idx, patch) =>
    setFields(fields.map((f, i) => (i === idx ? { ...f, ...patch } : f)));
  const addField = () =>
    setFields([...fields, { name: 'field_' + (fields.length + 1), label: 'Label', type: 'text', required: true }]);
  const removeField = (idx) => setFields(fields.filter((_, i) => i !== idx));

  const save = async () => {
    setSaving(true);
    try {
      await chatbotService.updateBot(botId, {
        pre_chat_form_enabled: enabled,
        pre_chat_form_fields: fields,
      });
      toast.success('Pre-chat form saved');
      onUpdate?.();
    } catch (e) { toast.error('Save failed'); }
    finally { setSaving(false); }
  };

  if (!botId) return <EmptyHint>Save the bot to configure forms.</EmptyHint>;

  return (
    <Card title="Forms" accent="sky" desc="Optional pre-chat form. Captured fields are stored on the conversation.">
      <div className="flex items-center justify-between bg-white border border-gray-200 rounded-lg p-4">
        <div>
          <div className="font-medium">Pre-chat form</div>
          <div className="text-xs text-gray-500">Show before the visitor's first message.</div>
        </div>
        <label className="inline-flex items-center cursor-pointer">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => setEnabled(e.target.checked)}
            data-testid="prechat-form-toggle"
            className="sr-only peer"
          />
          <div className="w-11 h-6 bg-gray-200 peer-checked:bg-indigo-600 rounded-full relative transition">
            <div className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition ${enabled ? 'translate-x-5' : ''}`} />
          </div>
        </label>
      </div>

      <div className="space-y-2">
        {fields.map((f, idx) => (
          <div key={idx} className="grid grid-cols-1 md:grid-cols-5 gap-2 items-center bg-white border border-gray-200 rounded-lg p-3">
            <input className="px-2 py-1.5 border rounded" value={f.name} onChange={(e) => updateField(idx, { name: e.target.value })} placeholder="name" />
            <input className="px-2 py-1.5 border rounded" value={f.label} onChange={(e) => updateField(idx, { label: e.target.value })} placeholder="Label" />
            <select className="px-2 py-1.5 border rounded" value={f.type} onChange={(e) => updateField(idx, { type: e.target.value })}>
              <option value="text">text</option><option value="email">email</option>
              <option value="phone">phone</option><option value="number">number</option>
            </select>
            <label className="text-sm flex items-center gap-2">
              <input type="checkbox" checked={!!f.required} onChange={(e) => updateField(idx, { required: e.target.checked })} />
              required
            </label>
            <button onClick={() => removeField(idx)} className="text-red-600 hover:bg-red-50 p-2 rounded justify-self-end">
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>

      <div className="flex gap-2">
        <Btn color="gray" onClick={addField} testId="form-add-field">
          <Plus className="h-4 w-4" /> Add Field
        </Btn>
        <Btn onClick={save} disabled={saving} testId="form-save-btn">
          {saving ? 'Saving…' : 'Save Form'}
        </Btn>
      </div>
    </Card>
  );
};

// ─────────────────────────────────────────────
// 4. HANDOFF RULES
// ─────────────────────────────────────────────
export const HandoffSection = ({ botId, bot, onUpdate }) => {
  const [cfg, setCfg] = useState(bot?.handoff_config || {});
  const [escalation, setEscalation] = useState(bot?.escalation_enabled ?? false);
  const [events, setEvents] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setCfg(bot?.handoff_config || {});
    setEscalation(bot?.escalation_enabled ?? false);
  }, [bot]);

  const loadEvents = async () => {
    if (!botId) return;
    try { setEvents(await chatbotService.listHandoffEvents(botId, null, 20)); }
    catch { /* ignore */ }
  };
  useEffect(() => { loadEvents(); }, [botId]);

  const save = async () => {
    setSaving(true);
    try {
      await chatbotService.updateBot(botId, {
        handoff_config: cfg, escalation_enabled: escalation,
      });
      toast.success('Handoff config saved');
      onUpdate?.();
    } catch { toast.error('Save failed'); }
    finally { setSaving(false); }
  };

  const resolve = async (id) => {
    try { await chatbotService.resolveHandoffEvent(botId, id, 'resolved'); loadEvents(); toast.success('Resolved'); }
    catch { toast.error('Resolve failed'); }
  };

  if (!botId) return <EmptyHint>Save the bot to configure Handoff.</EmptyHint>;

  return (
    <Card title="Handoff Rules" accent="amber" desc="When and how to route conversations to a human or ticket.">
      <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
        <label className="flex items-center justify-between">
          <span className="text-sm">Escalation enabled</span>
          <input type="checkbox" checked={escalation} onChange={(e) => setEscalation(e.target.checked)} data-testid="handoff-escalation-toggle" />
        </label>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs text-gray-600 mb-1">Default handoff type</label>
            <select
              className="w-full px-2 py-1.5 border rounded"
              value={cfg.default_type || 'live'}
              onChange={(e) => setCfg({ ...cfg, default_type: e.target.value })}
              data-testid="handoff-default-type"
            >
              <option value="live">live</option>
              <option value="deferred">deferred</option>
              <option value="ticket">ticket</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-600 mb-1">Trigger on confidence below</label>
            <input
              type="number" step="0.05" min="0" max="1"
              className="w-full px-2 py-1.5 border rounded"
              value={cfg.low_confidence_threshold ?? 0.4}
              onChange={(e) => setCfg({ ...cfg, low_confidence_threshold: parseFloat(e.target.value) })}
              data-testid="handoff-confidence-threshold"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs text-gray-600 mb-1">Notification email (optional)</label>
            <input
              className="w-full px-2 py-1.5 border rounded"
              value={cfg.notify_email || ''}
              onChange={(e) => setCfg({ ...cfg, notify_email: e.target.value })}
              placeholder="agent@yourco.com"
            />
          </div>
        </div>
        <Btn onClick={save} disabled={saving} testId="handoff-save-btn">
          {saving ? 'Saving…' : 'Save Handoff Config'}
        </Btn>
      </div>

      <div>
        <div className="flex items-center justify-between mb-2">
          <h4 className="font-medium text-gray-900">Recent Handoff Events</h4>
          <Btn color="gray" size="sm" onClick={loadEvents} testId="handoff-refresh">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Btn>
        </div>
        {events.length === 0 ? <EmptyHint>No handoff events yet.</EmptyHint> : (
          <div className="space-y-2">
            {events.map((e) => (
              <div key={e.id} className="bg-white border border-gray-200 rounded-lg p-3 flex items-center justify-between">
                <div className="text-sm">
                  <span className="font-medium">{e.handoff_type}</span>
                  <span className="text-gray-500"> · {e.handoff_status} · {e.priority}</span>
                  {e.intent_detected && <span className="text-gray-500"> · {e.intent_detected}</span>}
                </div>
                {e.handoff_status !== 'resolved' && (
                  <Btn color="green" size="sm" onClick={() => resolve(e.id)} testId={`handoff-resolve-${e.id}`}>
                    <Check className="h-4 w-4" /> Resolve
                  </Btn>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
};

// ─────────────────────────────────────────────
// 5. DEPLOYMENT
// ─────────────────────────────────────────────
export const DeploymentSection = ({ botId, bot, embedCode, onUpdate }) => {
  const [allowed, setAllowed] = useState((bot?.allowed_domains || []).join('\n'));
  const [rateIp, setRateIp] = useState(bot?.rate_limit_per_minute_ip ?? 20);
  const [rateBot, setRateBot] = useState(bot?.rate_limit_per_minute_bot ?? 200);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setAllowed((bot?.allowed_domains || []).join('\n'));
    setRateIp(bot?.rate_limit_per_minute_ip ?? 20);
    setRateBot(bot?.rate_limit_per_minute_bot ?? 200);
  }, [bot]);

  const save = async () => {
    setSaving(true);
    try {
      await chatbotService.updateBot(botId, {
        allowed_domains: allowed.split('\n').map((d) => d.trim()).filter(Boolean),
        rate_limit_per_minute_ip: parseInt(rateIp, 10) || 20,
        rate_limit_per_minute_bot: parseInt(rateBot, 10) || 200,
      });
      toast.success('Deployment settings saved');
      onUpdate?.();
    } catch { toast.error('Save failed'); }
    finally { setSaving(false); }
  };

  if (!botId) return <EmptyHint>Save the bot to access deployment settings.</EmptyHint>;

  return (
    <Card title="Deployment" accent="indigo" desc="Embed code, allowed domains and rate limits for the public widget.">
      <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Embed code</label>
          <div className="relative">
            <pre className="bg-gray-900 text-emerald-400 p-3 rounded-lg text-xs font-mono overflow-x-auto">
              <code>{embedCode}</code>
            </pre>
            <button
              data-testid="deploy-copy-embed"
              onClick={() => { navigator.clipboard.writeText(embedCode); toast.success('Copied'); }}
              className="absolute top-2 right-2 px-2 py-1 bg-gray-700 text-white text-xs rounded hover:bg-gray-600"
            >
              <Copy className="h-3 w-3 inline mr-1" /> Copy
            </button>
          </div>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Allowed domains (one per line)</label>
          <textarea
            data-testid="deploy-allowed-domains"
            value={allowed}
            onChange={(e) => setAllowed(e.target.value)}
            rows={4}
            placeholder="example.com&#10;*.example.com"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg font-mono text-xs"
          />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Per-IP rate limit (req/min)</label>
            <input
              type="number" min="1"
              data-testid="deploy-rate-ip"
              value={rateIp}
              onChange={(e) => setRateIp(e.target.value)}
              className="w-full px-3 py-2 border rounded"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Per-bot rate limit (req/min)</label>
            <input
              type="number" min="1"
              data-testid="deploy-rate-bot"
              value={rateBot}
              onChange={(e) => setRateBot(e.target.value)}
              className="w-full px-3 py-2 border rounded"
            />
          </div>
        </div>
        <Btn onClick={save} disabled={saving} testId="deploy-save-btn">
          {saving ? 'Saving…' : 'Save Deployment'}
        </Btn>
      </div>
    </Card>
  );
};

// ─────────────────────────────────────────────
// 6. GOVERNANCE
// ─────────────────────────────────────────────
export const GovernanceSection = ({ botId, bot, onUpdate }) => {
  const [restricted, setRestricted] = useState((bot?.restricted_topics || []).join('\n'));
  const [notes, setNotes] = useState('');
  const [audit, setAudit] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setRestricted((bot?.restricted_topics || []).join('\n'));
  }, [bot]);

  const loadAudit = async () => {
    if (!botId) return;
    try { setAudit(await chatbotService.listAuditLogs(botId, 30)); }
    catch { /* ignore */ }
  };
  useEffect(() => { loadAudit(); }, [botId]);

  const saveTopics = async () => {
    setSaving(true);
    try {
      await chatbotService.updateBot(botId, {
        restricted_topics: restricted.split('\n').map((t) => t.trim()).filter(Boolean),
      });
      toast.success('Topics saved');
      onUpdate?.();
    } catch { toast.error('Save failed'); }
    finally { setSaving(false); }
  };

  const submit = async () => {
    try { await chatbotService.requestReview(botId, notes); toast.success('Review requested'); onUpdate?.(); loadAudit(); }
    catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };
  const approve = async () => {
    try { await chatbotService.approveReview(botId, notes); toast.success('Approved & published'); onUpdate?.(); loadAudit(); }
    catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };
  const reject = async () => {
    try { await chatbotService.rejectReview(botId, notes); toast.success('Rejected'); onUpdate?.(); loadAudit(); }
    catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };

  if (!botId) return <EmptyHint>Save the bot to configure governance.</EmptyHint>;

  const state = bot?.publish_state || 'draft';
  const stateColor = {
    draft: 'bg-gray-100 text-gray-700',
    pending_review: 'bg-amber-100 text-amber-800',
    published: 'bg-emerald-100 text-emerald-800',
    rejected: 'bg-red-100 text-red-700',
  }[state] || 'bg-gray-100 text-gray-700';

  return (
    <Card title="Governance" accent="rose" desc="Publish review workflow, restricted topics and audit trail.">
      <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-rose-600" />
          <span className="font-medium">Publish State:</span>
          <span className={`px-2 py-0.5 rounded text-xs font-medium ${stateColor}`} data-testid="gov-publish-state">{state}</span>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Review notes</label>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows={2}
            data-testid="gov-notes-input"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg"
            placeholder="Optional context for the reviewer / decision."
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <Btn color="amber" onClick={submit} disabled={!['draft', 'rejected'].includes(state)} testId="gov-request-review">
            <Send className="h-4 w-4" /> Request Review
          </Btn>
          <Btn color="green" onClick={approve} disabled={state !== 'pending_review'} testId="gov-approve">
            <Check className="h-4 w-4" /> Approve & Publish
          </Btn>
          <Btn color="red" onClick={reject} disabled={state !== 'pending_review'} testId="gov-reject">
            <AlertTriangle className="h-4 w-4" /> Reject
          </Btn>
        </div>
      </div>

      <div className="bg-white border border-gray-200 rounded-lg p-4">
        <label className="block text-sm font-medium text-gray-700 mb-1">Restricted topics (one per line)</label>
        <textarea
          value={restricted}
          onChange={(e) => setRestricted(e.target.value)}
          rows={3}
          data-testid="gov-restricted-topics"
          className="w-full px-3 py-2 border border-gray-300 rounded-lg font-mono text-xs"
          placeholder="medical advice&#10;legal advice&#10;competitor names"
        />
        <div className="mt-2">
          <Btn onClick={saveTopics} disabled={saving} testId="gov-save-topics">
            {saving ? 'Saving…' : 'Save Topics'}
          </Btn>
        </div>
      </div>

      <div>
        <div className="flex items-center justify-between mb-2">
          <h4 className="font-medium text-gray-900">Audit Logs</h4>
          <Btn color="gray" size="sm" onClick={loadAudit} testId="gov-audit-refresh">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Btn>
        </div>
        {audit.length === 0 ? <EmptyHint>No audit logs yet.</EmptyHint> : (
          <div className="bg-white border border-gray-200 rounded-lg divide-y divide-gray-100 max-h-72 overflow-y-auto">
            {audit.map((a) => (
              <div key={a.id} className="px-3 py-2 text-xs flex items-center justify-between">
                <div>
                  <span className="font-medium">{a.action_type}</span>
                  {a.actor_id && <span className="text-gray-500"> by {a.actor_id.slice(0, 8)}…</span>}
                </div>
                <span className="text-gray-400">{new Date(a.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
};
