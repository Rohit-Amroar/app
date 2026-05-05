/**
 * Phase 6 — BotStudioPage (new 4-section builder).
 *
 * Sections (left nav):
 *   1. Basic Details
 *   2. Knowledge Sources
 *   3. Data Capture
 *   4. Intent Flows
 *
 * Top bar:  Test Console (stub) · Embed (stub) · Save Bot
 *
 * Reuses:
 *   • <KnowledgeSourceManager>  — knowledge CRUD (unchanged)
 *   • IntentFlowsEditor        — the new vertical flow editor
 *
 * Legacy 10-step wizard remains available at /setup/chatbot-manager/legacy-edit/{id}.
 */
import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, Save, Sparkles, BookOpen, Database, GitBranch, Beaker, Code2,
  Plus, Trash2, ChevronRight, MoreHorizontal, SlidersHorizontal,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';
import KnowledgeSourceManager from '../components/KnowledgeSourceManager';
import IntentFlowsEditor from '../components/IntentFlowsEditor';
import TestConsoleDrawer from '../components/TestConsoleDrawer';
import EmbedModal from '../components/EmbedModal';
import AdvancedSettingsDrawer from '../components/AdvancedSettingsDrawer';

const SECTIONS = [
  { key: 'basic',     label: 'Basic Details',     icon: Sparkles,  desc: 'Name, greeting, branding' },
  { key: 'knowledge', label: 'Knowledge Sources', icon: BookOpen,  desc: 'Train your bot' },
  { key: 'data',      label: 'Data Capture',      icon: Database,  desc: 'What to collect' },
  { key: 'flows',     label: 'Intent Flows',      icon: GitBranch, desc: 'Conversation logic' },
];

const newBotDefaults = () => ({
  name: '',
  description: '',
  avatar_url: '',
  welcome_message: 'Hi! How can I help you today?',
  fallback_message: "I'm not sure I caught that. Could you rephrase?",
  default_follow_up_message: 'What else can I help you with?',
  greeting_behavior: 'click_to_open',
  pre_chat_form_enabled: false,
  pre_chat_form_fields: [],
  knowledge_sources: [],
  intents: [],
  model: 'gemini-2.5-flash',
  temperature: 0.7,
  max_tokens: 500,
});

