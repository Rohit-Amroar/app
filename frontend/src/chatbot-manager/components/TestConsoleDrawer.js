/**
 * Phase 6 — Test Console drawer.
 *
 * Slide-over panel that mounts on top of BotStudioPage. Two columns:
 *   • Left: live chat thread (with pre-chat form gating)
 *   • Right: inspector — detected intent, active flow trace, captured
 *     variables, knowledge sources used, action outcomes, escalation,
 *     event log.
 *
 * Talks to POST /bots/{id}/test-chat (auth-required, bypasses publish &
 * domain checks so customers can iterate on draft bots).
 */
import React, { useEffect, useRef, useState } from 'react';
import {
  X, Send, RotateCcw, Bot, User as UserIcon, Sparkles, GitBranch,
  Database, Zap, AlertTriangle, FileText, Activity,
} from 'lucide-react';
import { toast } from 'react-hot-toast';
import { chatbotService } from '../services/chatbotService';

const InspectorSection = ({ icon: Icon, title, count, children, testId }) => (
  <div className="border-b border-gray-200 pb-3 mb-3" data-testid={testId}>
    <div className="flex items-center gap-2 mb-2">
      <Icon className="h-4 w-4 text-gray-500" />
      <h4 className="text-xs font-semibold uppercase tracking-wide text-gray-700">{title}</h4>
      {typeof count === 'number' && (
        <span className="ml-auto text-xs text-gray-400">{count}</span>
      )}
    </div>
    <div className="text-sm">{children}</div>
  </div>
);

