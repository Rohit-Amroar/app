/**
 * Campaigns — list, status filters, KPI strip, and per-campaign metrics.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { Plus, Target, Wallet, TrendingUp, MousePointerClick } from 'lucide-react';
import { format, parseISO } from 'date-fns';
import { socialApi } from '../../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, KpiCard, PlatformBadge, StatusPill,
  LoadingGrid, formatNumber, formatCurrency,
} from '../../components/Primitives';
import { Button } from '../../../components/ui/button';
import {
  Select, SelectTrigger, SelectValue, SelectContent, SelectItem,
} from '../../../components/ui/select';
import { Table, TableHeader, TableHead, TableRow, TableBody, TableCell } from '../../../components/ui/table';

const CampaignsPage = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState('all');

  useEffect(() => { socialApi.campaigns().then((r) => setItems(r.items || [])).finally(() => setLoading(false)); }, []);

  const filtered = useMemo(() => items.filter((c) => status === 'all' || c.status === status), [items, status]);

  const totals = useMemo(() => {
    const spent = filtered.reduce((a, c) => a + c.spent, 0);
    const conv = filtered.reduce((a, c) => a + c.conversions, 0);
    const clicks = filtered.reduce((a, c) => a + c.clicks, 0);
    return { spent, conv, clicks, avgRoas: filtered.length ? +(filtered.reduce((a, c) => a + c.roas, 0) / filtered.length).toFixed(2) : 0 };
  }, [filtered]);

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Ads · Campaigns"
        title="All campaigns"
        description="Manage budgets, status and performance across every connected ad network."
        actions={
          <Button size="sm" className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white">
            <Plus className="w-4 h-4 mr-1.5" /> New campaign
          </Button>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Total spent"  value={formatCurrency(totals.spent)} icon={Wallet}     tone="violet" deltaPct={4.2} />
        <KpiCard label="Conversions"  value={formatNumber(totals.conv)}    icon={Target}     tone="emerald" deltaPct={11.4} />
        <KpiCard label="Clicks"       value={formatNumber(totals.clicks)}  icon={MousePointerClick} tone="indigo" deltaPct={6.8} />
        <KpiCard label="Avg ROAS"     value={`${totals.avgRoas}x`}         icon={TrendingUp} tone="amber"  deltaPct={1.2} />
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 p-3 mt-5 flex flex-wrap items-center gap-2">
        <Select value={status} onValueChange={setStatus}>
          <SelectTrigger className="h-9 w-44 text-xs" data-testid="campaigns-status-filter"><SelectValue placeholder="Status" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            <SelectItem value="active">Active</SelectItem>
            <SelectItem value="paused">Paused</SelectItem>
            <SelectItem value="draft">Draft</SelectItem>
            <SelectItem value="completed">Completed</SelectItem>
          </SelectContent>
        </Select>
        <span className="text-xs text-slate-500 ml-auto">Showing <strong>{filtered.length}</strong> of {items.length}</span>
      </div>

      <SectionCard className="mt-4">
        {loading ? <LoadingGrid rows={6} /> : (
          <Table data-testid="campaigns-table">
            <TableHeader>
              <TableRow>
                <TableHead>Campaign</TableHead>
                <TableHead>Platform</TableHead>
                <TableHead>Objective</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Pacing</TableHead>
                <TableHead className="text-right">Spent</TableHead>
                <TableHead className="text-right">Conv</TableHead>
                <TableHead className="text-right">CTR</TableHead>
                <TableHead className="text-right">ROAS</TableHead>
                <TableHead>Ends</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((c) => {
                const pct = Math.min(100, (c.spent / c.budget_total) * 100);
                return (
                  <TableRow key={c.id} className="hover:bg-slate-50 cursor-pointer">
                    <TableCell className="font-medium text-slate-900">{c.name}</TableCell>
                    <TableCell>
                      <PlatformBadge platform={c.platform === 'meta' ? 'facebook' : c.platform === 'google' ? 'youtube' : c.platform} label />
                    </TableCell>
                    <TableCell className="text-xs text-slate-600">{c.objective}</TableCell>
                    <TableCell><StatusPill status={c.status} /></TableCell>
                    <TableCell className="min-w-[120px]">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                          <div className={`h-full ${pct > 85 ? 'bg-rose-500' : pct > 60 ? 'bg-amber-500' : 'bg-emerald-500'}`} style={{ width: `${pct}%` }} />
                        </div>
                        <span className="text-[10px] tabular-nums text-slate-500">{Math.round(pct)}%</span>
                      </div>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{formatCurrency(c.spent)}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatNumber(c.conversions)}</TableCell>
                    <TableCell className="text-right tabular-nums">{c.ctr}%</TableCell>
                    <TableCell className="text-right tabular-nums">
                      <span className={`font-semibold ${c.roas >= 2.5 ? 'text-emerald-600' : 'text-amber-600'}`}>{c.roas}x</span>
                    </TableCell>
                    <TableCell className="text-xs text-slate-500">
                      {c.end_date ? format(parseISO(c.end_date), 'MMM d') : '—'}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

export default CampaignsPage;
