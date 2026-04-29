/**
 * QuotasPage — Round 2 / Batch C (Apr 30 2026)
 *
 * Per-tenant usage dashboard + admin controls.
 *
 * Backend contract:
 *   GET    /api/platform/quotas
 *   GET    /api/platform/quotas/{key}
 *   PUT    /api/platform/quotas/{key}             body {limit?: int|null}
 *   POST   /api/platform/quotas/{key}/reset
 *
 * Mutations require system.assign_permissions (tenant_admin sentinel).
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Loader2, RefreshCw, ShieldCheck, ChevronLeft, Edit2, RotateCcw,
  Database, Cloud, Users, Activity, Save, X,
} from 'lucide-react';
import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { toast } from '../../components/ui/sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const CATEGORY_META = {
  usage:    { label: 'Usage',      icon: Activity, color: 'indigo' },
  api:      { label: 'API',        icon: Cloud,    color: 'sky' },
  storage:  { label: 'Storage',    icon: Database, color: 'amber' },
  identity: { label: 'Identity',   icon: Users,    color: 'emerald' },
};

const STATUS_BADGE = {
  ok:       'bg-emerald-50 text-emerald-700 border-emerald-200',
  warning:  'bg-amber-50 text-amber-700 border-amber-200',
  exceeded: 'bg-rose-50 text-rose-700 border-rose-200',
  unknown:  'bg-slate-50 text-slate-600 border-slate-200',
};

const apiFetch = async (path, options = {}) => {
  const token = localStorage.getItem('token') || localStorage.getItem('access_token');
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: token ? `Bearer ${token}` : '',
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch { /* noop */ }
    throw new Error(detail);
  }
  return res.json();
};

const formatNumber = (n, unit) => {
  if (n === null || n === undefined) return '∞';
  if (unit === 'bytes') {
    const u = ['B', 'KB', 'MB', 'GB', 'TB'];
    let i = 0; let v = Number(n);
    while (v >= 1024 && i < u.length - 1) { v /= 1024; i += 1; }
    return `${v.toFixed(v < 10 ? 1 : 0)} ${u[i]}`;
  }
  return Number(n).toLocaleString();
};

const QuotaRow = ({ quota, onEdit, onReset, busy }) => {
  const cat = CATEGORY_META[quota.category] || CATEGORY_META.usage;
  const Icon = cat.icon;
  const pct = Math.min(100, Math.max(0, Number(quota.percent || 0)));
  const barColor = quota.status === 'exceeded'
    ? 'bg-rose-500'
    : quota.status === 'warning' ? 'bg-amber-500' : 'bg-emerald-500';

  return (
    <Card
      className="p-5 border border-slate-200 hover:border-slate-300 transition-colors"
      data-testid={`quota-row-${quota.key}`}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          <div className={`shrink-0 w-10 h-10 rounded-lg flex items-center justify-center bg-${cat.color}-50 text-${cat.color}-600`}>
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="font-semibold text-slate-900 text-sm" data-testid={`quota-label-${quota.key}`}>
                {quota.label || quota.key}
              </h3>
              <Badge variant="outline" className={`${STATUS_BADGE[quota.status] || STATUS_BADGE.ok} text-[11px]`} data-testid={`quota-status-${quota.key}`}>
                {quota.status?.toUpperCase()}
              </Badge>
              <span className="text-[11px] uppercase tracking-wide text-slate-400 font-medium">
                {quota.period}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5 truncate font-mono">{quota.key}</p>
            <p className="text-xs text-slate-600 mt-1">{quota.description}</p>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <Button
            variant="ghost" size="sm"
            onClick={() => onEdit(quota)}
            disabled={busy}
            data-testid={`quota-edit-${quota.key}`}
            className="text-slate-600 hover:text-indigo-600"
          >
            <Edit2 className="h-3.5 w-3.5 mr-1" /> Limit
          </Button>
          <Button
            variant="ghost" size="sm"
            onClick={() => onReset(quota)}
            disabled={busy}
            data-testid={`quota-reset-${quota.key}`}
            className="text-slate-600 hover:text-rose-600"
          >
            <RotateCcw className="h-3.5 w-3.5 mr-1" /> Reset
          </Button>
        </div>
      </div>
      <div className="mt-4">
        <div className="flex items-center justify-between text-xs text-slate-700 mb-1">
          <span>
            <span className="font-semibold" data-testid={`quota-usage-${quota.key}`}>
              {formatNumber(quota.current_usage, quota.unit)}
            </span>
            <span className="text-slate-400"> / </span>
            <span data-testid={`quota-limit-${quota.key}`}>{formatNumber(quota.limit, quota.unit)}</span>
          </span>
          <span className="text-slate-500">{pct.toFixed(1)}%</span>
        </div>
        <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full ${barColor} transition-all`}
            style={{ width: `${pct}%` }}
            data-testid={`quota-bar-${quota.key}`}
          />
        </div>
      </div>
    </Card>
  );
};

const EditLimitModal = ({ quota, onClose, onSaved }) => {
  const [value, setValue] = useState(quota?.limit ?? '');
  const [saving, setSaving] = useState(false);

  if (!quota) return null;

  const submit = async (clear = false) => {
    setSaving(true);
    try {
      const body = clear ? { limit: null } : { limit: Number(value) };
      const updated = await apiFetch(`/api/platform/quotas/${quota.key}`, {
        method: 'PUT',
        body: JSON.stringify(body),
      });
      toast.success('Limit updated');
      onSaved(updated);
    } catch (err) {
      toast.error(`Failed: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4" data-testid="quota-edit-modal">
      <Card className="w-full max-w-md p-6">
        <div className="flex items-start justify-between mb-4">
          <div>
            <h3 className="font-semibold text-slate-900">Edit Limit</h3>
            <p className="text-xs text-slate-500 font-mono mt-0.5">{quota.key}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} data-testid="quota-edit-close">
            <X className="h-4 w-4" />
          </Button>
        </div>
        <div className="space-y-3">
          <div>
            <label className="text-xs uppercase tracking-wide text-slate-500 font-medium">
              New limit ({quota.unit})
            </label>
            <Input
              type="number"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              min="0"
              data-testid="quota-edit-input"
              autoFocus
            />
          </div>
          <p className="text-xs text-slate-500">
            Leave the field as-is and click <strong>Reset to default</strong> to remove the override and fall back
            to the catalog default.
          </p>
        </div>
        <div className="flex justify-end gap-2 mt-5">
          <Button
            variant="outline" size="sm"
            onClick={() => submit(true)} disabled={saving}
            data-testid="quota-edit-clear"
          >
            Reset to default
          </Button>
          <Button
            size="sm"
            onClick={() => submit(false)} disabled={saving || value === ''}
            data-testid="quota-edit-save"
          >
            {saving ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Save className="h-4 w-4 mr-1" />}
            Save
          </Button>
        </div>
      </Card>
    </div>
  );
};

