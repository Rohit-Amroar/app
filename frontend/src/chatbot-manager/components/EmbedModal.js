/**
 * Phase 6 G — Embed Modal.
 *
 * Tabs: Embed Code · Domains · Rate Limits · Theme.
 * Surfaces only deployment concerns. Stays separate from the Test Console.
 */
import React, { useEffect, useState } from 'react';
import {
  X, Code2, Globe, Shield, Palette, Copy, Check, AlertTriangle,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';

const TABS = [
  { key: 'code',    label: 'Embed Code',  icon: Code2 },
  { key: 'domains', label: 'Domains',     icon: Globe },
  { key: 'rate',    label: 'Rate Limits', icon: Shield },
  { key: 'theme',   label: 'Theme',       icon: Palette },
];

const DEFAULT_THEME = {
  primary_color: '#4F46E5',
  position: 'bottom-right',
  launcher_label: 'Chat with us',
  avatar_url: '',
};

const EmbedModal = ({ botId, bot, onClose, onSaved }) => {
  const apiBase = process.env.REACT_APP_BACKEND_URL;
  const [tab, setTab] = useState('code');
  const [allowedDomains, setAllowedDomains] = useState((bot?.allowed_domains || []).join('\n'));
  const [rateIp, setRateIp] = useState(bot?.rate_limit_per_minute_ip ?? 20);
  const [rateBot, setRateBot] = useState(bot?.rate_limit_per_minute_bot ?? 200);
  const [theme, setTheme] = useState({ ...DEFAULT_THEME, ...(bot?.widget_theme || {}) });
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setAllowedDomains((bot?.allowed_domains || []).join('\n'));
    setRateIp(bot?.rate_limit_per_minute_ip ?? 20);
    setRateBot(bot?.rate_limit_per_minute_bot ?? 200);
    setTheme({ ...DEFAULT_THEME, ...(bot?.widget_theme || {}) });
  }, [bot]);

  const embedSnippet = `<!-- Cluvik Chatbot -->
<script>
  window.CluvikChatbot = {
    botId: "${botId}",
    apiBase: "${apiBase}",
    theme: ${JSON.stringify(theme, null, 2)
      .split('\n').map((l, i) => i === 0 ? l : '    ' + l).join('\n')}
  };
</script>
<script async src="${apiBase}/widget/cluvik-chat.js"></script>`;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(embedSnippet);
      setCopied(true);
      toast.success('Copied to clipboard');
      setTimeout(() => setCopied(false), 1500);
    } catch {
      toast.error('Copy failed');
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const payload = {
        allowed_domains: allowedDomains.split('\n').map((s) => s.trim()).filter(Boolean),
        rate_limit_per_minute_ip: parseInt(rateIp, 10) || 20,
        rate_limit_per_minute_bot: parseInt(rateBot, 10) || 200,
        widget_theme: theme,
      };
      await chatbotService.updateBot(botId, payload);
      toast.success('Embed settings saved');
      onSaved?.();
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" data-testid="embed-modal">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="px-5 py-3 border-b border-gray-200 flex items-center justify-between">
          <div>
            <div className="text-xs text-gray-500">Deployment</div>
            <div className="text-lg font-semibold text-gray-900">Embed your chatbot</div>
          </div>
          <button onClick={onClose} className="p-1.5 hover:bg-gray-100 rounded" data-testid="embed-close">
            <X className="h-5 w-5 text-gray-600" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-gray-200 px-5">
          {TABS.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              data-testid={`embed-tab-${key}`}
              className={`flex items-center gap-1.5 px-3 py-2 text-sm font-medium border-b-2 -mb-px ${
                tab === key
                  ? 'border-indigo-600 text-indigo-700'
                  : 'border-transparent text-gray-600 hover:text-gray-900'
              }`}
            >
              <Icon className="h-4 w-4" /> {label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          {tab === 'code' && (
            <div className="space-y-3" data-testid="embed-tab-body-code">
              <p className="text-sm text-gray-600">
                Paste the snippet below before <code className="bg-gray-100 px-1 rounded">{'</body>'}</code>{' '}
                on every page where the chatbot should appear.
              </p>
              <div className="relative">
                <pre className="bg-gray-900 text-emerald-300 font-mono text-xs p-4 rounded-lg overflow-x-auto max-h-72">
                  <code>{embedSnippet}</code>
                </pre>
                <button
                  onClick={handleCopy}
                  data-testid="embed-copy-btn"
                  className="absolute top-2 right-2 inline-flex items-center gap-1 px-2 py-1 text-xs bg-gray-800 hover:bg-gray-700 text-white rounded"
                >
                  {copied ? <><Check className="h-3 w-3" /> Copied</> : <><Copy className="h-3 w-3" /> Copy</>}
                </button>
              </div>
              <div className="flex items-start gap-2 bg-amber-50 border border-amber-200 rounded p-3 text-xs text-amber-900">
                <AlertTriangle className="h-4 w-4 flex-shrink-0 mt-0.5" />
                <div>
                  Bot must be <span className="font-medium">published</span> for the widget to respond on customer
                  sites. Use <span className="font-medium">Test Console</span> to iterate on a draft.
                </div>
              </div>
            </div>
          )}

          {tab === 'domains' && (
            <div className="space-y-3" data-testid="embed-tab-body-domains">
              <p className="text-sm text-gray-600">
                Restrict which sites are allowed to load the widget. Leave blank to allow all origins
                (not recommended for production).
              </p>
              <textarea
                rows={6}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg font-mono text-xs"
                placeholder={'example.com\n*.example.com\nshop.example.io'}
                value={allowedDomains}
                onChange={(e) => setAllowedDomains(e.target.value)}
                data-testid="embed-domains-input"
              />
              <p className="text-xs text-gray-500">
                One per line. Wildcards (<code className="bg-gray-100 px-1">*.example.com</code>) supported.
              </p>
            </div>
          )}

          {tab === 'rate' && (
            <div className="space-y-3" data-testid="embed-tab-body-rate">
              <p className="text-sm text-gray-600">
                Soft caps to absorb bursts and protect against abuse.
              </p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Per visitor IP (req/min)</label>
                  <input
                    type="number" min="1"
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                    value={rateIp}
                    onChange={(e) => setRateIp(e.target.value)}
                    data-testid="embed-rate-ip"
                  />
                </div>
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Per bot total (req/min)</label>
                  <input
                    type="number" min="1"
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                    value={rateBot}
                    onChange={(e) => setRateBot(e.target.value)}
                    data-testid="embed-rate-bot"
                  />
                </div>
              </div>
            </div>
          )}

          {tab === 'theme' && (
            <div className="space-y-4" data-testid="embed-tab-body-theme">
              <p className="text-sm text-gray-600">Match the widget to your brand.</p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Primary color</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={theme.primary_color}
                      onChange={(e) => setTheme({ ...theme, primary_color: e.target.value })}
                      data-testid="embed-theme-color"
                      className="h-9 w-12 border border-gray-300 rounded cursor-pointer"
                    />
                    <input
                      className="flex-1 px-3 py-2 border border-gray-300 rounded-lg font-mono text-sm"
                      value={theme.primary_color}
                      onChange={(e) => setTheme({ ...theme, primary_color: e.target.value })}
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Widget position</label>
                  <select
                    value={theme.position}
                    onChange={(e) => setTheme({ ...theme, position: e.target.value })}
                    data-testid="embed-theme-position"
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                  >
                    <option value="bottom-right">Bottom right</option>
                    <option value="bottom-left">Bottom left</option>
                    <option value="top-right">Top right</option>
                    <option value="top-left">Top left</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Launcher label</label>
                  <input
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                    value={theme.launcher_label}
                    onChange={(e) => setTheme({ ...theme, launcher_label: e.target.value })}
                    data-testid="embed-theme-launcher"
                    placeholder="Chat with us"
                  />
                </div>
                <div>
                  <label className="block text-xs text-gray-600 mb-1">Avatar URL (optional)</label>
                  <input
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-xs"
                    value={theme.avatar_url || ''}
                    onChange={(e) => setTheme({ ...theme, avatar_url: e.target.value })}
                    data-testid="embed-theme-avatar"
                    placeholder="https://…/avatar.png"
                  />
                </div>
              </div>

              {/* Live preview */}
              <div className="bg-gray-100 border border-gray-200 rounded-lg p-4 relative" style={{ minHeight: 120 }}>
                <div className="text-xs text-gray-500 mb-2">Live preview</div>
                <div
                  className={`absolute ${
                    theme.position === 'bottom-right' ? 'bottom-3 right-3'
                    : theme.position === 'bottom-left' ? 'bottom-3 left-3'
                    : theme.position === 'top-right' ? 'top-3 right-3'
                    : 'top-3 left-3'
                  } inline-flex items-center gap-2 rounded-full px-4 py-2 shadow-lg text-white text-sm`}
                  style={{ background: theme.primary_color }}
                  data-testid="embed-theme-preview"
                >
                  {theme.avatar_url && (
                    <img src={theme.avatar_url} alt="" className="h-5 w-5 rounded-full" />
                  )}
                  {theme.launcher_label || 'Chat with us'}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-gray-200 flex justify-end gap-2">
          <button onClick={onClose} className="px-3 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-50">
            Close
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            data-testid="embed-save-btn"
            className="px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
          >
            {saving ? 'Saving…' : 'Save Settings'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default EmbedModal;