const TestConsoleDrawer = ({ botId, bot, onClose }) => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [conversationId, setConversationId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [debug, setDebug] = useState(null);
  const [requiresPrechat, setRequiresPrechat] = useState(false);
  const [prechatFields, setPrechatFields] = useState([]);
  const [prechatValues, setPrechatValues] = useState({});
  const scrollRef = useRef(null);

  // Seed with the welcome message + auto-trigger pre-chat gate when applicable
  useEffect(() => {
    if (bot?.welcome_message) {
      setMessages([{ role: 'bot', content: bot.welcome_message }]);
    }
    if (bot?.pre_chat_form_enabled && (bot?.pre_chat_form_fields || []).length > 0) {
      setRequiresPrechat(true);
      setPrechatFields(bot.pre_chat_form_fields || []);
    }
  }, [bot]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, debug]);

  const sendTurn = async (content, prechatData = null) => {
    if (!content?.trim() && !prechatData) return;
    if (!prechatData) {
      setMessages((m) => [...m, { role: 'user', content }]);
    }
    setBusy(true);
    try {
      const res = await chatbotService.testChat(botId, content || '__init__', conversationId, prechatData);
      setConversationId(res.conversation_id);
      if (res.requires_prechat) {
        setRequiresPrechat(true);
        setPrechatFields(res.prechat_fields || []);
      } else {
        setRequiresPrechat(false);
        if (res.message) {
          setMessages((m) => [...m, { role: 'bot', content: res.message, intent: res.intent_detected }]);
        }
      }
      setDebug(res.debug || null);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Test chat failed');
    } finally {
      setBusy(false);
    }
  };

  const handleSend = () => {
    const t = input.trim();
    if (!t) return;
    setInput('');
    sendTurn(t);
  };

  const handlePrechatSubmit = () => {
    const missing = prechatFields.filter((f) => f.required && !prechatValues[f.name]);
    if (missing.length) {
      toast.error(`Required: ${missing.map((m) => m.label || m.name).join(', ')}`);
      return;
    }
    sendTurn('', prechatValues);
    setPrechatValues({});
  };

  const handleReset = async () => {
    try {
      if (conversationId) await chatbotService.resetTestChat(botId, conversationId);
      setConversationId(null);
      setMessages(bot?.welcome_message ? [{ role: 'bot', content: bot.welcome_message }] : []);
      setDebug(null);
      if (bot?.pre_chat_form_enabled && (bot?.pre_chat_form_fields || []).length > 0) {
        setRequiresPrechat(true);
        setPrechatFields(bot.pre_chat_form_fields || []);
      }
      setPrechatValues({});
      toast.success('Conversation reset');
    } catch {
      toast.error('Reset failed');
    }
  };

  return (
    <div className="fixed inset-0 z-40 flex" data-testid="test-console-drawer">
      <div className="flex-1 bg-black/40" onClick={onClose} />
      <div className="w-full max-w-5xl bg-white shadow-2xl flex flex-col h-screen">
        {/* Header */}
        <div className="px-5 py-3 border-b border-gray-200 flex items-center justify-between bg-gradient-to-r from-indigo-600 to-violet-600 text-white">
          <div>
            <div className="text-sm opacity-90">Test Console</div>
            <div className="font-semibold">{bot?.name || 'Bot'}</div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleReset}
              data-testid="tc-reset-btn"
              className="inline-flex items-center gap-1 px-3 py-1.5 bg-white/15 hover:bg-white/25 rounded-lg text-sm"
            >
              <RotateCcw className="h-4 w-4" /> Reset
            </button>
            <button
              onClick={onClose}
              data-testid="tc-close-btn"
              className="p-1.5 hover:bg-white/15 rounded"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Body — split */}
        <div className="flex-1 grid grid-cols-12 overflow-hidden">
          {/* Chat */}
          <div className="col-span-7 flex flex-col border-r border-gray-200">
            <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3 bg-gray-50" data-testid="tc-chat-thread">
              {messages.map((m, i) => (
                <div key={i} className={`flex gap-2 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  {m.role === 'bot' && (
                    <div className="w-7 h-7 rounded-full bg-indigo-600 text-white flex items-center justify-center flex-shrink-0">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  <div className={`max-w-[75%] px-3 py-2 rounded-lg text-sm ${
                    m.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-white border border-gray-200'
                  }`}>
                    {m.content}
                    {m.intent && (
                      <div className="mt-1 text-[10px] opacity-70 inline-flex items-center gap-1">
                        <Sparkles className="h-3 w-3" /> intent: {m.intent}
                      </div>
                    )}
                  </div>
                  {m.role === 'user' && (
                    <div className="w-7 h-7 rounded-full bg-gray-300 flex items-center justify-center flex-shrink-0">
                      <UserIcon className="h-4 w-4 text-gray-600" />
                    </div>
                  )}
                </div>
              ))}
              {busy && (
                <div className="flex gap-2 justify-start">
                  <div className="w-7 h-7 rounded-full bg-indigo-600 text-white flex items-center justify-center flex-shrink-0">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="px-3 py-2 rounded-lg bg-white border border-gray-200">
                    <div className="flex gap-1">
                      <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce" style={{ animationDelay: '120ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce" style={{ animationDelay: '240ms' }} />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Pre-chat panel or chat input */}
            {requiresPrechat ? (
              <div className="p-4 border-t border-gray-200 bg-amber-50" data-testid="tc-prechat-form">
                <div className="text-xs font-medium text-amber-900 mb-2 flex items-center gap-1">
                  <AlertTriangle className="h-3 w-3" /> Pre-chat form (required to start)
                </div>
                <div className="space-y-2">
                  {prechatFields.map((f) => (
                    <div key={f.name}>
                      <label className="block text-xs text-gray-700 mb-1">
                        {f.label || f.name}{f.required ? ' *' : ''}
                      </label>
                      <input
                        data-testid={`tc-prechat-${f.name}`}
                        type={f.type === 'number' ? 'number' : f.type === 'email' ? 'email' : 'text'}
                        className="w-full px-2 py-1.5 border border-gray-300 rounded text-sm"
                        value={prechatValues[f.name] || ''}
                        onChange={(e) => setPrechatValues({ ...prechatValues, [f.name]: e.target.value })}
                      />
                    </div>
                  ))}
                </div>
                <button
                  onClick={handlePrechatSubmit}
                  data-testid="tc-prechat-submit"
                  disabled={busy}
                  className="mt-3 w-full px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
                >
                  Start chat
                </button>
              </div>
            ) : (
              <div className="p-3 border-t border-gray-200 flex items-center gap-2">
                <input
                  data-testid="tc-input"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && !busy && handleSend()}
                  placeholder="Type a message..."
                  className="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500"
                />
                <button
                  onClick={handleSend}
                  data-testid="tc-send-btn"
                  disabled={busy || !input.trim()}
                  className="inline-flex items-center gap-1 px-3 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Send className="h-4 w-4" /> Send
                </button>
              </div>
            )}
          </div>

          {/* Inspector */}
          <div className="col-span-5 overflow-y-auto p-4" data-testid="tc-inspector">
            {!debug ? (
              <div className="text-sm text-gray-500 text-center mt-8">
                <Activity className="h-8 w-8 mx-auto mb-2 text-gray-300" />
                Send a message to inspect the bot's behavior.
              </div>
            ) : (
              <>
                <InspectorSection icon={Sparkles} title="Detected Intent" testId="tc-section-intent">
                  {debug.last_intent || (messages[messages.length - 1]?.intent) ? (
                    <div className="bg-indigo-50 border border-indigo-200 rounded px-2 py-1 inline-block text-indigo-900 font-medium">
                      {messages[messages.length - 1]?.intent || debug.last_intent}
                    </div>
                  ) : (
                    <span className="text-gray-400">none</span>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={GitBranch}
                  title="Flow Trace"
                  count={(debug.flow_trace || []).length}
                  testId="tc-section-flow"
                >
                  {(debug.flow_trace || []).length === 0 ? (
                    <span className="text-gray-400">no flow ran</span>
                  ) : (
                    <div className="space-y-1">
                      {debug.flow_trace.map((n, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs bg-white border border-gray-200 rounded px-2 py-1">
                          <span className="font-mono text-gray-400">{i + 1}.</span>
                          <span className="font-medium text-gray-800">{n.type}</span>
                          <span className="font-mono text-gray-400 ml-auto">{(n.id || '').slice(0, 6)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={FileText}
                  title="Captured Variables"
                  count={Object.keys(debug.variables || {}).length}
                  testId="tc-section-variables"
                >
                  {Object.keys(debug.variables || {}).length === 0 ? (
                    <span className="text-gray-400">none yet</span>
                  ) : (
                    <div className="space-y-1">
                      {Object.entries(debug.variables).map(([k, v]) => (
                        <div key={k} className="flex items-center gap-2 text-xs bg-white border border-gray-200 rounded px-2 py-1">
                          <span className="font-mono text-indigo-600">{`{{${k}}}`}</span>
                          <span className="text-gray-600">=</span>
                          <span className="text-gray-900 truncate">{String(v)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={Database}
                  title="Knowledge Hits"
                  count={(debug.knowledge_hits || []).length}
                  testId="tc-section-knowledge"
                >
                  {(debug.knowledge_hits || []).length === 0 ? (
                    <span className="text-gray-400">none</span>
                  ) : (
                    <div className="space-y-1">
                      {debug.knowledge_hits.map((h, i) => (
                        <div key={i} className="text-xs bg-white border border-gray-200 rounded p-2">
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-gray-800 truncate flex-1">{h.source_name}</span>
                            <span className="text-emerald-700 font-mono">{(h.score || 0).toFixed(3)}</span>
                          </div>
                          <div className="text-gray-500 line-clamp-2 mt-1">{h.content}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={Zap}
                  title="Actions Executed"
                  count={(debug.actions || []).length}
                  testId="tc-section-actions"
                >
                  {(debug.actions || []).length === 0 ? (
                    <span className="text-gray-400">none</span>
                  ) : (
                    <div className="space-y-1">
                      {debug.actions.map((a, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs bg-white border border-gray-200 rounded px-2 py-1">
                          <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                            a.success ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-700'
                          }`}>
                            {a.success ? 'OK' : 'FAIL'}
                          </span>
                          <span className="font-medium">{a.type}</span>
                          {a.stubbed && <span className="text-gray-400">(stubbed)</span>}
                          <span className="font-mono text-gray-400 ml-auto">{(a.node || '').slice(0, 6)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={AlertTriangle}
                  title="Escalation / Handoff"
                  testId="tc-section-handoff"
                >
                  {!debug.handoff ? (
                    <span className="text-gray-400">no handoff triggered</span>
                  ) : (
                    <div className="bg-amber-50 border border-amber-200 rounded px-2 py-1 text-xs text-amber-900">
                      <div><span className="font-medium">Type:</span> {debug.handoff.type || 'live'}</div>
                      <div><span className="font-medium">Status:</span> {debug.handoff.status}</div>
                      {debug.handoff.event_id && (
                        <div className="font-mono text-[10px] mt-1">{debug.handoff.event_id}</div>
                      )}
                    </div>
                  )}
                </InspectorSection>

                <InspectorSection
                  icon={Activity}
                  title="Event Log"
                  count={(debug.event_log || []).length}
                  testId="tc-section-event-log"
                >
                  <div className="bg-gray-900 text-emerald-300 font-mono text-[10px] rounded p-2 max-h-40 overflow-y-auto">
                    {(debug.event_log || []).map((e, i) => (
                      <div key={i}>
                        <span className="text-gray-500">{(e.ts || '').slice(11, 19)}</span>{' '}
                        <span>{e.kind}</span>
                        {e.intent && <span className="text-yellow-300"> {e.intent}</span>}
                        {typeof e.score === 'number' && <span className="text-cyan-300"> ({e.score.toFixed(2)})</span>}
                        {typeof e.count === 'number' && <span className="text-cyan-300"> n={e.count}</span>}
                        {typeof e.nodes === 'number' && <span className="text-cyan-300"> nodes={e.nodes}</span>}
                      </div>
                    ))}
                  </div>
                </InspectorSection>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default TestConsoleDrawer;
