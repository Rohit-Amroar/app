/**
 * Phase 6 H — Advanced Settings drawer.
 *
 * Hidden by default. Surfaces power-user controls without polluting
 * the main 4-section builder.
 *
 * Sections:
 *   1. Model & Provider          (model, temperature, max_tokens)
 *   2. Restricted Topics         (governance safety list)
 *   3. Session & Timeouts        (session, idle, auto-close)
 *   4. Fallback Behavior
 *   5. Rate Limits               (mirrors Embed → Rate Limits, kept here for completeness)
 *   6. Governance shortcuts      (Request review · Approve · Reject)
 */
import React, { useEffect, useState } from 'react';
import {
  X, Cpu, ShieldAlert, Clock, ZapOff, Gauge, GitPullRequest,
  Send, Check, AlertTriangle, RotateCcw,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';

const Section = ({ icon: Icon, title, desc, children, testId }) => (
  <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-3" data-testid={testId}>
    <div className="flex items-start gap-2">
      <Icon className="h-5 w-5 text-indigo-600 mt-0.5" />
      <div>
        <h4 className="font-medium text-gray-900">{title}</h4>
        {desc && <p className="text-xs text-gray-500">{desc}</p>}
      </div>
    </div>
    {children}
  </div>
);

const AdvancedSettingsDrawer = ({ botId, bot, onClose, onSaved }) => {
  const [draft, setDraft] = useState({
    model: bot?.model || 'gemini-2.5-flash',
    temperature: bot?.temperature ?? 0.7,
    max_tokens: bot?.max_tokens ?? 500,
    restricted_topics: (bot?.restricted_topics || []).join('\n'),
    idle_timeout_seconds: bot?.idle_timeout_seconds ?? 600,
    auto_close_after_seconds: bot?.auto_close_after_seconds ?? 1800,
    auto_close_enabled: bot?.auto_close_enabled ?? true,
    session_timeout_seconds: bot?.session_timeout_seconds ?? 3600,
    fallback_behavior: bot?.fallback_behavior || 'knowledge',
    fallback_message: bot?.fallback_message || '',
    rate_limit_per_minute_ip: bot?.rate_limit_per_minute_ip ?? 20,
    rate_limit_per_minute_bot: bot?.rate_limit_per_minute_bot ?? 200,
  });
  const [saving, setSaving] = useState(false);
  const [reviewNotes, setReviewNotes] = useState('');
  // Local copy so the governance badge updates instantly after request/approve/reject.
  const [publishState, setPublishState] = useState(bot?.publish_state || 'draft');

  useEffect(() => {
    setPublishState(bot?.publish_state || 'draft');
  }, [bot?.publish_state]);

  useEffect(() => {
    if (!bot) return;
    setDraft((d) => ({
      ...d,
      model: bot.model || 'gemini-2.5-flash',
      temperature: bot.temperature ?? 0.7,
      max_tokens: bot.max_tokens ?? 500,
      restricted_topics: (bot.restricted_topics || []).join('\n'),
      idle_timeout_seconds: bot.idle_timeout_seconds ?? 600,
      auto_close_after_seconds: bot.auto_close_after_seconds ?? 1800,
      auto_close_enabled: bot.auto_close_enabled ?? true,
      session_timeout_seconds: bot.session_timeout_seconds ?? 3600,
      fallback_behavior: bot.fallback_behavior || 'knowledge',
      fallback_message: bot.fallback_message || '',
      rate_limit_per_minute_ip: bot.rate_limit_per_minute_ip ?? 20,
      rate_limit_per_minute_bot: bot.rate_limit_per_minute_bot ?? 200,
    }));
  }, [bot]);

  const set = (patch) => setDraft((d) => ({ ...d, ...patch }));

  const handleSave = async () => {
    setSaving(true);
    try {
      await chatbotService.updateBot(botId, {
        model: draft.model,
        temperature: parseFloat(draft.temperature) || 0,
        max_tokens: parseInt(draft.max_tokens, 10) || 500,
        restricted_topics: draft.restricted_topics.split('\n').map((s) => s.trim()).filter(Boolean),
        idle_timeout_seconds: parseInt(draft.idle_timeout_seconds, 10) || 600,
        auto_close_after_seconds: parseInt(draft.auto_close_after_seconds, 10) || 1800,
        auto_close_enabled: !!draft.auto_close_enabled,
        session_timeout_seconds: parseInt(draft.session_timeout_seconds, 10) || 3600,
        fallback_behavior: draft.fallback_behavior,
        fallback_message: draft.fallback_message,
        rate_limit_per_minute_ip: parseInt(draft.rate_limit_per_minute_ip, 10) || 20,
        rate_limit_per_minute_bot: parseInt(draft.rate_limit_per_minute_bot, 10) || 200,
      });
      toast.success('Advanced settings saved');
      onSaved?.();
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const requestReview = async () => {
    try {
      const res = await chatbotService.requestReview(botId, reviewNotes);
      setPublishState(res?.publish_state || 'pending_review');
      toast.success('Review requested');
      onSaved?.();
    } catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };
  const approve = async () => {
    try {
      const res = await chatbotService.approveReview(botId, reviewNotes);
      setPublishState(res?.publish_state || 'published');
      toast.success('Approved & published');
      onSaved?.();
    } catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };
  const reject = async () => {
    try {
      const res = await chatbotService.rejectReview(botId, reviewNotes);
      setPublishState(res?.publish_state || 'rejected');
      toast.success('Rejected');
      onSaved?.();
    } catch (e) { toast.error(e.response?.data?.detail || 'Failed'); }
  };

  const stateColor = {
    draft: 'bg-gray-100 text-gray-700',
    pending_review: 'bg-amber-100 text-amber-800',
    published: 'bg-emerald-100 text-emerald-800',
    rejected: 'bg-red-100 text-red-700',
  }[publishState] || 'bg-gray-100 text-gray-700';

  return (
    <div className="fixed inset-0 z-40 flex" data-testid="advanced-drawer">
      <div className="flex-1 bg-black/40" onClick={onClose} />
      <div className="w-full max-w-xl bg-white shadow-2xl flex flex-col h-screen">
        {/* Header */}
        <div className="px-5 py-3 border-b border-gray-200 flex items-center justify-between bg-gray-900 text-white">
          <div>
            <div className="text-xs opacity-75">Advanced</div>
            <div className="font-semibold">Settings</div>
          </div>
          <button onClick={onClose} className="p-1.5 hover:bg-white/15 rounded" data-testid="adv-close-btn">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          <Section icon={Cpu} title="Model & Provider" desc="LLM used for generation." testId="adv-section-model">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs text-gray-600 mb-1">Model</label>
                <select
                  value={draft.model}
                  onChange={(e) => set({ model: e.target.value })}
                  data-testid="adv-model"
                  className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
                >
                  <option value="gemini-2.5-flash">Gemini 2.5 Flash (fast, cheap)</option>
                  <option value="gemini-2.5-pro">Gemini 2.5 Pro (smart)</option>
                  <option value="gpt-4o-mini">GPT-4o-mini</option>
                  <option value="gpt-4o">GPT-4o</option>
                  <option value="claude-sonnet-4-5">Claude Sonnet 4.5</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-gray-600 mb-1">Max tokens</label>
                <input
                  type="number" min="50" max="4000"
                  value={draft.max_tokens}
                  onChange={(e) => set({ max_tokens: e.target.value })}
                  data-testid="adv-max-tokens"
                  className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">
                Temperature: <span className="font-mono">{Number(draft.temperature).toFixed(2)}</span>
              </label>
              <input
                type="range" min="0" max="1" step="0.05"
                value={draft.temperature}
                onChange={(e) => set({ temperature: e.target.value })}
                data-testid="adv-temperature"
                className="w-full"
              />
            </div>
          </Section>

          <Section
            icon={ShieldAlert}
            title="Restricted Topics"
            desc="Topics the bot must refuse to discuss."
            testId="adv-section-restricted"
          >
            <textarea
              rows={3}
              value={draft.restricted_topics}
              onChange={(e) => set({ restricted_topics: e.target.value })}
              data-testid="adv-restricted-topics"
              className="w-full px-3 py-2 border border-gray-300 rounded text-sm font-mono text-xs"
              placeholder={'medical advice\nlegal advice\ncompetitor names'}
            />
          </Section>

          <Section
            icon={Clock}
            title="Session & Timeouts"
            desc="When to consider the visitor idle and close the conversation."
            testId="adv-section-timeouts"
          >
            <div className="grid grid-cols-3 gap-2">
              <NumberCard
                label="Session validity (s)"
                value={draft.session_timeout_seconds}
                onChange={(v) => set({ session_timeout_seconds: v })}
                testId="adv-session-timeout"
              />
              <NumberCard
                label="Idle warn after (s)"
                value={draft.idle_timeout_seconds}
                onChange={(v) => set({ idle_timeout_seconds: v })}
                testId="adv-idle-timeout"
              />
              <NumberCard
                label="Auto-close after (s)"
                value={draft.auto_close_after_seconds}
                onChange={(v) => set({ auto_close_after_seconds: v })}
                testId="adv-autoclose-after"
              />
            </div>
            <label className="inline-flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={!!draft.auto_close_enabled}
                onChange={(e) => set({ auto_close_enabled: e.target.checked })}
                data-testid="adv-autoclose-enabled"
              />
              Enable auto-close behavior
            </label>
          </Section>

          <Section
            icon={ZapOff}
            title="Fallback Behavior"
            desc="What happens when no intent matches and no flow can run."
            testId="adv-section-fallback"
          >
            <select
              value={draft.fallback_behavior}
              onChange={(e) => set({ fallback_behavior: e.target.value })}
              data-testid="adv-fallback-behavior"
              className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
            >
              <option value="knowledge">Use general knowledge (LLM with retrieval)</option>
              <option value="message">Reply with the fallback message below</option>
              <option value="escalate">Escalate to human</option>
            </select>
            <input
              value={draft.fallback_message}
              onChange={(e) => set({ fallback_message: e.target.value })}
              data-testid="adv-fallback-message"
              className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
              placeholder="I'm not sure I caught that. Could you rephrase?"
            />
          </Section>

          <Section
            icon={Gauge}
            title="Rate Limits"
            desc="Soft caps for the public widget. Same fields exposed in the Embed modal."
            testId="adv-section-rate"
          >
            <div className="grid grid-cols-2 gap-2">
              <NumberCard
                label="Per IP (req/min)"
                value={draft.rate_limit_per_minute_ip}
                onChange={(v) => set({ rate_limit_per_minute_ip: v })}
                testId="adv-rate-ip"
              />
              <NumberCard
                label="Per bot (req/min)"
                value={draft.rate_limit_per_minute_bot}
                onChange={(v) => set({ rate_limit_per_minute_bot: v })}
                testId="adv-rate-bot"
              />
            </div>
          </Section>

          <Section
            icon={GitPullRequest}
            title="Governance"
            desc="Request review and publish the bot."
            testId="adv-section-governance"
          >
            <div className="flex items-center gap-2 text-xs">
              <span className="text-gray-600">Publish state:</span>
              <span className={`px-2 py-0.5 rounded font-medium ${stateColor}`} data-testid="adv-publish-state">
                {publishState}
              </span>
            </div>
            <textarea
              rows={2}
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              data-testid="adv-review-notes"
              className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
              placeholder="Optional notes for the reviewer / decision."
            />
            <div className="flex flex-wrap gap-2">
              <button
                onClick={requestReview}
                disabled={!['draft', 'rejected'].includes(publishState)}
                data-testid="adv-request-review"
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-amber-500 text-white rounded text-sm hover:bg-amber-600 disabled:opacity-50"
              >
                <Send className="h-4 w-4" /> Request Review
              </button>
              <button
                onClick={approve}
                disabled={publishState !== 'pending_review'}
                data-testid="adv-approve"
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-emerald-600 text-white rounded text-sm hover:bg-emerald-700 disabled:opacity-50"
              >
                <Check className="h-4 w-4" /> Approve & Publish
              </button>
              <button
                onClick={reject}
                disabled={publishState !== 'pending_review'}
                data-testid="adv-reject"
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-red-600 text-white rounded text-sm hover:bg-red-700 disabled:opacity-50"
              >
                <AlertTriangle className="h-4 w-4" /> Reject
              </button>
            </div>
          </Section>
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-gray-200 flex justify-between gap-2">
          <button
            onClick={() => {
              setDraft({
                ...draft,
                temperature: 0.7,
                idle_timeout_seconds: 600,
                auto_close_after_seconds: 1800,
                session_timeout_seconds: 3600,
                fallback_behavior: 'knowledge',
                rate_limit_per_minute_ip: 20,
                rate_limit_per_minute_bot: 200,
              });
            }}
            className="inline-flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50"
            data-testid="adv-reset-defaults"
          >
            <RotateCcw className="h-4 w-4" /> Reset Defaults
          </button>
          <div className="flex gap-2">
            <button onClick={onClose} className="px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50">
              Cancel
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              data-testid="adv-save-btn"
              className="px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {saving ? 'Saving…' : 'Save Settings'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

const NumberCard = ({ label, value, onChange, testId }) => (
  <div>
    <label className="block text-xs text-gray-600 mb-1">{label}</label>
    <input
      type="number" min="0"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      data-testid={testId}
      className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
    />
  </div>
);

export default AdvancedSettingsDrawer;
