import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { chatbotService } from '../services/chatbotService';
import {
  ArrowLeft, TrendingUp, MessageSquare, Users, ThumbsUp, AlertCircle, Search,
  Activity, CheckCircle, XCircle, Briefcase, Inbox, RefreshCw,
} from 'lucide-react';
import { toast } from 'react-hot-toast';

const StatCard = ({ icon: Icon, label, value, color, testId }) => (
  <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4" data-testid={testId}>
    <div className="flex items-center gap-3">
      <div className={`p-3 rounded-lg ${color}`}>
        <Icon className="h-6 w-6" />
      </div>
      <div>
        <div className="text-sm text-gray-600">{label}</div>
        <div className="text-2xl font-bold text-gray-900">{value}</div>
      </div>
    </div>
  </div>
);

const AnalyticsDashboard = () => {
  const { botId } = useParams();
  const navigate = useNavigate();
  const [bot, setBot] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [summary, setSummary] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [period, setPeriod] = useState(7);

  useEffect(() => {
    loadData();
  }, [botId, period]);

  const loadData = async () => {
    try {
      setLoading(true);
      const [botData, metricsData, convsData, summaryData] = await Promise.all([
        chatbotService.getBot(botId),
        chatbotService.getBotMetrics(botId, period),
        chatbotService.listBotConversations(botId, 20),
        chatbotService.getAnalyticsSummary(botId).catch(() => null),
      ]);
      setBot(botData);
      setMetrics(metricsData);
      setConversations(convsData);
      setSummary(summaryData);
    } catch (error) {
      console.error('Error loading data:', error);
      toast.error('Failed to load analytics');
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    try {
      const results = await chatbotService.searchConversations(searchQuery, botId);
      setConversations(results);
    } catch (error) {
      toast.error('Search failed');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading analytics...</p>
        </div>
      </div>
    );
  }

  const successRate = summary?.actions?.success_rate;
  const resolutionRate = summary?.handoffs?.resolution_rate;

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/setup/chatbot-manager')}
              className="text-gray-600 hover:text-gray-900"
            >
              <ArrowLeft className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-xl font-semibold text-gray-900" data-testid="analytics-title">
                Analytics — {bot?.name}
              </h1>
              <p className="text-sm text-gray-600">{period}-day performance metrics</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={loadData}
              className="flex items-center gap-1 px-3 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 text-sm"
              data-testid="analytics-refresh"
            >
              <RefreshCw className="h-4 w-4" /> Refresh
            </button>
            <select
              value={period}
              onChange={(e) => setPeriod(parseInt(e.target.value, 10))}
              className="px-3 py-2 border border-gray-300 rounded-lg"
              data-testid="analytics-period-select"
            >
              <option value="1">Last 24 hours</option>
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option value="90">Last 90 days</option>
            </select>
          </div>
        </div>
      </div>

      <div className="p-6 space-y-6">
        {/* Top stat cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={MessageSquare} label="Conversations"
            value={summary?.conversations?.total ?? metrics?.total_conversations ?? 0}
            color="bg-blue-100 text-blue-600"
            testId="card-conversations"
          />
          <StatCard
            icon={TrendingUp} label="Resolved %"
            value={`${(metrics?.resolved_percentage ?? 0).toFixed(1)}%`}
            color="bg-green-100 text-green-600"
            testId="card-resolved"
          />
          <StatCard
            icon={Users} label="Handoff Rate"
            value={`${(metrics?.handoff_percentage ?? 0).toFixed(1)}%`}
            color="bg-orange-100 text-orange-600"
            testId="card-handoff-rate"
          />
          <StatCard
            icon={ThumbsUp} label="Avg CSAT"
            value={metrics?.avg_csat?.toFixed?.(1) ?? 'N/A'}
            color="bg-purple-100 text-purple-600"
            testId="card-csat"
          />
        </div>

        {/* Phase 5 — Skills/Actions/Handoff/CRM rollup */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={CheckCircle} label="Action Success"
            value={summary?.actions?.total_success ?? 0}
            color="bg-emerald-100 text-emerald-600"
            testId="card-action-success"
          />
          <StatCard
            icon={XCircle} label="Action Failures"
            value={summary?.actions?.total_failure ?? 0}
            color="bg-red-100 text-red-600"
            testId="card-action-failure"
          />
          <StatCard
            icon={Briefcase} label="Leads Created"
            value={summary?.crm?.leads_created ?? 0}
            color="bg-indigo-100 text-indigo-600"
            testId="card-leads"
          />
          <StatCard
            icon={Inbox} label="Tickets Created"
            value={summary?.crm?.tickets_created ?? 0}
            color="bg-amber-100 text-amber-600"
            testId="card-tickets"
          />
        </div>

        {/* Rates */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6" data-testid="panel-action-rate">
            <h3 className="text-sm text-gray-600 mb-1">Action Success Rate</h3>
            <div className="text-3xl font-bold text-emerald-600">
              {successRate == null ? '—' : `${(successRate * 100).toFixed(1)}%`}
            </div>
            <p className="text-xs text-gray-500 mt-2">
              Across {(summary?.actions?.total_success ?? 0) + (summary?.actions?.total_failure ?? 0)} executions
            </p>
          </div>
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6" data-testid="panel-handoff-rate">
            <h3 className="text-sm text-gray-600 mb-1">Handoff Resolution Rate</h3>
            <div className="text-3xl font-bold text-indigo-600">
              {resolutionRate == null ? '—' : `${(resolutionRate * 100).toFixed(1)}%`}
            </div>
            <p className="text-xs text-gray-500 mt-2">
              {summary?.handoffs?.resolved ?? 0} resolved · {summary?.handoffs?.total ?? 0} total
            </p>
          </div>
        </div>

        {/* Top intents */}
        {summary?.intents?.top?.length > 0 && (
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6" data-testid="panel-top-intents">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Top Intents</h3>
            <div className="space-y-3">
              {summary.intents.top.map((intent, idx) => {
                const max = summary.intents.top[0]?.count || 1;
                return (
                  <div key={idx} className="flex items-center justify-between">
                    <span className="text-sm text-gray-700">{intent.intent}</span>
                    <div className="flex items-center gap-3">
                      <div className="w-40 bg-gray-200 rounded-full h-2">
                        <div className="bg-indigo-600 h-2 rounded-full" style={{ width: `${(intent.count / max) * 100}%` }} />
                      </div>
                      <span className="text-sm font-medium text-gray-900 w-12 text-right">{intent.count}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Top fallback topics */}
        {summary?.fallback_topics?.top?.length > 0 && (
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6" data-testid="panel-fallbacks">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Top Unanswered / Low-Confidence Topics</h3>
            <div className="space-y-2">
              {summary.fallback_topics.top.map((t, idx) => (
                <div key={idx} className="flex items-center justify-between bg-amber-50 border border-amber-100 rounded px-3 py-2">
                  <span className="text-sm text-amber-900">{t.topic}</span>
                  <span className="text-xs font-medium text-amber-800">{t.count}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Per-action breakdown */}
        {summary?.actions?.by_action?.length > 0 && (
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6" data-testid="panel-by-action">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Per-Action Performance</h3>
            <div className="space-y-2">
              {summary.actions.by_action.map((a) => (
                <div key={a.action_id} className="flex items-center justify-between bg-gray-50 rounded px-3 py-2">
                  <span className="text-sm font-mono text-gray-700">{a.action_id?.slice(0, 12)}…</span>
                  <div className="flex items-center gap-3 text-xs">
                    <span className="text-emerald-700 font-medium">OK {a.success}</span>
                    <span className="text-red-700 font-medium">FAIL {a.failure}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Conversation search */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Conversation Search</h3>
          <div className="flex gap-2 mb-4">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Search conversations..."
              data-testid="conv-search-input"
              className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
            />
            <button
              onClick={handleSearch}
              className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
              data-testid="conv-search-btn"
            >
              <Search className="h-5 w-5" />
            </button>
          </div>

          {conversations.length > 0 ? (
            <div className="space-y-3">
              {conversations.map((conv) => (
                <div key={conv.id} className="border border-gray-200 rounded-lg p-4 hover:bg-gray-50">
                  <div className="flex items-start justify-between mb-2">
                    <div className="flex-1">
                      <div className="text-sm font-medium text-gray-900">
                        {conv.user_identifier || 'Anonymous'}
                      </div>
                      <div className="text-xs text-gray-500">
                        {conv.started_at && new Date(conv.started_at).toLocaleString()}
                      </div>
                    </div>
                    <span className={`text-xs px-2 py-1 rounded ${
                      conv.status === 'resolved' ? 'bg-green-100 text-green-800' :
                      conv.status === 'escalated' ? 'bg-orange-100 text-orange-800' :
                      'bg-blue-100 text-blue-800'
                    }`}>
                      {conv.status}
                    </span>
                  </div>
                  <div className="text-sm text-gray-600">
                    {conv.messages?.length || 0} messages
                    {conv.intent_detected && (
                      <span className="ml-2 text-indigo-600">• {conv.intent_detected}</span>
                    )}
                    {conv.csat_score && (
                      <span className="ml-2 text-green-600">• CSAT: {conv.csat_score}/5</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              <AlertCircle className="h-12 w-12 mx-auto mb-2 text-gray-300" />
              <p>No conversations found</p>
            </div>
          )}
        </div>

        {metrics?.failed_queries > 0 && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-4">
            <div className="flex items-center gap-2">
              <Activity className="h-5 w-5 text-red-600" />
              <span className="font-medium text-red-900">
                {metrics.failed_queries} low-confidence queries detected
              </span>
            </div>
            <p className="text-sm text-red-700 mt-1">
              Consider adding more knowledge sources or training data
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default AnalyticsDashboard;