const QuotasPage = () => {
  const [quotas, setQuotas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch('/api/platform/quotas');
      setQuotas(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(`Load failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const onReset = async (q) => {
    if (!window.confirm(`Reset ${q.key} usage counter to 0?`)) return;
    setBusy(true);
    try {
      const updated = await apiFetch(`/api/platform/quotas/${q.key}/reset`, { method: 'POST' });
      setQuotas((rows) => rows.map((r) => (r.key === q.key ? { ...r, ...updated } : r)));
      toast.success('Usage reset');
    } catch (err) {
      toast.error(`Reset failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const onSaved = (updated) => {
    setQuotas((rows) => rows.map((r) => (r.key === updated.key ? { ...r, ...updated } : r)));
    setEditing(null);
  };

  const grouped = useMemo(() => {
    const out = {};
    for (const q of quotas) {
      const cat = q.category || 'usage';
      out[cat] = out[cat] || [];
      out[cat].push(q);
    }
    return out;
  }, [quotas]);

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="max-w-6xl mx-auto px-6 py-8">
        <div className="flex items-center justify-between mb-6">
          <div>
            <Link
              to="/setup"
              className="inline-flex items-center text-xs text-slate-500 hover:text-indigo-600 mb-2"
              data-testid="quotas-back-link"
            >
              <ChevronLeft className="h-3.5 w-3.5 mr-1" /> Back to Setup
            </Link>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2" data-testid="quotas-page-title">
              <ShieldCheck className="h-6 w-6 text-indigo-600" /> Quotas & Usage
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Monitor and control per-tenant usage limits. Soft-warning fires at 80% — over-limit returns 429.
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline" size="sm"
              onClick={refresh} disabled={loading}
              data-testid="quotas-refresh-btn"
            >
              <RefreshCw className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} /> Refresh
            </Button>
          </div>
        </div>

        {loading && quotas.length === 0 ? (
          <div className="flex items-center justify-center py-20 text-slate-500">
            <Loader2 className="h-5 w-5 mr-2 animate-spin" /> Loading quotas…
          </div>
        ) : (
          <div className="space-y-8" data-testid="quotas-list">
            {Object.entries(CATEGORY_META).map(([catKey, meta]) => {
              const rows = grouped[catKey] || [];
              if (!rows.length) return null;
              return (
                <section key={catKey} data-testid={`quotas-section-${catKey}`}>
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                    {meta.label}
                  </h2>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {rows.map((q) => (
                      <QuotaRow
                        key={q.key}
                        quota={q}
                        onEdit={setEditing}
                        onReset={onReset}
                        busy={busy}
                      />
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </div>
      <EditLimitModal quota={editing} onClose={() => setEditing(null)} onSaved={onSaved} />
    </div>
  );
};

export default QuotasPage;