const BotStudioPage = () => {
  const navigate = useNavigate();
  const { botId } = useParams();
  const isEditMode = !!botId;

  const [bot, setBot] = useState(newBotDefaults());
  const [section, setSection] = useState('basic');
  const [activeIntentId, setActiveIntentId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testConsoleOpen, setTestConsoleOpen] = useState(false);
  const [embedOpen, setEmbedOpen] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const loadBot = async () => {
    if (!botId) return;
    setLoading(true);
    try {
      const data = await chatbotService.getBot(botId);
      setBot({ ...newBotDefaults(), ...data });
      if (data.intents?.length && !activeIntentId) {
        setActiveIntentId(data.intents[0].id);
      }
    } catch (e) {
      toast.error('Failed to load bot');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadBot(); }, [botId]);

  const set = (patch) => setBot((b) => ({ ...b, ...patch }));

  const handleSave = async () => {
    if (!bot.name?.trim()) return toast.error('Bot name is required');
    setSaving(true);
    try {
      if (isEditMode) {
        const payload = {
          name: bot.name,
          description: bot.description,
          avatar_url: bot.avatar_url,
          welcome_message: bot.welcome_message,
          fallback_message: bot.fallback_message,
          default_follow_up_message: bot.default_follow_up_message,
          greeting_behavior: bot.greeting_behavior,
          pre_chat_form_enabled: bot.pre_chat_form_enabled,
          pre_chat_form_fields: bot.pre_chat_form_fields,
          intents: bot.intents,
          model: bot.model,
          temperature: bot.temperature,
          max_tokens: bot.max_tokens,
        };
        await chatbotService.updateBot(botId, payload);
        toast.success('Bot saved');
        await loadBot();
      } else {
        const created = await chatbotService.createBot({
          name: bot.name,
          description: bot.description,
          avatar_url: bot.avatar_url,
          welcome_message: bot.welcome_message,
          fallback_message: bot.fallback_message,
          model: bot.model,
          temperature: bot.temperature,
          max_tokens: bot.max_tokens,
        });
        toast.success('Bot created');
        navigate(`/setup/chatbot-manager/edit/${created.id}`);
      }
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-indigo-600 mx-auto" />
          <p className="mt-3 text-gray-600 text-sm">Loading bot…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* ── Top bar ───────────────────────────────────────────── */}
      <header className="bg-white border-b border-gray-200 px-6 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/setup/chatbot-manager')}
              className="text-gray-600 hover:text-gray-900"
              data-testid="studio-back"
            >
              <ArrowLeft className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-lg font-semibold text-gray-900" data-testid="studio-title">
                {isEditMode ? bot.name || 'Untitled Bot' : 'New Bot'}
              </h1>
              <p className="text-xs text-gray-500">
                {isEditMode ? `Bot ID: ${botId.slice(0, 8)}…` : 'Configure the basics, then train, capture, and orchestrate.'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => isEditMode ? setTestConsoleOpen(true) : toast.error('Save the bot first')}
              className="hidden sm:inline-flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
              data-testid="studio-test-console-btn"
            >
              <Beaker className="h-4 w-4" /> Test Console
            </button>
            <button
              onClick={() => isEditMode ? setEmbedOpen(true) : toast.error('Save the bot first')}
              className="hidden sm:inline-flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
              data-testid="studio-embed-btn"
            >
              <Code2 className="h-4 w-4" /> Embed
            </button>
            <button
              onClick={() => isEditMode ? setAdvancedOpen(true) : toast.error('Save the bot first')}
              className="hidden md:inline-flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
              data-testid="studio-advanced-btn"
              title="Advanced settings"
            >
              <SlidersHorizontal className="h-4 w-4" /> Advanced
            </button>
            {isEditMode && (
              <button
                onClick={() => navigate(`/setup/chatbot-manager/legacy-edit/${botId}`)}
                className="hidden md:inline-flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50 text-gray-600"
                data-testid="studio-legacy-link"
                title="Open the legacy 10-step builder"
              >
                <MoreHorizontal className="h-4 w-4" /> Legacy
              </button>
            )}
            <button
              onClick={handleSave}
              disabled={saving || !bot.name}
              className="inline-flex items-center gap-1 px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
              data-testid="studio-save-btn"
            >
              <Save className="h-4 w-4" /> {saving ? 'Saving…' : 'Save Bot'}
            </button>
          </div>
        </div>
      </header>

      {/* ── Body ──────────────────────────────────────────────── */}
      <div className="flex h-[calc(100vh-64px)]">
        {/* Left nav */}
        <aside className="w-64 bg-white border-r border-gray-200 p-3 overflow-y-auto">
          {SECTIONS.map((s) => {
            const Icon = s.icon;
            const active = section === s.key;
            return (
              <button
                key={s.key}
                onClick={() => setSection(s.key)}
                data-testid={`studio-nav-${s.key}`}
                className={`w-full text-left p-3 rounded-lg mb-1 flex items-start gap-3 transition ${
                  active ? 'bg-indigo-50 border border-indigo-200' : 'hover:bg-gray-50 border border-transparent'
                }`}
              >
                <div className={`p-2 rounded-lg ${active ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-600'}`}>
                  <Icon className="h-4 w-4" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className={`text-sm font-medium ${active ? 'text-indigo-900' : 'text-gray-900'}`}>{s.label}</div>
                  <div className="text-xs text-gray-500 truncate">{s.desc}</div>
                </div>
              </button>
            );
          })}
        </aside>

        {/* Section content */}
        <main className="flex-1 overflow-y-auto p-6">
          <div className="max-w-4xl mx-auto">
            {section === 'basic' && (
              <BasicDetails bot={bot} set={set} />
            )}
            {section === 'knowledge' && (
              isEditMode ? (
                <KnowledgeSourceManager
                  botId={botId}
                  sources={bot.knowledge_sources || []}
                  onUpdate={(srcs) => set({ knowledge_sources: srcs })}
                />
              ) : (
                <SaveFirstHint />
              )
            )}
            {section === 'data' && (
              <DataCaptureSimple bot={bot} set={set} />
            )}
            {section === 'flows' && (
              isEditMode ? (
                <IntentFlowsSection
                  botId={botId}
                  bot={bot}
                  set={set}
                  activeIntentId={activeIntentId}
                  setActiveIntentId={setActiveIntentId}
                  onSaved={loadBot}
                />
              ) : (
                <SaveFirstHint />
              )
            )}
          </div>
        </main>
      </div>

      {/* Test Console drawer */}
      {testConsoleOpen && isEditMode && (
        <TestConsoleDrawer botId={botId} bot={bot} onClose={() => setTestConsoleOpen(false)} />
      )}
      {embedOpen && isEditMode && (
        <EmbedModal
          botId={botId}
          bot={bot}
          onClose={() => setEmbedOpen(false)}
          onSaved={loadBot}
        />
      )}
      {advancedOpen && isEditMode && (
        <AdvancedSettingsDrawer
          botId={botId}
          bot={bot}
          onClose={() => setAdvancedOpen(false)}
          onSaved={loadBot}
        />
      )}
    </div>
  );
};

