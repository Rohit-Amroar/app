/**
 * Compact list-style pages for the Ads section.
 * Each exports a default page component with consistent layout.
 */
import React, { useEffect, useState } from 'react';
import { Plus, Image as ImageIcon, Video as VideoIcon, Users, Layers, MousePointerClick, Activity } from 'lucide-react';
import { format, parseISO, formatDistanceToNow } from 'date-fns';
import { socialApi } from '../../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, KpiCard, PlatformBadge, StatusPill,
  LoadingGrid, EmptyState, formatNumber, formatCurrency,
} from '../../components/Primitives';
import { Button } from '../../../components/ui/button';
import { Badge } from '../../../components/ui/badge';
import { Switch } from '../../../components/ui/switch';
import { Table, TableHeader, TableHead, TableRow, TableBody, TableCell } from '../../../components/ui/table';

/* --------------------------- AD GROUPS --------------------------- */
export const AdGroupsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.adGroups().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader eyebrow="Ads · Ad Groups" title="Ad Groups" description="Targeting and pacing for each campaign cohort." />
      <SectionCard>
        {items.length === 0 ? <LoadingGrid rows={5} /> : (
          <Table data-testid="adgroups-table">
            <TableHeader>
              <TableRow>
                <TableHead>Ad group</TableHead>
                <TableHead>Campaign</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Impressions</TableHead>
                <TableHead className="text-right">Clicks</TableHead>
                <TableHead className="text-right">Spent</TableHead>
                <TableHead className="text-right">CPC</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((g) => (
                <TableRow key={g.id} className="hover:bg-slate-50">
                  <TableCell className="font-medium text-slate-900">{g.name}</TableCell>
                  <TableCell className="text-xs text-slate-500">{g.campaign_id}</TableCell>
                  <TableCell><StatusPill status={g.status} /></TableCell>
                  <TableCell className="text-right tabular-nums">{formatNumber(g.impressions)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatNumber(g.clicks)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatCurrency(g.spent)}</TableCell>
                  <TableCell className="text-right tabular-nums font-semibold">{formatCurrency(g.cpc)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- ADS --------------------------- */
export const AdsListPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.ads().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader eyebrow="Ads · Ads" title="All Ads" description="Granular performance of every individual ad creative." />
      <SectionCard>
        {items.length === 0 ? <LoadingGrid rows={5} /> : (
          <Table data-testid="ads-list-table">
            <TableHeader>
              <TableRow>
                <TableHead>Ad</TableHead>
                <TableHead>Ad group</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Impressions</TableHead>
                <TableHead className="text-right">CTR</TableHead>
                <TableHead className="text-right">Conversions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((a) => (
                <TableRow key={a.id} className="hover:bg-slate-50">
                  <TableCell className="font-medium text-slate-900">{a.name}</TableCell>
                  <TableCell className="text-xs text-slate-500">{a.ad_group_id}</TableCell>
                  <TableCell><StatusPill status={a.status} /></TableCell>
                  <TableCell className="text-right tabular-nums">{formatNumber(a.impressions)}</TableCell>
                  <TableCell className="text-right tabular-nums">{a.ctr}%</TableCell>
                  <TableCell className="text-right tabular-nums font-semibold text-emerald-600">{formatNumber(a.conversions)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- CREATIVES --------------------------- */
export const CreativesPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.creatives().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Ads · Creatives"
        title="Creative library"
        description="Reusable creative assets across campaigns — images, videos and carousels."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New creative</Button>}
      />
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3" data-testid="creatives-grid">
        {items.map((c) => {
          const Icon = c.type === 'video' ? VideoIcon : ImageIcon;
          return (
            <div key={c.id} className="bg-white rounded-2xl border border-slate-200 overflow-hidden group hover:shadow-md transition">
              <div className="aspect-video bg-slate-100 relative">
                <img src={c.thumbnail_url} alt="" className="w-full h-full object-cover group-hover:scale-105 transition" />
                <div className="absolute top-2 right-2 bg-white/90 backdrop-blur px-2 py-0.5 rounded-md text-[10px] font-semibold text-slate-700 inline-flex items-center gap-1">
                  <Icon className="w-3 h-3" /> {c.type}
                </div>
                {c.duration_secs && (
                  <div className="absolute bottom-2 right-2 bg-black/70 text-white text-[10px] px-1.5 py-0.5 rounded">{c.duration_secs}s</div>
                )}
              </div>
              <div className="p-3">
                <p className="text-sm font-semibold text-slate-900 line-clamp-1">{c.name}</p>
                <p className="text-[10px] text-slate-500 mt-0.5">ID: {c.id}</p>
              </div>
            </div>
          );
        })}
      </div>
    </PageContainer>
  );
};

/* --------------------------- AUDIENCES --------------------------- */
export const AudiencesPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.audiences().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Ads · Audiences"
        title="Audience segments"
        description="Custom, lookalike and saved audiences across networks."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New audience</Button>}
      />
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3" data-testid="audiences-grid">
        {items.map((a) => (
          <div key={a.id} className="bg-white rounded-2xl border border-slate-200 p-4 hover:shadow-md transition relative overflow-hidden">
            <div className="absolute -top-8 -right-8 w-28 h-28 rounded-full bg-gradient-to-br from-violet-100 to-indigo-100 opacity-40" />
            <div className="relative">
              <div className="flex items-center justify-between">
                <Badge variant="secondary" className="bg-violet-100 text-violet-700 border-0 text-[10px] capitalize">{a.type}</Badge>
                <Users className="w-4 h-4 text-violet-500" />
              </div>
              <h3 className="text-sm font-bold text-slate-900 mt-3 line-clamp-1">{a.name}</h3>
              <p className="text-[11px] text-slate-500 mt-1">Source: {a.source}</p>
              <div className="mt-4 flex items-baseline gap-1">
                <span className="text-2xl font-bold text-slate-900 tabular-nums">{formatNumber(a.size)}</span>
                <span className="text-xs text-slate-500">people</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </PageContainer>
  );
};

/* --------------------------- AD LEADS --------------------------- */
export const AdLeadsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.adLeads().then((r) => setItems(r.items || [])); }, []);

  const qualityTone = {
    new: 'bg-blue-50 text-blue-700 border-blue-200',
    qualified: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    unqualified: 'bg-slate-100 text-slate-600 border-slate-200',
  };

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Ads · Leads"
        title="Lead form submissions"
        description="People who submitted lead-gen forms through your paid campaigns."
      />
      <div className="grid grid-cols-3 gap-3 mb-4">
        <KpiCard label="Total leads" value={items.length}    icon={MousePointerClick} tone="violet" deltaPct={18.4} />
        <KpiCard label="Qualified"  value={items.filter((l) => l.quality === 'qualified').length} icon={Users} tone="emerald" deltaPct={6.2} />
        <KpiCard label="New today"  value={items.filter((l) => l.quality === 'new').length}       icon={Activity} tone="indigo" />
      </div>
      <SectionCard>
        {items.length === 0 ? <LoadingGrid rows={6} /> : (
          <Table data-testid="ad-leads-table">
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Phone</TableHead>
                <TableHead>Campaign</TableHead>
                <TableHead>Quality</TableHead>
                <TableHead>Submitted</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((l) => (
                <TableRow key={l.id} className="hover:bg-slate-50">
                  <TableCell className="font-medium text-slate-900">{l.full_name}</TableCell>
                  <TableCell className="text-xs text-slate-600">{l.email}</TableCell>
                  <TableCell className="text-xs text-slate-600">{l.phone}</TableCell>
                  <TableCell className="text-xs text-slate-500">{l.campaign_id}</TableCell>
                  <TableCell>
                    <span className={`text-[11px] px-2 py-0.5 rounded-full border capitalize ${qualityTone[l.quality]}`}>{l.quality}</span>
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">{formatDistanceToNow(parseISO(l.submitted_at), { addSuffix: true })}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- RULES --------------------------- */
export const RulesPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.rules().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Ads · Rules"
        title="Automated rules"
        description="Watch and act on your ad performance automatically — pause underperformers, scale winners."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New rule</Button>}
      />
      <div className="space-y-3" data-testid="rules-list">
        {items.map((r) => (
          <div key={r.id} className="bg-white rounded-2xl border border-slate-200 p-4 hover:shadow-sm transition flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-100 to-indigo-100 flex items-center justify-center">
              <Layers className="w-4 h-4 text-violet-600" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-900">{r.name}</h3>
                {r.is_active ? <Badge variant="secondary" className="bg-emerald-100 text-emerald-700 border-0 text-[10px]">Active</Badge>
                             : <Badge variant="secondary" className="bg-slate-100 text-slate-600 border-0 text-[10px]">Paused</Badge>}
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                <strong className="text-slate-700">Trigger:</strong> {r.trigger} → <strong className="text-slate-700">Action:</strong> {r.action}
              </p>
              <p className="text-[10px] text-slate-400 mt-1">
                {r.executions} runs · {r.last_run_at ? `Last run ${formatDistanceToNow(parseISO(r.last_run_at), { addSuffix: true })}` : 'Never run'}
              </p>
            </div>
            <Switch checked={r.is_active} data-testid={`rule-toggle-${r.id}`} />
          </div>
        ))}
      </div>
    </PageContainer>
  );
};
