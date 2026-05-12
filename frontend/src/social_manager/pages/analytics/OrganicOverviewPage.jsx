/**
 * Analytics — Organic Overview.
 * Combines summary KPIs, area chart series, per-platform breakdown,
 * and top performing posts.
 */
import React, { useEffect, useState } from 'react';
import {
  Users, Activity, Eye, TrendingUp,
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, ResponsiveContainer, Tooltip as ReTooltip,
  XAxis, YAxis, CartesianGrid, RadarChart, PolarGrid, PolarAngleAxis,
  PolarRadiusAxis, Radar,
} from 'recharts';
import { format, parseISO } from 'date-fns';
import { socialApi } from '../../services/socialApi';
import {
  PageContainer, PageHeader, KpiCard, SectionCard, PlatformBadge,
  PlatformBadgeStack, LoadingKpis, formatNumber,
} from '../../components/Primitives';

const OrganicOverviewPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsOrganic().then(setData); }, []);

  if (!data) {
    return (
      <PageContainer>
        <PageHeader eyebrow="Analytics" title="Organic overview" description="Loading…" />
        <LoadingKpis />
      </PageContainer>
    );
  }

  const s = data.summary;

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Analytics · Organic"
        title="Organic performance"
        description="Audience growth, engagement and reach across every connected platform."
      />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3" data-testid="organic-kpi-grid">
        <KpiCard label="Total followers"  value={formatNumber(s.followers_total.value)} icon={Users}    tone="violet" deltaPct={s.followers_total.change_pct} />
        <KpiCard label="Engagements"      value={formatNumber(s.engagements.value)}     icon={Activity} tone="emerald" deltaPct={s.engagements.change_pct} />
        <KpiCard label="Impressions"      value={formatNumber(s.impressions.value)}     icon={Eye}      tone="indigo" deltaPct={s.impressions.change_pct} />
        <KpiCard label="Engagement rate"  value={`${s.engagement_rate.value}%`}         icon={TrendingUp} tone="amber" deltaPct={s.engagement_rate.change_pct} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-6">
        <SectionCard className="lg:col-span-2" title="Engagement & impressions" action={<span className="text-xs text-slate-500">Last 30 days</span>}>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.engagements_series.map((d, i) => ({
                date: d.date,
                engagements: d.value,
                impressions: data.impressions_series[i]?.value || 0,
              }))} margin={{ left: 0, right: 0, top: 10 }}>
                <defs>
                  <linearGradient id="g_eng" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#8b5cf6" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="g_imp" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#06b6d4" stopOpacity={0.3} />
                    <stop offset="100%" stopColor="#06b6d4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={formatNumber} />
                <ReTooltip
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }}
                  formatter={(v, n) => [formatNumber(v), n]}
                  labelFormatter={(v) => format(parseISO(v), 'PP')}
                />
                <Area type="monotone" dataKey="impressions" stroke="#06b6d4" strokeWidth={2} fill="url(#g_imp)" />
                <Area type="monotone" dataKey="engagements" stroke="#8b5cf6" strokeWidth={2.5} fill="url(#g_eng)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard title="Platform balance">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={data.by_platform.map((p) => ({ ...p, label: p.platform }))}>
                <PolarGrid stroke="#e2e8f0" />
                <PolarAngleAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 11 }} />
                <PolarRadiusAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Radar dataKey="engagement_rate" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.4} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-4">
        <SectionCard title="By platform">
          <div className="space-y-3">
            {data.by_platform.map((p) => (
              <div key={p.platform} className="flex items-center gap-3">
                <PlatformBadge platform={p.platform} size="md" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-900 capitalize">{p.platform}</span>
                    <span className="text-slate-500">{formatNumber(p.followers)} followers</span>
                  </div>
                  <div className="h-1.5 mt-1.5 bg-slate-100 rounded-full overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-violet-500 to-fuchsia-500" style={{ width: `${Math.min(p.engagement_rate * 12, 100)}%` }} />
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1">
                    {formatNumber(p.engagements)} engagements · {p.engagement_rate}% rate
                  </div>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Top posts">
          <div className="space-y-3" data-testid="organic-top-posts">
            {data.top_posts.map((p) => (
              <div key={p.id} className="flex items-start gap-3 p-2 -mx-2 rounded-lg hover:bg-slate-50 transition">
                <div className="w-12 h-12 rounded-lg bg-slate-100 overflow-hidden shrink-0">
                  {p.media?.[0]?.url && <img src={p.media[0].url} alt="" className="w-full h-full object-cover" />}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold text-slate-900 line-clamp-1">{p.title}</p>
                  <div className="flex items-center gap-2 mt-1">
                    <PlatformBadgeStack platforms={p.platforms} />
                    <span className="text-[10px] text-slate-500">{formatNumber(p.metrics.impressions)} imp</span>
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-xs font-bold text-violet-600 tabular-nums">{formatNumber(p.metrics.engagements)}</div>
                  <div className="text-[10px] text-slate-500">engagements</div>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

export default OrganicOverviewPage;
