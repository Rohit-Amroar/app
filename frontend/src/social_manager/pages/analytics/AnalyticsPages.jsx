/**
 * Analytics sub-pages — bundled exports.
 * Paid, Platform comparison, Content performance, Engagement,
 * Sentiment, Attribution.
 */
import React, { useEffect, useState } from 'react';
import {
  Wallet, Target, TrendingUp, Megaphone, Smile, Frown, Meh, UserPlus,
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, ResponsiveContainer, Tooltip as ReTooltip,
  XAxis, YAxis, CartesianGrid, PieChart, Pie, Cell, Legend, LineChart, Line,
} from 'recharts';
import { format, parseISO } from 'date-fns';
import { socialApi } from '../../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, KpiCard, PlatformBadge,
  PlatformBadgeStack, LoadingKpis, LoadingGrid, formatNumber, formatCurrency,
} from '../../components/Primitives';
import {
  Table, TableHeader, TableHead, TableRow, TableBody, TableCell,
} from '../../../components/ui/table';

const COLORS = ['#8b5cf6', '#6366f1', '#ec4899', '#f59e0b', '#10b981', '#06b6d4'];

/* --------------------------- PAID OVERVIEW --------------------------- */
export const PaidOverviewPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsPaid().then(setData); }, []);
  if (!data) return <PageContainer><PageHeader eyebrow="Analytics" title="Paid overview" /><LoadingKpis /></PageContainer>;
  const s = data.summary;

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader eyebrow="Analytics · Paid" title="Paid performance overview" description="Spend, ROAS and conversions across all paid networks." />
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Spend (30d)"     value={formatCurrency(s.spent_total.value)} icon={Wallet}     tone="violet"  deltaPct={s.spent_total.change_pct} />
        <KpiCard label="Conversions"     value={formatNumber(s.conversions.value)}   icon={Target}     tone="emerald" deltaPct={s.conversions.change_pct} />
        <KpiCard label="Avg ROAS"        value={`${s.average_roas.value}x`}          icon={TrendingUp} tone="indigo"  deltaPct={s.average_roas.change_pct} />
        <KpiCard label="Active campaigns" value={s.active_campaigns.value}            icon={Megaphone}  tone="amber" />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-6">
        <SectionCard title="Spend trend">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.spend_series}>
                <defs>
                  <linearGradient id="paid_g" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#8b5cf6" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={formatNumber} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} formatter={(v) => [formatCurrency(v), 'Spend']} labelFormatter={(v) => format(parseISO(v), 'PP')} />
                <Area type="monotone" dataKey="value" stroke="#8b5cf6" strokeWidth={2.5} fill="url(#paid_g)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
        <SectionCard title="Conversions trend">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.conv_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} labelFormatter={(v) => format(parseISO(v), 'PP')} />
                <Bar dataKey="value" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

