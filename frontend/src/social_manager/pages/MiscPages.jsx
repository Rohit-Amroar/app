/**
 * Misc pages — Reports, Dashboards, Approvals, Automations,
 * Media library, Social Leads, Settings.
 *
 * Each is a tightly-scoped list/grid with a consistent header.
 */
import React, { useEffect, useState } from 'react';
import {
  ClipboardList, LayoutDashboard, CheckCircle2, X, Workflow,
  Image as ImageIcon, Plus, UserPlus, Settings as SettingsIcon, Play,
  Save, Globe, Bell, ShieldCheck, Sparkles, Clock,
} from 'lucide-react';
import { format, parseISO, formatDistanceToNow } from 'date-fns';
import { toast } from 'sonner';
import { socialApi } from '../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, KpiCard, StatusPill, PlatformBadge,
  PlatformBadgeStack, LoadingGrid, EmptyState, formatNumber,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { Input } from '../../components/ui/input';
import { Switch } from '../../components/ui/switch';
import { Label } from '../../components/ui/label';
import { Table, TableHeader, TableHead, TableRow, TableBody, TableCell } from '../../components/ui/table';
import { Avatar, AvatarFallback } from '../../components/ui/avatar';

/* --------------------------- REPORTS --------------------------- */
export const ReportsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.reports().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Reports"
        title="Scheduled reports"
        description="Email- and Slack-delivered reports for executives and stakeholders."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New report</Button>}
      />
      <SectionCard>
        {items.length === 0 ? <LoadingGrid rows={3} /> : (
          <Table data-testid="reports-table">
            <TableHeader>
              <TableRow>
                <TableHead>Report</TableHead>
                <TableHead>Owner</TableHead>
                <TableHead>Schedule</TableHead>
                <TableHead>Last run</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((r) => (
                <TableRow key={r.id} className="hover:bg-slate-50">
                  <TableCell className="font-medium text-slate-900">
                    <span className="inline-flex items-center gap-2"><ClipboardList className="w-4 h-4 text-violet-500" />{r.name}</span>
                  </TableCell>
                  <TableCell><Avatar className="w-7 h-7 inline-flex"><AvatarFallback className="text-[10px]">{r.owner.split(' ').map((n) => n[0]).join('')}</AvatarFallback></Avatar><span className="text-xs ml-2 text-slate-600">{r.owner}</span></TableCell>
                  <TableCell><Badge variant="secondary" className="bg-indigo-100 text-indigo-700 border-0">{r.schedule}</Badge></TableCell>
                  <TableCell className="text-xs text-slate-500">{formatDistanceToNow(parseISO(r.last_run), { addSuffix: true })}</TableCell>
                  <TableCell className="text-right"><Button variant="ghost" size="sm"><Play className="w-3.5 h-3.5 mr-1" />Run</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- DASHBOARDS --------------------------- */
export const DashboardsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.dashboards().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Dashboards"
        title="Shared dashboards"
        description="Curated cross-functional dashboards for execs, marketing and revenue ops."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New dashboard</Button>}
      />
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3" data-testid="dashboards-grid">
        {items.map((d) => (
          <div key={d.id} className="bg-white rounded-2xl border border-slate-200 p-5 hover:shadow-md transition cursor-pointer relative overflow-hidden">
            <div className="absolute -top-10 -right-10 w-32 h-32 rounded-full bg-gradient-to-br from-violet-100 to-indigo-100 opacity-40" />
            <div className="relative">
              <LayoutDashboard className="w-5 h-5 text-violet-600" />
              <h3 className="text-base font-bold text-slate-900 mt-2">{d.name}</h3>
              <p className="text-xs text-slate-500 mt-0.5">Owner · {d.owner}</p>
              <div className="flex items-center justify-between mt-4 text-xs">
                <span className="text-slate-500">{d.tiles} tiles</span>
                <Badge variant="secondary" className="bg-emerald-100 text-emerald-700 border-0">Shared · {d.shared_with}</Badge>
              </div>
            </div>
          </div>
        ))}
      </div>
    </PageContainer>
  );
};

/* --------------------------- APPROVALS --------------------------- */
export const ApprovalsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.approvals().then((r) => setItems(r.items || [])); }, []);
  const handleAction = (id, action) => {
    toast.success(`${action} (mock)`);
    setItems((p) => p.filter((x) => x.id !== id));
  };
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Approvals"
        title="Pending approvals"
        description="Content waiting for the right person to greenlight it."
      />
      {items.length === 0 ? (
        <EmptyState title="All caught up" description="No items waiting for approval." />
      ) : (
        <div className="space-y-3" data-testid="approvals-list">
          {items.map((p) => (
            <div key={p.id} className="bg-white rounded-2xl border border-slate-200 p-4 flex items-start gap-4 hover:shadow-sm transition">
              <div className="w-16 h-16 rounded-xl bg-slate-100 overflow-hidden shrink-0">
                {p.media?.[0]?.url && <img src={p.media[0].url} alt="" className="w-full h-full object-cover" />}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <PlatformBadgeStack platforms={p.platforms} />
                  <Badge variant="secondary" className="bg-violet-100 text-violet-700 border-0 text-[10px]">{p.approval_status || 'pending'}</Badge>
                </div>
                <p className="text-sm font-semibold text-slate-900 mt-1.5 line-clamp-1">{p.title}</p>
                <p className="text-xs text-slate-500 line-clamp-2 mt-0.5">{p.body}</p>
                <div className="text-[11px] text-slate-400 mt-1.5">Author · {p.author} · scheduled {format(parseISO(p.scheduled_at), 'PP p')}</div>
              </div>
              <div className="flex flex-col gap-2 shrink-0">
                <Button onClick={() => handleAction(p.id, 'Approved')} size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white" data-testid={`approve-${p.id}`}>
                  <CheckCircle2 className="w-3.5 h-3.5 mr-1" />Approve
                </Button>
                <Button onClick={() => handleAction(p.id, 'Rejected')} variant="outline" size="sm" className="text-rose-600 hover:bg-rose-50 hover:text-rose-700" data-testid={`reject-${p.id}`}>
                  <X className="w-3.5 h-3.5 mr-1" />Reject
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </PageContainer>
  );
};

/* --------------------------- AUTOMATIONS --------------------------- */
export const AutomationsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.automations().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer>
      <PageHeader
        eyebrow="Automations"
        title="Engagement automations"
        description="Trigger reflows, route negative sentiment, push leads into your CRM — all hands-off."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />New automation</Button>}
      />
      <div className="space-y-3" data-testid="automations-list">
        {items.map((r) => (
          <div key={r.id} className="bg-white rounded-2xl border border-slate-200 p-4 hover:shadow-sm transition flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-100 to-teal-100 flex items-center justify-center">
              <Workflow className="w-4 h-4 text-emerald-600" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-900">{r.name}</h3>
                {r.is_active ? <Badge variant="secondary" className="bg-emerald-100 text-emerald-700 border-0 text-[10px]">Live</Badge>
                             : <Badge variant="secondary" className="bg-slate-100 text-slate-600 border-0 text-[10px]">Paused</Badge>}
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                When <strong className="text-slate-700">{r.trigger}</strong> → <strong className="text-slate-700">{r.action}</strong>
              </p>
              <p className="text-[10px] text-slate-400 mt-1">
                {r.executions} executions · {r.last_run_at ? formatDistanceToNow(parseISO(r.last_run_at), { addSuffix: true }) : 'Never run'}
              </p>
            </div>
            <Switch checked={r.is_active} data-testid={`auto-toggle-${r.id}`} />
          </div>
        ))}
      </div>
    </PageContainer>
  );
};