// ─────────────────────────────────────────────
const SaveFirstHint = () => (
  <div className="bg-amber-50 border border-amber-200 rounded-lg p-6 text-center" data-testid="save-first-hint">
    <p className="text-sm text-amber-900">
      Save the bot first (top bar → Save Bot) to unlock this section.
    </p>
  </div>
);

// ─────────────────────────────────────────────
const BasicDetails = ({ bot, set }) => (
  <div className="space-y-5">
    <div>
      <h2 className="text-xl font-semibold text-gray-900">Basic Details</h2>
      <p className="text-sm text-gray-500">How the bot identifies itself and greets visitors.</p>
    </div>

    <Field label="Bot name *">
      <input
        data-testid="basic-name"
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.name}
        onChange={(e) => set({ name: e.target.value })}
        placeholder="e.g. Order Support Bot"
      />
    </Field>

    <Field label="Description">
      <textarea
        data-testid="basic-description"
        rows={2}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.description}
        onChange={(e) => set({ description: e.target.value })}
        placeholder="What does this bot do?"
      />
    </Field>

    <Field label="Avatar image URL">
      <input
        data-testid="basic-avatar-url"
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.avatar_url || ''}
        onChange={(e) => set({ avatar_url: e.target.value })}
        placeholder="https://…/avatar.png"
      />
      <p className="text-xs text-gray-400 mt-1">Local file upload coming next pass.</p>
    </Field>

    <Field label="Greeting message">
      <textarea
        data-testid="basic-welcome"
        rows={2}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.welcome_message}
        onChange={(e) => set({ welcome_message: e.target.value })}
      />
    </Field>

    <Field label="Greeting behavior">
      <div className="flex items-center gap-4">
        {[
          { mode: 'click_to_open', label: 'Click-to-open (recommended)' },
          { mode: 'auto_open', label: 'Auto-open on page load' },
        ].map(({ mode, label }) => (
          <label key={mode} className="inline-flex items-center gap-2 text-sm cursor-pointer">
            <input
              type="radio"
              name="greeting-behavior"
              data-testid={`basic-greeting-${mode}`}
              checked={bot.greeting_behavior === mode}
              onChange={() => set({ greeting_behavior: mode })}
            />
            {label}
          </label>
        ))}
      </div>
    </Field>

    <Field label="Default follow-up message">
      <input
        data-testid="basic-followup"
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.default_follow_up_message || ''}
        onChange={(e) => set({ default_follow_up_message: e.target.value })}
        placeholder="What else can I help you with?"
      />
    </Field>

    <Field label="Fallback message (when nothing matches)">
      <input
        data-testid="basic-fallback"
        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
        value={bot.fallback_message}
        onChange={(e) => set({ fallback_message: e.target.value })}
      />
    </Field>
  </div>
);

const Field = ({ label, children }) => (
  <div>
    <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
    {children}
  </div>
);

