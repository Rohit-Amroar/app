/**
 * PasswordPolicyView — Round 2 / Batch C (Apr 30 2026)
 *
 * Tenant password policy editor + live test panel.
 */
import React, { useEffect, useState } from 'react';
import { Loader2, Save, Lock, ShieldCheck, ShieldAlert } from 'lucide-react';
import { Card } from '../../../components/ui/card';
import { Button } from '../../../components/ui/button';
import { Input } from '../../../components/ui/input';
import { Switch } from '../../../components/ui/switch';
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

const ToggleField = ({ label, value, onChange, testid }) => (
  <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200 bg-white">
    <span className="text-sm text-slate-700">{label}</span>
    <Switch checked={!!value} onCheckedChange={onChange} data-testid={testid} />
  </div>
);

const PasswordPolicyView = () => {
  const [policy, setPolicy] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testPwd, setTestPwd] = useState('');
  const [testResult, setTestResult] = useState(null);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const p = await apiFetch('/api/platform/security/password-policy');
        setPolicy(p);
      } catch (err) { toast.error(`Load failed: ${err.message}`); }
      finally { setLoading(false); }
    })();
  }, []);

  const update = (field) => (v) => setPolicy((p) => ({ ...p, [field]: v }));

  const save = async () => {
    setSaving(true);
    try {
      const payload = {
        min_length: Number(policy.min_length || 8),
        require_uppercase: !!policy.require_uppercase,
        require_lowercase: !!policy.require_lowercase,
        require_digit: !!policy.require_digit,
        require_special: !!policy.require_special,
        max_age_days: policy.max_age_days ? Number(policy.max_age_days) : 0,
        history_count: Number(policy.history_count || 0),
      };
      const updated = await apiFetch('/api/platform/security/password-policy', {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      setPolicy(updated);
      toast.success('Policy saved');
    } catch (err) { toast.error(`Save failed: ${err.message}`); }
    finally { setSaving(false); }
  };

  const runTest = async () => {
    if (!testPwd) return;
    try {
      const res = await apiFetch('/api/platform/security/password-policy/validate', {
        method: 'POST',
        body: JSON.stringify({ password: testPwd }),
      });
      setTestResult(res);
    } catch (err) { toast.error(`Test failed: ${err.message}`); }
  };

  if (loading || !policy) {
    return (
      <div className="p-6 flex items-center text-slate-500">
        <Loader2 className="h-5 w-5 mr-2 animate-spin" /> Loading…
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6" data-testid="password-policy-view">
      <div>
        <div className="flex items-center gap-2">
          <Lock className="h-5 w-5 text-indigo-600" />
          <h2 className="text-xl font-bold text-slate-900" data-testid="password-policy-title">Password Policy</h2>
        </div>
        <p className="text-sm text-slate-500 mt-1">
          Tenant-wide rules applied at registration, password reset, and admin user-creation.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 border border-slate-200">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Strength requirements</h3>
          <div className="space-y-3">
            <div>
              <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Minimum length</label>
              <Input
                type="number" min={6} max={128}
                value={policy.min_length}
                onChange={(e) => update('min_length')(e.target.value)}
                data-testid="password-policy-minlen"
              />
            </div>
            <ToggleField
              label="Require uppercase letter (A–Z)"
              value={policy.require_uppercase}
              onChange={update('require_uppercase')}
              testid="password-policy-upper"
            />
            <ToggleField
              label="Require lowercase letter (a–z)"
              value={policy.require_lowercase}
              onChange={update('require_lowercase')}
              testid="password-policy-lower"
            />
            <ToggleField
              label="Require digit (0–9)"
              value={policy.require_digit}
              onChange={update('require_digit')}
              testid="password-policy-digit"
            />
            <ToggleField
              label="Require special character"
              value={policy.require_special}
              onChange={update('require_special')}
              testid="password-policy-special"
            />
          </div>
        </Card>

        <Card className="p-5 border border-slate-200">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Lifecycle</h3>
          <div className="space-y-3">
            <div>
              <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Max age (days, 0 = never)</label>
              <Input
                type="number" min={0} max={3650}
                value={policy.max_age_days || 0}
                onChange={(e) => update('max_age_days')(e.target.value)}
                data-testid="password-policy-maxage"
              />
            </div>
            <div>
              <label className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Password history (recent N blocked, max 24)</label>
              <Input
                type="number" min={0} max={24}
                value={policy.history_count || 0}
                onChange={(e) => update('history_count')(e.target.value)}
                data-testid="password-policy-history"
              />
            </div>
          </div>

          <div className="border-t border-slate-200 mt-5 pt-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">Test a password</h3>
            <div className="flex gap-2">
              <Input
                type="text" placeholder="Try a candidate"
                value={testPwd}
                onChange={(e) => setTestPwd(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && runTest()}
                data-testid="password-policy-test-input"
              />
              <Button onClick={runTest} variant="outline" size="sm" data-testid="password-policy-test-btn">Test</Button>
            </div>
            {testResult && (
              <div
                className={`mt-3 p-3 rounded-lg border text-sm flex items-start gap-2 ${
                  testResult.valid
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-rose-50 border-rose-200 text-rose-800'
                }`}
                data-testid="password-policy-test-result"
              >
                {testResult.valid
                  ? <ShieldCheck className="h-4 w-4 mt-0.5 shrink-0" />
                  : <ShieldAlert className="h-4 w-4 mt-0.5 shrink-0" />}
                <div>
                  <strong>{testResult.valid ? 'Valid' : 'Invalid'}</strong>
                  {!testResult.valid && (
                    <ul className="list-disc list-inside mt-1 text-xs">
                      {(testResult.errors || []).map((e, i) => <li key={i}>{e}</li>)}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </div>
        </Card>
      </div>

      <div className="flex justify-end">
        <Button onClick={save} disabled={saving} data-testid="password-policy-save">
          {saving ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Save className="h-4 w-4 mr-1" />}
          Save policy
        </Button>
      </div>
    </div>
  );
};

export default PasswordPolicyView;