/* --------------------------- MEDIA --------------------------- */
export const MediaPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.media().then((r) => setItems(r.items || [])); }, []);
  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Media library"
        title="Brand assets"
        description="Centralised library of every image, video and template ready for publishing."
        actions={<Button size="sm" className="bg-violet-600 hover:bg-violet-700 text-white"><Plus className="w-4 h-4 mr-1.5" />Upload</Button>}
      />
      {items.length === 0 ? <LoadingGrid rows={4} /> : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6 gap-3" data-testid="media-grid">
          {items.map((m) => (
            <div key={m.id} className="bg-white rounded-xl border border-slate-200 overflow-hidden hover:shadow-md transition group cursor-pointer">
              <div className="aspect-square bg-slate-100 relative overflow-hidden">
                <img src={m.url} alt={m.name} className="w-full h-full object-cover group-hover:scale-105 transition" />
                <div className="absolute top-1.5 left-1.5 bg-white/90 backdrop-blur px-1.5 py-0.5 rounded text-[9px] font-bold text-slate-700 inline-flex items-center gap-0.5">
                  <ImageIcon className="w-2.5 h-2.5" />{m.type}
                </div>
              </div>
              <div className="p-2.5">
                <p className="text-[11px] font-semibold text-slate-900 line-clamp-1">{m.name}</p>
                <p className="text-[10px] text-slate-500 mt-0.5">{(m.size_kb / 1024).toFixed(1)} MB</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </PageContainer>
  );
};

/* --------------------------- SOCIAL LEADS --------------------------- */
export const SocialLeadsPage = () => {
  const [items, setItems] = useState([]);
  useEffect(() => { socialApi.leads().then((r) => setItems(r.items || [])); }, []);
  const stageTone = {
    new: 'bg-blue-50 text-blue-700 border-blue-200',
    contacted: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    qualified: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    won: 'bg-violet-50 text-violet-700 border-violet-200',
    lost: 'bg-slate-100 text-slate-600 border-slate-200',
  };
  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Social Leads"
        title="Leads from social"
        description="Every lead generated organically or through paid social — synced into your CRM pipeline."
      />
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-5">
        <KpiCard label="Total"      value={items.length} icon={UserPlus} tone="violet" deltaPct={14.2} />
        <KpiCard label="Qualified"  value={items.filter((l) => l.stage === 'qualified').length} icon={CheckCircle2} tone="emerald" deltaPct={9.1} />
        <KpiCard label="Won"        value={items.filter((l) => l.stage === 'won').length} icon={Sparkles} tone="indigo" deltaPct={2.4} />
        <KpiCard label="Avg score"  value={items.length ? Math.round(items.reduce((a, l) => a + l.score, 0) / items.length) : 0} icon={ShieldCheck} tone="amber" />
      </div>
      <SectionCard>
        {items.length === 0 ? <LoadingGrid rows={5} /> : (
          <Table data-testid="social-leads-table">
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Source</TableHead>
                <TableHead>Stage</TableHead>
                <TableHead className="text-right">Score</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((l) => (
                <TableRow key={l.id} className="hover:bg-slate-50 cursor-pointer">
                  <TableCell className="font-medium text-slate-900">{l.name}</TableCell>
                  <TableCell className="text-xs text-slate-600">{l.email}</TableCell>
                  <TableCell><PlatformBadge platform={l.source_channel} label /></TableCell>
                  <TableCell><span className={`text-[11px] px-2 py-0.5 rounded-full border capitalize ${stageTone[l.stage]}`}>{l.stage}</span></TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex items-center gap-1">
                      <div className="w-12 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                        <div className={`h-full ${l.score >= 75 ? 'bg-emerald-500' : l.score >= 50 ? 'bg-amber-500' : 'bg-rose-500'}`} style={{ width: `${l.score}%` }} />
                      </div>
                      <span className="text-xs font-semibold tabular-nums w-6 text-right">{l.score}</span>
                    </div>
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">{formatDistanceToNow(parseISO(l.created_at), { addSuffix: true })}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </PageContainer>
  );
};

/* --------------------------- SETTINGS --------------------------- */
export const SettingsPage = () => {
  const [settings, setSettings] = useState(null);
  useEffect(() => { socialApi.settings().then(setSettings); }, []);
  if (!settings) return <PageContainer><PageHeader eyebrow="Settings" title="Workspace settings" /><LoadingGrid rows={4} /></PageContainer>;
  return (
    <PageContainer className="!max-w-3xl">
      <PageHeader
        eyebrow="Settings"
        title="Workspace settings"
        description="Defaults, approvals and AI behavior for your social workspace."
        actions={<Button size="sm" onClick={() => toast.success('Settings saved (mock)')} className="bg-violet-600 hover:bg-violet-700 text-white"><Save className="w-4 h-4 mr-1.5" />Save</Button>}
      />

      <SectionCard title="Defaults" className="mb-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label className="text-xs">Default timezone</Label>
            <Input defaultValue={settings.default_timezone} className="mt-1.5 h-9" data-testid="settings-timezone" />
          </div>
          <div>
            <Label className="text-xs">Auto-publish window (mins)</Label>
            <Input type="number" defaultValue={settings.auto_publish_window_minutes} className="mt-1.5 h-9" data-testid="settings-publish-window" />
          </div>
          <div className="col-span-2">
            <Label className="text-xs">Default signature</Label>
            <Input defaultValue={settings.default_signature} className="mt-1.5 h-9" data-testid="settings-signature" />
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Behavior" className="mb-4">
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-medium text-slate-900 flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-violet-500" /> Require approval for paid posts</div>
              <p className="text-xs text-slate-500 mt-0.5">Block paid content from publishing until an admin approves.</p>
            </div>
            <Switch defaultChecked={settings.approval_required_for_paid} data-testid="settings-approval" />
          </div>
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-medium text-slate-900 flex items-center gap-2"><Sparkles className="w-4 h-4 text-violet-500" /> Enable AI Assist</div>
              <p className="text-xs text-slate-500 mt-0.5">Generate captions, hashtags and replies with on-tenant AI.</p>
            </div>
            <Switch defaultChecked={settings.ai_assist_enabled} data-testid="settings-ai" />
          </div>
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-medium text-slate-900 flex items-center gap-2"><Bell className="w-4 h-4 text-violet-500" /> Notify on negative sentiment</div>
              <p className="text-xs text-slate-500 mt-0.5">Slack alerts when sentiment dips below threshold.</p>
            </div>
            <Switch defaultChecked={true} data-testid="settings-notify-neg" />
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Connections summary">
        <div className="flex items-center justify-between">
          <div className="text-sm text-slate-700 inline-flex items-center gap-2"><Globe className="w-4 h-4 text-violet-500" /> {settings.active_connections} active connections</div>
          <Button variant="outline" size="sm" asChild><a href="/social-manager/connections">Manage</a></Button>
        </div>
      </SectionCard>
    </PageContainer>
  );
};
