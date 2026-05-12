/**
 * Ads Overview — KPI strip + charts + per-platform breakdown + top campaigns.
 */
import React, { useEffect, useState } from 'react';
import {
  Wallet, TrendingUp, Target, Megaphone, Activity,
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, ResponsiveContainer, Tooltip as ReTooltip,
  XAxis, YAxis, CartesianGrid, PieChart, Pie, Cell, Legend,
} from 'recharts';
import { format, parseISO } from 'date-fns';
import { Link } from 'react-router-dom';
import { socialApi } from '../../services/socialApi';
import {
  PageContainer, PageHeader, KpiCard, SectionCard, PlatformBadge, StatusPill,
  LoadingKpis, LoadingGrid, formatNumber, formatCurrency,
} from '../../components/Primitives';
import { Button } from '../../../components/ui/button';
import {
  Table, TableHeader, TableHead, TableRow, TableBody, TableCell,
} from '../../../components/ui/table';

const PIE_COLORS = ['#8b5cf6', '#6366f1', '#ec4899', '#f59e0b', '#10b981', '#06b6d4'];

const AdsOverviewPage = () => {
  const [data, setData] = useState(null);

  useEffect(() => { socialApi.adsOverview().then(setData); }, []);

  if (!data) {
    return (
      <PageContainer>
        <PageHeader eyebrow="Ads" title="Paid performance" description="Loading paid acquisition overview…" />
        <LoadingKpis />
        <div className="mt-6"><LoadingGrid rows={5} /></div>
      </PageContainer>
    );
  }

  const s = data.summary;

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Ads · Overview"
        title="Paid acquisition pulse"
        description="Live, cross-network performance across Meta, Google, LinkedIn and TikTok ads."
        actions={
          <>
            <Button variant="outline" size="sm" asChild><Link to="/social-manager/ads/campaigns" data-testid="ads-go-campaigns">Campaigns</Link></Button>
            <Button size="sm" asChild className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white">
              <Link to="/social-manager/ads/leads" data-testid="ads-go-leads">View leads</Link>
            </Button>
          </>
        }
      />

      {/* KPI strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3" data-testid="ads-kpi-grid">
        <KpiCard label="Spend (30d)"     value={formatCurrency(s.spent_total.value)} icon={Wallet}     tone="violet" deltaPct={s.spent_total.change_pct} />
        <KpiCard label="Conversions"     value={formatNumber(s.conversions.value)}   icon={Target}     tone="emerald" deltaPct={s.conversions.change_pct} />
        <KpiCard label="Avg ROAS"        value={`${s.average_roas.value}x`}          icon={TrendingUp} tone="indigo" deltaPct={s.average_roas.change_pct} />
        <KpiCard label="Active campaigns" value={s.active_campaigns.value}            icon={Megaphone}  tone="amber"  deltaPct={s.active_campaigns.change_pct} />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-6">
        <SectionCard className="lg:col-span-2" title="Spend & conversions" action={<span className="text-xs text-slate-500">Last 30 days</span>}>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.spend_series} margin={{ left: 0, right: 0, top: 10 }}>
                <defs>
                  <linearGradient id="adsg" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#6366f1" stopOpacity={0.45} />
                    <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={(v) => format(parseISO(v), 'MMM d')} interval={4} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={(v) => formatNumber(v)} />
                <ReTooltip
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }}
                  formatter={(v) => [formatCurrency(v), 'Spend']}
                  labelFormatter={(v) => format(parseISO(v), 'PP')}
                />
                <Area type="monotone" dataKey="value" stroke="#6366f1" strokeWidth={2.5} fill="url(#adsg)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard title="Spend by platform">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.by_platform}
                  dataKey="spent"
                  nameKey="platform"
                  innerRadius={55}
                  outerRadius={88}
                  paddingAngle={2}
                  strokeWidth={3}
                  stroke="#ffffff"
                >
                  {data.by_platform.map((_, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                </Pie>
                <ReTooltip
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 }}
                  formatter={(v) => formatCurrency(v)}
                />
                <Legend
                  verticalAlign="bottom"
                  formatter={(v) => <span className="text-xs text-slate-600 capitalize">{v}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Performance by platform table */}
      <div className="mt-4">
        <SectionCard title="Performance by platform">
          <Table data-testid="ads-platform-perf">
            <TableHeader>
              <TableRow>
                <TableHead>Platform</TableHead>
                <TableHead className="text-right">Spend</TableHead>
                <TableHead className="text-right">Conversions</TableHead>
                <TableHead className="text-right">ROAS</TableHead>
                <TableHead className="text-right">Cost / conv</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.by_platform.map((row) => (
                <TableRow key={row.platform}>
                  <TableCell>
                    <PlatformBadge
                      platform={row.platform === 'meta' ? 'facebook' : row.platform === 'google' ? 'youtube' : row.platform}
                      label
                    />
                  </TableCell>
                  <TableCell className="text-right tabular-nums font-medium">{formatCurrency(row.spent)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatNumber(row.conv)}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    <span className={`font-semibold ${row.roas >= 2.5 ? 'text-emerald-600' : 'text-amber-600'}`}>{row.roas}x</span>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{formatCurrency(row.spent / Math.max(row.conv, 1))}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </SectionCard>
      </div>

      {/* Top campaigns */}
      <div className="mt-4">
        <SectionCard
          title="Top campaigns"
          action={<Link to="/social-manager/ads/campaigns" className="text-xs text-violet-600 hover:text-violet-700 font-medium">View all</Link>}
        >
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Campaign</TableHead>
                <TableHead>Platform</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Spent</TableHead>
                <TableHead className="text-right">CTR</TableHead>
                <TableHead className="text-right">CPC</TableHead>
                <TableHead className="text-right">ROAS</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.campaigns.map((c) => (
                <TableRow key={c.id} className="hover:bg-slate-50 cursor-pointer">
                  <TableCell className="font-medium text-slate-900">{c.name}</TableCell>
                  <TableCell>
                    <PlatformBadge platform={c.platform === 'meta' ? 'facebook' : c.platform === 'google' ? 'youtube' : c.platform} label />
                  </TableCell>
                  <TableCell><StatusPill status={c.status} /></TableCell>
                  <TableCell className="text-right tabular-nums">{formatCurrency(c.spent)}</TableCell>
                  <TableCell className="text-right tabular-nums">{c.ctr}%</TableCell>
                  <TableCell className="text-right tabular-nums">{formatCurrency(c.cpc)}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    <span className={`font-semibold ${c.roas >= 2.5 ? 'text-emerald-600' : 'text-amber-600'}`}>{c.roas}x</span>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </SectionCard>
      </div>
    </PageContainer>
  );
};

export default AdsOverviewPage;