/* --------------------------- PLATFORM COMPARISON --------------------------- */
export const PlatformComparisonPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsPlatforms().then(setData); }, []);
  if (!data) return <PageContainer><PageHeader eyebrow="Analytics" title="Platform comparison" /><LoadingGrid rows={5} /></PageContainer>;
  return (
    <PageContainer>
      <PageHeader eyebrow="Analytics · Platforms" title="Cross-platform comparison" description="Side-by-side performance benchmarks across every connected network." />
      <SectionCard>
        <div className="h-72 mb-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.rows}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="platform" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
              <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="engagement_rate" fill="#8b5cf6" radius={[4, 4, 0, 0]} name="Eng rate %" />
              <Bar dataKey="ctr" fill="#06b6d4" radius={[4, 4, 0, 0]} name="CTR %" />
              <Bar dataKey="conv_rate" fill="#10b981" radius={[4, 4, 0, 0]} name="Conv rate %" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <Table data-testid="platforms-table">
          <TableHeader>
            <TableRow>
              <TableHead>Platform</TableHead>
              <TableHead className="text-right">Followers</TableHead>
              <TableHead className="text-right">Engagement rate</TableHead>
              <TableHead className="text-right">CTR</TableHead>
              <TableHead className="text-right">Conv rate</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.rows.map((r) => (
              <TableRow key={r.platform}>
                <TableCell><PlatformBadge platform={r.platform} label /></TableCell>
                <TableCell className="text-right tabular-nums">{formatNumber(r.followers)}</TableCell>
                <TableCell className="text-right tabular-nums">{r.engagement_rate}%</TableCell>
                <TableCell className="text-right tabular-nums">{r.ctr}%</TableCell>
                <TableCell className="text-right tabular-nums font-semibold text-emerald-600">{r.conv_rate}%</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- CONTENT PERFORMANCE --------------------------- */
export const ContentPerformancePage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.analyticsContent().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader eyebrow="Analytics · Content" title="Content performance" description="Your top 20 organic posts ranked by engagement." />
      <SectionCard>
        <Table data-testid="content-perf-table">
          <TableHeader>
            <TableRow>
              <TableHead className="w-12">#</TableHead>
              <TableHead>Post</TableHead>
              <TableHead>Platforms</TableHead>
              <TableHead className="text-right">Impressions</TableHead>
              <TableHead className="text-right">Engagements</TableHead>
              <TableHead className="text-right">Clicks</TableHead>
              <TableHead className="text-right">Comments</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((p, i) => (
              <TableRow key={p.id} className="hover:bg-slate-50">
                <TableCell className="text-xs font-bold text-violet-600">#{i + 1}</TableCell>
                <TableCell>
                  <div className="flex items-center gap-2">
                    <div className="w-10 h-10 rounded-lg bg-slate-100 overflow-hidden shrink-0">
                      {p.media?.[0]?.url && <img src={p.media[0].url} alt="" className="w-full h-full object-cover" />}
                    </div>
                    <span className="text-sm font-medium text-slate-900 line-clamp-1">{p.title}</span>
                  </div>
                </TableCell>
                <TableCell><PlatformBadgeStack platforms={p.platforms} /></TableCell>
                <TableCell className="text-right tabular-nums">{formatNumber(p.metrics.impressions)}</TableCell>
                <TableCell className="text-right tabular-nums font-semibold text-violet-600">{formatNumber(p.metrics.engagements)}</TableCell>
                <TableCell className="text-right tabular-nums">{formatNumber(p.metrics.clicks)}</TableCell>
                <TableCell className="text-right tabular-nums">{formatNumber(p.metrics.comments)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- ENGAGEMENT --------------------------- */
export const EngagementPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsEngagement().then(setData); }, []);
  if (!data) return <PageContainer><PageHeader eyebrow="Analytics" title="Engagement" /><LoadingGrid rows={4} /></PageContainer>;
  return (
    <PageContainer>
      <PageHeader eyebrow="Analytics · Engagement" title="Engagement breakdown" description="What kind of interactions are driving your reach." />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <SectionCard className="lg:col-span-2" title="Engagement trend">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={formatNumber} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} labelFormatter={(v) => format(parseISO(v), 'PP')} />
                <Line type="monotone" dataKey="value" stroke="#8b5cf6" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
        <SectionCard title="By type">
          <div className="space-y-3">
            {data.by_type.map((t, i) => (
              <div key={t.type}>
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="capitalize text-slate-700 font-medium">{t.type.replace('_', ' ')}</span>
                  <span className="tabular-nums text-slate-500">{formatNumber(t.value)}</span>
                </div>
                <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${Math.min((t.value / 150_000) * 100, 100)}%`, backgroundColor: COLORS[i % COLORS.length] }} />
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

/* --------------------------- SENTIMENT --------------------------- */
export const SentimentPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsSentiment().then(setData); }, []);
  if (!data) return <PageContainer><PageHeader eyebrow="Analytics" title="Sentiment" /><LoadingGrid rows={4} /></PageContainer>;
  const total = data.positive + data.neutral + data.negative;
  const pieData = [
    { name: 'Positive', value: data.positive, color: '#10b981' },
    { name: 'Neutral',  value: data.neutral,  color: '#94a3b8' },
    { name: 'Negative', value: data.negative, color: '#f43f5e' },
  ];
  return (
    <PageContainer>
      <PageHeader eyebrow="Analytics · Sentiment" title="Audience sentiment" description="How your audience is feeling — across every conversation, comment and mention." />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <SectionCard title="Distribution" className="lg:col-span-1">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" innerRadius={50} outerRadius={80} paddingAngle={3} strokeWidth={3} stroke="#fff">
                  {pieData.map((d) => <Cell key={d.name} fill={d.color} />)}
                </Pie>
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center mt-3">
            <div className="bg-emerald-50 rounded-lg p-2"><Smile className="w-4 h-4 mx-auto text-emerald-600" /><div className="text-base font-bold text-slate-900 mt-1">{Math.round(data.positive/total*100)}%</div><div className="text-[10px] text-slate-500">Positive</div></div>
            <div className="bg-slate-50 rounded-lg p-2"><Meh className="w-4 h-4 mx-auto text-slate-600" /><div className="text-base font-bold text-slate-900 mt-1">{Math.round(data.neutral/total*100)}%</div><div className="text-[10px] text-slate-500">Neutral</div></div>
            <div className="bg-rose-50 rounded-lg p-2"><Frown className="w-4 h-4 mx-auto text-rose-600" /><div className="text-base font-bold text-slate-900 mt-1">{Math.round(data.negative/total*100)}%</div><div className="text-[10px] text-slate-500">Negative</div></div>
          </div>
        </SectionCard>
        <SectionCard className="lg:col-span-2" title="14-day sentiment trend">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.series}>
                <defs>
                  <linearGradient id="sent_g" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#10b981" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#10b981" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={2} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} />
                <Area type="monotone" dataKey="value" stroke="#10b981" strokeWidth={2.5} fill="url(#sent_g)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

/* --------------------------- ATTRIBUTION --------------------------- */
export const AttributionPage = () => {
  const [data, setData] = useState(null);
  useEffect(() => { socialApi.analyticsAttribution().then(setData); }, []);
  if (!data) return <PageContainer><PageHeader eyebrow="Analytics" title="Attribution" /><LoadingGrid rows={4} /></PageContainer>;
  return (
    <PageContainer>
      <PageHeader eyebrow="Analytics · Attribution" title="Lead attribution" description="Where your social leads are actually coming from — organic vs paid, by channel." />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SectionCard title="Leads by channel">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_channel} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" horizontal={false} />
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="channel" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} width={70} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} />
                <Bar dataKey="leads" fill="#8b5cf6" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
        <SectionCard title="Lead trend (30d)">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.trend}>
                <defs>
                  <linearGradient id="attr_g" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#6366f1" stopOpacity={0.4} />
                    <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <ReTooltip contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }} labelFormatter={(v) => format(parseISO(v), 'PP')} />
                <Area type="monotone" dataKey="value" stroke="#6366f1" strokeWidth={2.5} fill="url(#attr_g)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </PageContainer>
  );
};