// ─────────────────────────────────────────────
const DataCaptureSimple = ({ bot, set }) => {
  const fields = bot.pre_chat_form_fields || [];
  const updateField = (idx, patch) => {
    const next = fields.map((f, i) => (i === idx ? { ...f, ...patch } : f));
    const patchOut = { pre_chat_form_fields: next };
    // Auto-enable the gate the moment the user adds any pre_chat / both field.
    const hasPreChat = next.some((f) => ['pre_chat', 'both'].includes(f.capture_mode || 'pre_chat'));
    if (hasPreChat && !bot.pre_chat_form_enabled) patchOut.pre_chat_form_enabled = true;
    set(patchOut);
  };
  const addField = () => {
    const next = [
      ...fields,
      {
        name: `field_${fields.length + 1}`,
        label: 'Label',
        type: 'text',
        required: true,
        capture_mode: 'pre_chat',
        validation: '',
        help_text: '',
      },
    ];
    set({ pre_chat_form_fields: next, pre_chat_form_enabled: true });
  };
  const removeField = (idx) =>
    set({ pre_chat_form_fields: fields.filter((_, i) => i !== idx) });

  const captureCounts = fields.reduce((acc, f) => {
    const m = f.capture_mode || 'pre_chat';
    acc[m] = (acc[m] || 0) + 1;
    return acc;
  }, {});
  const preChatFieldCount = (captureCounts.pre_chat || 0) + (captureCounts.both || 0);
  const showGateOffWarning = preChatFieldCount > 0 && !bot.pre_chat_form_enabled;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-gray-900">Data Capture</h2>
        <p className="text-sm text-gray-500">
          Define reference variables the bot collects. Pre-chat fields appear before the first message;
          conversational fields are gathered naturally inside Intent Flows via Ask-for-Information nodes.
        </p>
      </div>

      {showGateOffWarning && (
        <div
          className="bg-amber-50 border border-amber-300 rounded-lg p-3 text-sm text-amber-900 flex items-start gap-2"
          data-testid="data-gate-warning"
        >
          <span className="font-medium">⚠ Pre-chat gate is OFF</span>
          <span>
            You have {preChatFieldCount} pre-chat field{preChatFieldCount !== 1 ? 's' : ''} configured but the
            gate is disabled, so the conversation won't be blocked. Toggle the switch ON below to enforce it.
          </span>
        </div>
      )}

      <div className="bg-white border border-gray-200 rounded-lg p-4 flex items-center justify-between">
        <div>
          <div className="font-medium text-gray-900">Pre-chat form gate</div>
          <div className="text-xs text-gray-500">
            When ON, the bot blocks the conversation until pre-chat fields are filled.
            {preChatFieldCount > 0 && (
              <span className="ml-1 text-indigo-700">
                {preChatFieldCount} pre-chat field{preChatFieldCount !== 1 ? 's' : ''} configured.
              </span>
            )}
          </div>
        </div>
        <label className="inline-flex items-center cursor-pointer">
          <input
            type="checkbox"
            data-testid="data-prechat-toggle"
            checked={!!bot.pre_chat_form_enabled}
            onChange={(e) => set({ pre_chat_form_enabled: e.target.checked })}
            className="sr-only peer"
          />
          <div className="w-11 h-6 bg-gray-200 peer-checked:bg-indigo-600 rounded-full relative transition">
            <div className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition ${bot.pre_chat_form_enabled ? 'translate-x-5' : ''}`} />
          </div>
        </label>
      </div>

      <div className="space-y-3">
        {fields.length === 0 && (
          <div className="bg-gray-50 border border-gray-200 rounded-lg p-6 text-center text-sm text-gray-500">
            No fields yet. Add one to start capturing customer data.
          </div>
        )}
        {fields.map((f, idx) => (
          <DataField
            key={idx}
            field={f}
            onChange={(patch) => updateField(idx, patch)}
            onRemove={() => removeField(idx)}
            testIdSuffix={idx}
          />
        ))}
        <button
          onClick={addField}
          data-testid="data-add-field"
          className="inline-flex items-center gap-1 text-sm px-3 py-1.5 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <Plus className="h-4 w-4" /> Add Field
        </button>
        {fields.length > 0 && (
          <p className="text-xs text-gray-400 mt-2">
            Each field doubles as a reference variable. Use it anywhere — message text or Ask-for-Information
            nodes — as <code>{`{{name}}`}</code>.
          </p>
        )}
      </div>
    </div>
  );
};

const VALIDATION_PRESETS = {
  email: '^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$',
  phone: '^\\+?[0-9 ()\\-]{7,}$',
  number: '^-?[0-9]+(\\.[0-9]+)?$',
  date: '^\\d{4}-\\d{2}-\\d{2}$',
};

const DataField = ({ field, onChange, onRemove, testIdSuffix }) => {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-2" data-testid={`data-field-${testIdSuffix}`}>
      <div className="grid grid-cols-12 gap-2 items-center">
        <input
          className="col-span-3 px-2 py-1.5 border rounded text-sm font-mono"
          placeholder="variable_name"
          data-testid={`data-field-${testIdSuffix}-name`}
          value={field.name}
          onChange={(e) => onChange({ name: e.target.value.replace(/\s+/g, '_') })}
        />
        <input
          className="col-span-3 px-2 py-1.5 border rounded text-sm"
          placeholder="Label shown to user"
          data-testid={`data-field-${testIdSuffix}-label`}
          value={field.label}
          onChange={(e) => onChange({ label: e.target.value })}
        />
        <select
          className="col-span-2 px-2 py-1.5 border rounded text-sm"
          data-testid={`data-field-${testIdSuffix}-type`}
          value={field.type}
          onChange={(e) => {
            const t = e.target.value;
            const patch = { type: t };
            if (!field.validation && VALIDATION_PRESETS[t]) patch.validation = VALIDATION_PRESETS[t];
            onChange(patch);
          }}
        >
          <option value="text">text</option>
          <option value="email">email</option>
          <option value="phone">phone</option>
          <option value="number">number</option>
          <option value="date">date</option>
          <option value="long_text">long text</option>
        </select>
        <select
          className="col-span-3 px-2 py-1.5 border rounded text-sm"
          data-testid={`data-field-${testIdSuffix}-mode`}
          value={field.capture_mode || 'pre_chat'}
          onChange={(e) => onChange({ capture_mode: e.target.value })}
          title="When to ask for this field"
        >
          <option value="pre_chat">Pre-chat (block start)</option>
          <option value="conversational">Conversational (in flow)</option>
          <option value="both">Both</option>
        </select>
        <button onClick={onRemove} className="col-span-1 text-red-600 hover:bg-red-50 p-2 rounded justify-self-end">
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
      <div className="grid grid-cols-12 gap-2 items-center">
        <label className="col-span-2 text-xs flex items-center gap-1">
          <input
            type="checkbox"
            checked={!!field.required}
            onChange={(e) => onChange({ required: e.target.checked })}
            data-testid={`data-field-${testIdSuffix}-required`}
          />
          required
        </label>
        <input
          className="col-span-5 px-2 py-1.5 border rounded text-xs font-mono"
          placeholder="validation regex (optional)"
          data-testid={`data-field-${testIdSuffix}-validation`}
          value={field.validation || ''}
          onChange={(e) => onChange({ validation: e.target.value })}
        />
        <input
          className="col-span-5 px-2 py-1.5 border rounded text-xs"
          placeholder="help text shown under the field"
          value={field.help_text || ''}
          onChange={(e) => onChange({ help_text: e.target.value })}
        />
      </div>
    </div>
  );
};

// ─────────────────────────────────────────────
const IntentFlowsSection = ({ botId, bot, set, activeIntentId, setActiveIntentId, onSaved }) => {
  const intents = bot.intents || [];
  const active = intents.find((i) => i.id === activeIntentId) || intents[0];

  // Persist intents[] to backend so the new intent_id is reachable by the
  // flow API before the user clicks Save Flow. Returns true on success.
  const persistIntents = async (nextIntents) => {
    try {
      await chatbotService.updateBot(botId, { intents: nextIntents });
      return true;
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Failed to save intent');
      return false;
    }
  };

  const createIntent = async () => {
    const id = `intent_${Date.now()}`;
    const newIntent = {
      id,
      name: 'New Intent',
      description: '',
      example_phrases: [],
      enabled: true,
      route_type: 'knowledge_answer',
      response_strategy: 'knowledge',
      response_config: {},
      confidence_threshold: 0.62,
      quick_action_label: '',
      allowed_source_ids: [],
      flow_definition: {},
    };
    const next = [...intents, newIntent];
    set({ intents: next });
    setActiveIntentId(id);
    // Persist immediately so PUT /intents/{id}/flow can resolve it.
    const ok = await persistIntents(next);
    if (ok) onSaved?.();
  };

  const updateIntent = (id, patch) =>
    set({ intents: intents.map((i) => (i.id === id ? { ...i, ...patch } : i)) });

  const removeIntent = async (id) => {
    if (!window.confirm('Delete this intent?')) return;
    const next = intents.filter((i) => i.id !== id);
    set({ intents: next });
    if (activeIntentId === id) setActiveIntentId(null);
    const ok = await persistIntents(next);
    if (ok) onSaved?.();
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">Intent Flows</h2>
          <p className="text-sm text-gray-500">
            Each intent runs a flow — a list of steps the bot follows when triggered.
          </p>
        </div>
        <button
          onClick={createIntent}
          data-testid="intents-create"
          className="inline-flex items-center gap-1 px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" /> New Intent
        </button>
      </div>

      <div className="grid grid-cols-12 gap-4">
        {/* Intent list */}
        <div className="col-span-4 bg-white border border-gray-200 rounded-lg p-2 max-h-[70vh] overflow-y-auto" data-testid="intent-list">
          {intents.length === 0 ? (
            <p className="text-sm text-gray-500 p-3">No intents yet. Create one to start.</p>
          ) : intents.map((it) => (
            <button
              key={it.id}
              onClick={() => setActiveIntentId(it.id)}
              data-testid={`intent-row-${it.id}`}
              className={`w-full text-left p-3 rounded-lg flex items-center justify-between gap-2 ${
                activeIntentId === it.id ? 'bg-indigo-50 border border-indigo-200' : 'hover:bg-gray-50'
              }`}
            >
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium text-gray-900 truncate">{it.name}</div>
                <div className="text-xs text-gray-500 truncate">
                  {(it.flow_definition?.nodes?.length || 0)} nodes
                  {!it.enabled && <span className="ml-2 text-amber-600">disabled</span>}
                </div>
              </div>
              <ChevronRight className="h-4 w-4 text-gray-400" />
            </button>
          ))}
        </div>

        {/* Right: intent meta + flow editor */}
        <div className="col-span-8 space-y-4">
          {!active ? (
            <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-800">
              Select or create an intent on the left.
            </div>
          ) : (
            <>
              <IntentMetaCard
                intent={active}
                bot={bot}
                onChange={(patch) => updateIntent(active.id, patch)}
                onDelete={() => removeIntent(active.id)}
              />
              <IntentFlowsEditor
                botId={botId}
                intent={active}
                onSaved={onSaved}
                onBeforeSave={async () => persistIntents(intents)}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
};

const IntentMetaCard = ({ intent, bot, onChange, onDelete }) => {
  const phrases = (intent.example_phrases || []).join('\n');
  const sources = bot.knowledge_sources || [];
  const allowed = intent.allowed_source_ids || [];
  const toggleSrc = (sid) => {
    const next = allowed.includes(sid) ? allowed.filter((x) => x !== sid) : [...allowed, sid];
    onChange({ allowed_source_ids: next });
  };
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <input
            data-testid="intent-name"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg font-medium"
            value={intent.name}
            onChange={(e) => onChange({ name: e.target.value })}
          />
        </div>
        <div className="flex items-center gap-2 ml-3">
          <label className="inline-flex items-center gap-1 text-xs">
            <input
              data-testid="intent-enabled"
              type="checkbox"
              checked={intent.enabled !== false}
              onChange={(e) => onChange({ enabled: e.target.checked })}
            />
            enabled
          </label>
          <button onClick={onDelete} className="text-red-600 hover:bg-red-50 p-2 rounded" data-testid="intent-delete">
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>
      <textarea
        data-testid="intent-description"
        rows={2}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
        placeholder="Describe when this intent should trigger…"
        value={intent.description || ''}
        onChange={(e) => onChange({ description: e.target.value })}
      />
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-gray-600 mb-1">Quick action chip label (optional)</label>
          <input
            data-testid="intent-quick-action"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
            placeholder="e.g. Track my order"
            value={intent.quick_action_label || ''}
            onChange={(e) => onChange({ quick_action_label: e.target.value })}
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Confidence threshold</label>
          <input
            type="number" min="0" max="1" step="0.01"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
            value={intent.confidence_threshold ?? 0.62}
            onChange={(e) => onChange({ confidence_threshold: parseFloat(e.target.value) })}
          />
        </div>
      </div>
      <div>
        <label className="block text-xs text-gray-600 mb-1">Example phrases (one per line)</label>
        <textarea
          data-testid="intent-phrases"
          rows={3}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono"
          placeholder="Where is my order?&#10;Track my shipment&#10;Order status"
          value={phrases}
          onChange={(e) => onChange({ example_phrases: e.target.value.split('\n').map((s) => s.trim()).filter(Boolean) })}
        />
      </div>
      {sources.length > 0 && (
        <div>
          <label className="block text-xs text-gray-600 mb-1">Knowledge sources used by this intent</label>
          <div className="flex flex-wrap gap-2">
            <span className="text-xs text-gray-400">{allowed.length === 0 ? 'using ALL sources' : `${allowed.length} selected`}</span>
            {sources.map((s) => (
              <button
                key={s.id}
                onClick={() => toggleSrc(s.id)}
                data-testid={`intent-src-${s.id}`}
                className={`px-2 py-1 rounded-full text-xs border ${
                  allowed.includes(s.id) ? 'bg-indigo-100 border-indigo-300 text-indigo-800' : 'bg-white border-gray-300 text-gray-700'
                }`}
              >
                {s.name}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default BotStudioPage;
