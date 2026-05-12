/**
 * Connections — provider grid with mock OAuth flow.
 *  - Lists connected accounts with status, scopes, last-sync.
 *  - "Connect" button opens a mock OAuth dialog that simulates redirect
 *    -> spinner -> success -> connection appears.
 *  - Per-connection sync / disconnect / reauth actions.
 */
import React, { useEffect, useState } from 'react';
import {
  CheckCircle2, AlertTriangle, RefreshCw, Plug2, Trash2,
  Loader2, ShieldCheck, Calendar, KeySquare, ChevronRight, X,
} from 'lucide-react';
import { formatDistanceToNow, parseISO } from 'date-fns';
import { toast } from 'sonner';
import { socialApi } from '../services/socialApi';
import { PROVIDERS } from '../constants/platforms';
import {
  PageContainer, PageHeader, SectionCard, StatusPill, LoadingGrid,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { Dialog, DialogContent } from '../../components/ui/dialog';

const STATUS_ICON = {
  connected:     <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />,
  needs_reauth:  <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />,
  error:         <AlertTriangle className="w-3.5 h-3.5 text-rose-500" />,
  syncing:       <Loader2 className="w-3.5 h-3.5 text-blue-500 animate-spin" />,
};

const MockOAuthDialog = ({ provider, open, onClose, onSuccess }) => {
  const [step, setStep] = useState('intro'); // intro | redirecting | success
  useEffect(() => {
    if (!open) setStep('intro');
  }, [open]);

  const handleAuthorize = async () => {
    setStep('redirecting');
    try {
      await socialApi.connect(provider.key);
      setTimeout(() => setStep('success'), 1500);
      setTimeout(() => {
        onSuccess(provider.key);
        onClose();
      }, 2600);
    } catch (e) {
      toast.error('Mock OAuth failed');
      onClose();
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="sm:max-w-md p-0 overflow-hidden" data-testid="mock-oauth-dialog">
        <div className="px-6 pt-6 pb-5 bg-gradient-to-br from-slate-50 to-white border-b border-slate-100">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-2xl flex items-center justify-center text-white shadow-lg" style={{ backgroundColor: provider.color }}>
                <Plug2 className="w-5 h-5" />
              </div>
              <div>
                <div className="text-xs font-medium text-violet-600 uppercase tracking-wider">Mock OAuth</div>
                <div className="text-lg font-bold text-slate-900">Connect {provider.name}</div>
                <div className="text-xs text-slate-500">{provider.subtext}</div>
              </div>
            </div>
            <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="p-6 min-h-[180px]">
          {step === 'intro' && (
            <>
              <p className="text-sm text-slate-600">
                You're about to authorise <strong>Cluvik Social</strong> to access your {provider.name} workspace.
                This is a demo flow — no real OAuth redirect will occur.
              </p>
              <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] font-semibold text-slate-700 uppercase tracking-wider mb-2">Requested permissions</div>
                <ul className="space-y-1.5 text-xs text-slate-600">
                  <li className="flex gap-2"><ShieldCheck className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" /> Read profile and page metadata</li>
                  <li className="flex gap-2"><ShieldCheck className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" /> Publish posts to pages/accounts</li>
                  <li className="flex gap-2"><ShieldCheck className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" /> Read engagement, comments and audience metrics</li>
                  <li className="flex gap-2"><ShieldCheck className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" /> Manage ad campaigns (where applicable)</li>
                </ul>
              </div>
              <div className="mt-5 flex justify-end gap-2">
                <Button variant="outline" size="sm" onClick={onClose}>Cancel</Button>
                <Button size="sm" onClick={handleAuthorize} className="bg-violet-600 hover:bg-violet-700 text-white" data-testid="mock-oauth-authorize">
                  Authorize {provider.name}
                </Button>
              </div>
            </>
          )}
          {step === 'redirecting' && (
            <div className="text-center py-6">
              <Loader2 className="w-8 h-8 mx-auto text-violet-600 animate-spin" />
              <p className="mt-4 text-sm font-medium text-slate-900">Redirecting to {provider.name}…</p>
              <p className="text-xs text-slate-500 mt-1">Please wait — simulating the OAuth handshake.</p>
            </div>
          )}
          {step === 'success' && (
            <div className="text-center py-6" data-testid="mock-oauth-success">
              <div className="w-12 h-12 mx-auto rounded-full bg-emerald-100 flex items-center justify-center">
                <CheckCircle2 className="w-6 h-6 text-emerald-600" />
              </div>
              <p className="mt-4 text-sm font-bold text-slate-900">Connected to {provider.name}</p>
              <p className="text-xs text-slate-500 mt-1">Your accounts are now syncing in the background.</p>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
};

const ConnectionRow = ({ conn, onSync, onDisconnect, syncingId }) => {
  const provider = PROVIDERS[conn.provider] || { name: conn.provider, color: '#888' };
  const expiresSoon = (() => {
    try { return parseISO(conn.expires_at) < new Date(Date.now() + 7 * 86400_000); } catch { return false; }
  })();

  return (
    <div className="flex flex-col md:flex-row md:items-center gap-3 p-4 border border-slate-200 rounded-2xl bg-white hover:shadow-sm transition" data-testid={`connection-row-${conn.id}`}>
      <div className="flex items-center gap-3 min-w-0 flex-1">
        <div className="w-11 h-11 rounded-xl flex items-center justify-center text-white shadow-sm shrink-0" style={{ backgroundColor: provider.color }}>
          <Plug2 className="w-4.5 h-4.5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-slate-900 truncate">{conn.account_name}</span>
            {STATUS_ICON[conn.status]}
          </div>
          <div className="text-xs text-slate-500 truncate">{conn.handle} · {provider.name}</div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1.5">
            <span className="text-[11px] text-slate-500 inline-flex items-center gap-1">
              <RefreshCw className="w-3 h-3" /> {formatDistanceToNow(parseISO(conn.last_sync_at), { addSuffix: true })}
            </span>
            <span className="text-[11px] text-slate-500 inline-flex items-center gap-1">
              <KeySquare className="w-3 h-3" /> {conn.scopes.length} scopes
            </span>
            <span className={`text-[11px] inline-flex items-center gap-1 ${expiresSoon ? 'text-amber-600 font-medium' : 'text-slate-500'}`}>
              <Calendar className="w-3 h-3" /> token {expiresSoon ? 'expiring' : 'valid'}
            </span>
          </div>
          <div className="flex flex-wrap gap-1 mt-2">
            {conn.profiles.map((p) => (
              <Badge key={p.id} variant="secondary" className="text-[10px] bg-slate-100 text-slate-600 border-slate-200">
                {p.name}
              </Badge>
            ))}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <StatusPill status={conn.status} />
        <Button
          variant="outline"
          size="sm"
          onClick={() => onSync(conn.id)}
          disabled={syncingId === conn.id}
          data-testid={`connection-sync-${conn.id}`}
        >
          {syncingId === conn.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          <span className="ml-1.5 hidden md:inline">Sync</span>
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onDisconnect(conn.id)}
          className="text-rose-600 hover:text-rose-700 hover:bg-rose-50"
          data-testid={`connection-disconnect-${conn.id}`}
        >
          <Trash2 className="w-3.5 h-3.5" />
        </Button>
      </div>
    </div>
  );
};

const ConnectionsPage = () => {
  const [data, setData] = useState({ connections: [], providers: [] });
  const [loading, setLoading] = useState(true);
  const [syncingId, setSyncingId] = useState(null);
  const [dialogProvider, setDialogProvider] = useState(null);

  const fetchConnections = async () => {
    const res = await socialApi.connections();
    setData(res);
  };

  useEffect(() => {
    fetchConnections().finally(() => setLoading(false));
  }, []);

  const handleSync = async (id) => {
    setSyncingId(id);
    try {
      await socialApi.sync(id);
      toast.success('Sync triggered');
      await fetchConnections();
    } catch {
      toast.error('Sync failed');
    } finally {
      setSyncingId(null);
    }
  };

  const handleDisconnect = async (id) => {
    if (!window.confirm('Disconnect this account? You can reconnect later.')) return;
    await socialApi.disconnect(id);
    toast.success('Disconnected (mock)');
    fetchConnections();
  };

  const handleProviderClick = (key) => {
    const provider = PROVIDERS[key];
    if (!provider) return;
    setDialogProvider(provider);
  };

  const handleSuccess = (providerKey) => {
    toast.success(`${PROVIDERS[providerKey].name} connected (mock)`);
    fetchConnections();
  };

  const connectedKeys = new Set(data.connections.map((c) => c.provider));
  const stats = {
    total: data.connections.length,
    healthy: data.connections.filter((c) => c.status === 'connected').length,
    issues: data.connections.filter((c) => c.status !== 'connected').length,
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Connections"
        title="Linked social accounts"
        description="Securely connect your social and ad accounts. We use a mock OAuth flow for this prototype — no real platforms are contacted."
        actions={
          <div className="flex items-center gap-3 text-xs">
            <span className="flex items-center gap-1.5 text-slate-600"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> {stats.healthy} healthy</span>
            <span className="flex items-center gap-1.5 text-slate-600"><AlertTriangle className="w-3.5 h-3.5 text-amber-500" /> {stats.issues} need attention</span>
          </div>
        }
      />

      {/* Add new */}
      <SectionCard title="Add a new connection" action={<span className="text-xs text-slate-500">Mock OAuth · demo only</span>}>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3" data-testid="provider-catalog-grid">
          {data.providers.map((p) => {
            const connected = connectedKeys.has(p.key);
            return (
              <button
                key={p.key}
                onClick={() => handleProviderClick(p.key)}
                className="group relative rounded-2xl border border-slate-200 bg-white p-4 text-left hover:border-violet-300 hover:shadow-md transition"
                data-testid={`connect-provider-${p.key}`}
              >
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-lg flex items-center justify-center text-white shadow-sm" style={{ backgroundColor: p.color }}>
                    <Plug2 className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{p.name}</div>
                    <div className="text-[11px] text-slate-500">{p.subtext}</div>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs">
                  {connected ? (
                    <span className="text-emerald-600 font-medium inline-flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" /> Connected
                    </span>
                  ) : (
                    <span className="text-violet-600 font-medium">Add account</span>
                  )}
                  <ChevronRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 group-hover:text-violet-600 transition" />
                </div>
              </button>
            );
          })}
        </div>
      </SectionCard>

      {/* Connection list */}
      <div className="mt-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-slate-700 uppercase tracking-wider">Your connections</h2>
          <span className="text-xs text-slate-500">{stats.total} active</span>
        </div>
        {loading ? (
          <LoadingGrid rows={4} />
        ) : (
          <div className="space-y-2.5" data-testid="connections-list">
            {data.connections.map((c) => (
              <ConnectionRow key={c.id} conn={c} onSync={handleSync} onDisconnect={handleDisconnect} syncingId={syncingId} />
            ))}
          </div>
        )}
      </div>

      <MockOAuthDialog
        provider={dialogProvider || { key: 'meta', name: '', color: '#000', subtext: '' }}
        open={!!dialogProvider}
        onClose={() => setDialogProvider(null)}
        onSuccess={handleSuccess}
      />
    </PageContainer>
  );
};

export default ConnectionsPage;
