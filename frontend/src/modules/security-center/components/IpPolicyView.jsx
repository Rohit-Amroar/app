/**
 * IpPolicyView — Round 2 / Batch C (Apr 30 2026)
 *
 * IP allow/deny rule management.
 * Mounted as a child route inside Security Center.
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
  Loader2, Plus, Trash2, Globe, Check, X, AlertTriangle, ToggleLeft, ToggleRight,
} from 'lucide-react';
import { Card } from '../../../components/ui/card';
import { Button } from '../../../components/ui/button';
import { Input } from '../../../components/ui/input';
import { Badge } from '../../../components/ui/badge';
import { toast } from '../../../components/ui/sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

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
    try { detail = (await res.json()).detail || detail; } catch { /* noop */ }
    throw new Error(detail);
  }
  return res.json();
};

const NewRuleForm = ({ onCreated }) => {
  const [mode, setMode] = useState('allow');
  const [cidr, setCidr] = useState('');
  const [label, setLabel] = useState('');
  const [priority, setPriority] = useState(100);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!cidr.trim()) { toast.error('CIDR is required'); return; }
    setSaving(true);
    try {
      const created = await apiFetch('/api/platform/security/ip-policies', {
        method: 'POST',
        body: JSON.stringify({ mode, cidr: cidr.trim(), label, priority: Number(priority) }),
      });
      onCreated(created);
      setCidr(''); setLabel(''); setPriority(100); setMode('allow');
      toast.success('Rule added');
    } catch (err) {
      toast.error(`Add failed: ${err.message}`);
    } finally { setSaving(false); }
  };

  return (
    <Card className="p-4 border border-slate-200" data-testid="ip-policy-new-form">
      <h3 className="text-sm font-semibold text-slate-900 mb-3">Add Rule</h3>
      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
        <div className="md:col-span-2">
          <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Mode</label>
          <select
            value={mode} onChange={(e) => setMode(e.target.value)}
            className="w-full h-9 rounded-md border border-slate-300 px-2 text-sm focus:border-indigo-500 focus:outline-none"
            data-testid="ip-policy-new-mode"
          >
            <option value="allow">Allow</option>
            <option value="deny">Deny</option>
          </select>
        </div>
        <div className="md:col-span-3">
          <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">CIDR</label>
          <Input
            value={cidr} onChange={(e) => setCidr(e.target.value)}
            placeholder="10.0.0.0/8"
            data-testid="ip-policy-new-cidr"
          />
        </div>
        <div className="md:col-span-5">
          <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Label</label>
          <Input
            value={label} onChange={(e) => setLabel(e.target.value)}
            placeholder="Office VPN"
            data-testid="ip-policy-new-label"
          />
        </div>
        <div className="md:col-span-1">
          <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Pri</label>
          <Input
            type="number" value={priority}
            onChange={(e) => setPriority(e.target.value)}
            data-testid="ip-policy-new-priority"
          />
        </div>
        <div className="md:col-span-1 flex items-end">
          <Button
            size="sm" className="w-full h-9"
            onClick={submit} disabled={saving}
            data-testid="ip-policy-new-submit"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
          </Button>
        </div>
      </div>
    </Card>
  );
};

const IpPolicyView = () => {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch('/api/platform/security/ip-policies');
      setRules(Array.isArray(data) ? data : []);
    } catch (err) { toast.error(`Load failed: ${err.message}`); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const toggleActive = async (rule) => {
    try {
      const updated = await apiFetch(`/api/platform/security/ip-policies/${rule.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !rule.is_active }),
      });
      setRules((rs) => rs.map((r) => (r.id === rule.id ? updated : r)));
    } catch (err) { toast.error(`Toggle failed: ${err.message}`); }
  };

  const remove = async (rule) => {
    if (!window.confirm(`Delete rule ${rule.cidr}?`)) return;
    try {
      await apiFetch(`/api/platform/security/ip-policies/${rule.id}`, { method: 'DELETE' });
      setRules((rs) => rs.filter((r) => r.id !== rule.id));
      toast.success('Rule deleted');
    } catch (err) { toast.error(`Delete failed: ${err.message}`); }
  };

  return (
    <div className="p-6 space-y-6" data-testid="ip-policy-view">
      <div>
        <div className="flex items-center gap-2">
          <Globe className="h-5 w-5 text-indigo-600" />
          <h2 className="text-xl font-bold text-slate-900" data-testid="ip-policy-title">IP Policy</h2>
        </div>
        <p className="text-sm text-slate-500 mt-1">
          CIDR-based allow/deny rules. Deny matches override allow matches. Enforcement is feature-flagged
          (<code className="px-1 bg-slate-100 rounded text-[11px]">PLATFORM_IP_POLICY_ENFORCEMENT_ENABLED</code>) — when off,
          decisions are logged but never block.
        </p>
      </div>

      <NewRuleForm onCreated={(r) => setRules((rs) => [...rs, r])} />

      {loading ? (
        <div className="flex items-center text-slate-500">
          <Loader2 className="h-5 w-5 mr-2 animate-spin" /> Loading rules…
        </div>
      ) : rules.length === 0 ? (
        <Card className="p-12 text-center text-slate-500" data-testid="ip-policy-empty">
          <AlertTriangle className="h-8 w-8 mx-auto mb-2 text-slate-400" />
          No rules configured. With zero rules, all IPs are allowed by default.
        </Card>
      ) : (
        <Card className="border border-slate-200 overflow-hidden" data-testid="ip-policy-list">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="text-left px-4 py-2.5">Mode</th>
                <th className="text-left px-4 py-2.5">CIDR</th>
                <th className="text-left px-4 py-2.5">Label</th>
                <th className="text-left px-4 py-2.5">Priority</th>
                <th className="text-left px-4 py-2.5">Active</th>
                <th className="text-right px-4 py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => (
                <tr
                  key={r.id} data-testid={`ip-policy-row-${r.id}`}
                  className="border-t border-slate-100 hover:bg-slate-50/50"
                >
                  <td className="px-4 py-3">
                    {r.mode === 'allow' ? (
                      <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200" variant="outline">
                        <Check className="h-3 w-3 mr-1" /> Allow
                      </Badge>
                    ) : (
                      <Badge className="bg-rose-50 text-rose-700 border-rose-200" variant="outline">
                        <X className="h-3 w-3 mr-1" /> Deny
                      </Badge>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{r.cidr}</td>
                  <td className="px-4 py-3 text-slate-600">{r.label || '—'}</td>
                  <td className="px-4 py-3 text-slate-600">{r.priority}</td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() => toggleActive(r)}
                      data-testid={`ip-policy-toggle-${r.id}`}
                      className="flex items-center gap-1 text-slate-700 hover:text-indigo-600"
                    >
                      {r.is_active
                        ? <ToggleRight className="h-5 w-5 text-emerald-600" />
                        : <ToggleLeft className="h-5 w-5 text-slate-400" />}
                      <span className="text-xs">{r.is_active ? 'On' : 'Off'}</span>
                    </button>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      variant="ghost" size="sm"
                      onClick={() => remove(r)}
                      data-testid={`ip-policy-delete-${r.id}`}
                      className="text-rose-600 hover:text-rose-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
};

export default IpPolicyView;
