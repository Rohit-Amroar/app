/**
 * Social Manager — Home Dashboard
 * Hero KPI overview, publishing queue, recent engagement,
 * connections health and top performing content.
 */
import React, { useEffect, useState } from 'react';
import {
  CalendarClock, Inbox, Megaphone, Sparkles, ShieldAlert,
  TrendingUp, Users, Wallet, ArrowRight, Activity, Clock,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  AreaChart, Area, ResponsiveContainer, Tooltip as ReTooltip, XAxis, YAxis,
  BarChart, Bar, CartesianGrid,
} from 'recharts';
import { format, formatDistanceToNow, parseISO } from 'date-fns';
import { socialApi } from '../services/socialApi';
import {
  PageContainer, PageHeader, KpiCard, SectionCard, PlatformBadge,
  PlatformBadgeStack, StatusPill, LoadingKpis, LoadingGrid, formatNumber, formatCurrency,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Avatar, AvatarFallback, AvatarImage } from '../../components/ui/avatar';

const SENTIMENT_TONE = {
  positive: 'bg-emerald-100 text-emerald-700',
  negative: 'bg-rose-100 text-rose-700',
  neutral:  'bg-slate-100 text-slate-600',
};

const HomePage = () => {
  const [data, setData] = useState(null);
  const [engSeries, setEngSeries] = useState([]);
  const [paid, setPaid] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      socialApi.home(),
      socialApi.analyticsOrganic(),
      socialApi.analyticsPaid(),
    ])
      .then(([h, o, p]) => {
        setData(h);
        setEngSeries(o.engagements_series || []);
        setPaid(p);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <PageContainer>
        <PageHeader eyebrow="Home" title="Good to see you back" description="Loading your latest social pulse…" />
        <LoadingKpis />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-6">
          <LoadingGrid rows={4} />
          <LoadingGrid rows={4} />
          <LoadingGrid rows={4} />
        </div>
      </PageContainer>
    );
  }

  const k = data.kpis;

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Home Dashboard"
        title="Your social command centre"
        description="A unified view of organic publishing, paid campaigns, and audience engagement across every connected platform."
        actions={
          <>
            <Button variant="outline" size="sm" asChild data-testid="home-cta-calendar">
              <Link to="/social-manager/calendar"><CalendarClock className="w-4 h-4 mr-1.5" /> Calendar</Link>
            </Button>
            <Button size="sm" className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white" asChild data-testid="home-cta-compose">
              <Link to="/social-manager/studio"><Sparkles className="w-4 h-4 mr-1.5" /> New post</Link>
            </Button>
          </>
        }
      />

      {/* KPI strip */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="home-kpi-grid">
        <KpiCard label="Scheduled today"   value={k.scheduled_today}   icon={CalendarClock} tone="indigo" deltaPct={6.2}  testId="kpi-scheduled-today" />
        <KpiCard label="Pending approvals" value={k.pending_approvals} icon={ShieldAlert}   tone="amber"  deltaPct={-3.1} testId="kpi-pending-approvals" />
        <KpiCard label="New comments"      value={k.new_comments}      icon={Inbox}         tone="violet" deltaPct={12.7} testId="kpi-new-comments" />
        <KpiCard label="Active campaigns"  value={k.active_campaigns}  icon={Megaphone}     tone="emerald" deltaPct={0}   testId="kpi-active-campaigns" />
        <KpiCard label="Spend today"       value={formatCurrency(k.spend_today)} icon={Wallet} tone="rose"   deltaPct={8.4} testId="kpi-spend-today" />
        <KpiCard label="Leads this month"  value={k.leads_this_month}  icon={Users}         tone="blue"   deltaPct={22.4} testId="kpi-leads-month" />
        <KpiCard label="Engagement rate"   value={`${k.engagement_rate}%`} icon={TrendingUp} tone="emerald" deltaPct={0.6} testId="kpi-engagement-rate" />
        <KpiCard label="Sync issues"       value={k.sync_issues}       icon={Activity}      tone="rose"   sub="connections" testId="kpi-sync-issues" />
      </div>

      {/* Main grid: chart + queue */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-6">
        {/* Engagement trend - spans 2 */}
        <SectionCard
          className="lg:col-span-2"
          title="Engagement trend"
          action={
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <span className="w-2 h-2 rounded-full bg-violet-500" /> Last 30 days
            </div>
          }
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={engSeries} margin={{ left: 0, right: 0, top: 6, bottom: 0 }}>
                <defs>
                  <linearGradient id="g1" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#8b5cf6" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={(v) => formatNumber(v)} />
                <ReTooltip
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }}
                  labelFormatter={(v) => format(parseISO(v), 'PP')}
                  formatter={(v) => [formatNumber(v), 'Engagements']}
                />
                <Area type="monotone" dataKey="value" stroke="#8b5cf6" strokeWidth={2.5} fill="url(#g1)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        {/* Publishing queue */}
        <SectionCard
          title="Publishing queue"
          action={
            <Link to="/social-manager/calendar" className="text-xs text-violet-600 hover:text-violet-700 font-medium inline-flex items-center gap-0.5">
              View calendar <ArrowRight className="w-3 h-3" />
            </Link>
          }
        >
          {data.publishing_queue.length === 0 ? (
            <div className="text-sm text-slate-500 text-center py-8" data-testid="home-queue-empty">
              Nothing scheduled today. Start composing.
            </div>
          ) : (
            <div className="space-y-3" data-testid="home-publishing-queue">
              {data.publishing_queue.map((p) => (
                <div key={p.id} className="flex items-start gap-3 group p-2 -mx-2 rounded-lg hover:bg-slate-50 transition cursor-pointer">
                  <div className="w-10 h-10 rounded-lg bg-slate-100 overflow-hidden shrink-0 ring-1 ring-slate-200">
                    {p.media?.[0]?.url && <img src={p.media[0].url} alt="" className="w-full h-full object-cover" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-slate-900 truncate">{p.title}</p>
                    <div className="flex items-center gap-2 mt-1">
                      <PlatformBadgeStack platforms={p.platforms} />
                      <span className="text-[11px] text-slate-500 inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {format(parseISO(p.scheduled_at), 'p')}
                      </span>
                    </div>
                  </div>
                  <StatusPill status={p.status} />
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>

      {/* Second row: Connections health + Recent engagement + Best campaign */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-4">
        <SectionCard
          title="Connections health"
          action={<Link to="/social-manager/connections" className="text-xs text-violet-600 hover:text-violet-700 font-medium">Manage</Link>}
        >
          <div className="space-y-2.5" data-testid="home-connections-health">
            {data.connections_health.map((c) => (
              <div key={c.id} className="flex items-center gap-3 p-2 rounded-lg hover:bg-slate-50 transition">
                <PlatformBadge platform={
                  c.provider === 'meta' ? 'facebook' :
                  c.provider === 'google' ? 'youtube' :
                  c.provider
                } size="md" />
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-slate-900 truncate">{c.account_name}</div>
                  <div className="text-[11px] text-slate-500">
                    Last sync {formatDistanceToNow(parseISO(c.last_sync_at), { addSuffix: true })}
                  </div>
                </div>
                <StatusPill status={c.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title="Recent engagement"
          action={<Link to="/social-manager/inbox" className="text-xs text-violet-600 hover:text-violet-700 font-medium">Open inbox</Link>}
        >
          <div className="space-y-3" data-testid="home-recent-engagement">
            {data.recent_engagement.map((c) => (
              <div key={c.id} className="flex items-start gap-2.5">
                <Avatar className="w-8 h-8 shrink-0">
                  <AvatarImage src={c.avatar_url} />
                  <AvatarFallback>{c.author[0]}</AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs font-semibold text-slate-900">{c.author}</span>
                    <PlatformBadge platform={c.platform} />
                    <span className={`text-[10px] px-1.5 py-0.5 rounded-md ${SENTIMENT_TONE[c.sentiment]}`}>{c.sentiment}</span>
                  </div>
                  <p className="text-xs text-slate-600 mt-0.5 line-clamp-2">{c.body}</p>
                  <span className="text-[10px] text-slate-400">{formatDistanceToNow(parseISO(c.received_at), { addSuffix: true })}</span>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title="Paid performance"
          action={<Link to="/social-manager/ads" className="text-xs text-violet-600 hover:text-violet-700 font-medium">View ads</Link>}
        >
          {paid && (
            <>
              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="rounded-xl bg-gradient-to-br from-violet-50 to-indigo-50 p-3 ring-1 ring-violet-100">
                  <div className="text-[10px] uppercase tracking-wider text-violet-700 font-semibold">Spend (30d)</div>
                  <div className="text-lg font-bold text-slate-900 mt-1">{formatCurrency(paid.summary.spent_total.value)}</div>
                </div>
                <div className="rounded-xl bg-gradient-to-br from-emerald-50 to-teal-50 p-3 ring-1 ring-emerald-100">
                  <div className="text-[10px] uppercase tracking-wider text-emerald-700 font-semibold">Conversions</div>
                  <div className="text-lg font-bold text-slate-900 mt-1">{formatNumber(paid.summary.conversions.value)}</div>
                </div>
              </div>
              <div className="h-24 -mx-1">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={paid.spend_series}>
                    <Bar dataKey="value" fill="#8b5cf6" radius={[3, 3, 0, 0]} />
                    <ReTooltip
                      cursor={{ fill: '#f1f5f9' }}
                      contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 11 }}
                      formatter={(v) => [formatCurrency(v), 'Spend']}
                      labelFormatter={(v) => format(parseISO(v), 'PP')}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              {paid.summary && (
                <div className="mt-3 text-xs text-slate-500 flex items-center justify-between">
                  <span>Average ROAS</span>
                  <span className="font-semibold text-slate-900">{paid.summary.average_roas.value}x</span>
                </div>
              )}
            </>
          )}
        </SectionCard>
      </div>

      {/* Top content */}
      <div className="mt-4">
        <SectionCard
          title="Top performing content"
          action={<Link to="/social-manager/analytics/content" className="text-xs text-violet-600 hover:text-violet-700 font-medium">Full report</Link>}
        >
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3" data-testid="home-top-content">
            {data.top_content.map((p) => (
              <div key={p.id} className="group cursor-pointer">
                <div className="aspect-video rounded-xl bg-slate-100 overflow-hidden ring-1 ring-slate-200">
                  {p.media?.[0]?.url && (
                    <img src={p.media[0].url} alt="" className="w-full h-full object-cover group-hover:scale-105 transition" />
                  )}
                </div>
                <div className="mt-2">
                  <div className="flex items-center gap-1.5 mb-1">
                    <PlatformBadgeStack platforms={p.platforms} />
                  </div>
                  <p className="text-xs font-semibold text-slate-900 line-clamp-2">{p.title}</p>
                  <div className="flex items-center gap-3 mt-1.5 text-[11px] text-slate-500">
                    <span>{formatNumber(p.metrics.impressions)} imp</span>
                    <span className="font-semibold text-violet-600">{formatNumber(p.metrics.engagements)} eng</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

export default HomePage;
