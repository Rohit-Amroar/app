/**
 * RBACMigrationPage — Phase R1 admin tool
 *
 * Single-click endpoint that backfills the SystemAdministrator permission
 * set onto every user in the tenant whose legacy role_id is in the admin
 * allow-list. Idempotent. Safe to re-run.
 *
 * Route suggestion: /setup/rbac-migration  (gated by useIsSystemAdmin)
 */
import React, { useEffect, useState } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { Shield, AlertTriangle, CheckCircle, RefreshCw, Users, Crown, KeyRound } from 'lucide-react';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/card';
import { Badge } from '../components/ui/badge';

const API = process.env.REACT_APP_BACKEND_URL;
const hdr = () => ({ Authorization: `Bearer ${localStorage.getItem('token')}` });

export default function RBACMigrationPage() {
  const [audit, setAudit] = useState(null);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    setLoading(true);
    try {
      const r = await axios.get(`${API}/api/rbac/audit`, { headers: hdr() });
      setAudit(r.data);
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Failed to load RBAC audit');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);

  const runMigration = async () => {
    if (!window.confirm('Run the RBAC R1 migration? This assigns the SystemAdministrator permission set to every legacy-admin user. Idempotent and safe to re-run.')) return;
    setRunning(true);
    setResult(null);
    try {
      const r = await axios.post(`${API}/api/rbac/migrate`, {}, { headers: hdr() });
      setResult(r.data);
      toast.success(`Migrated ${r.data.newly_migrated} user(s).`);
      await refresh();
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Migration failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6" data-testid="rbac-migration-page">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold flex items-center gap-2">
            <Shield className="h-6 w-6 text-indigo-600" />
            RBAC R1 — Capability Migration
          </h1>
          <p className="text-sm text-slate-600 mt-1 max-w-2xl">
            Phase R1 separates <strong>hierarchy roles</strong> (record visibility) from
            <strong> permission-set capability</strong> (admin / setup access). This page
            backfills the canonical <code>SystemAdministrator</code> permission set onto
            every user whose legacy <code>role_id</code> grants admin capability.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={refresh} data-testid="rbac-refresh-btn">
          <RefreshCw className="h-4 w-4 mr-1" /> Refresh
        </Button>
      </div>

      {/* Audit posture */}
      <Card data-testid="rbac-audit-card">
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-slate-500" /> Current RBAC Posture
          </CardTitle>
          <CardDescription>Snapshot of the tenant's admin-capability assignments.</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-slate-500">Loading…</p>
          ) : audit ? (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Stat icon={<Users className="h-5 w-5 text-blue-500" />} label="Total users" value={audit.total_users} testid="stat-total" />
              <Stat icon={<Crown className="h-5 w-5 text-amber-500" />} label="Legacy-role admins" value={audit.legacy_role_admins} testid="stat-legacy" />
              <Stat icon={<CheckCircle className="h-5 w-5 text-emerald-600" />} label="System Admin PS assigned" value={audit.system_admin_ps_assigned} testid="stat-ps-assigned" />
              <Stat icon={<AlertTriangle className="h-5 w-5 text-rose-500" />} label="Needs migration" value={audit.needs_migration} testid="stat-needs-migration" />
            </div>
          ) : (
            <p className="text-sm text-rose-600">Failed to load audit.</p>
          )}
        </CardContent>
      </Card>

      {/* Migration action */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <RefreshCw className="h-5 w-5 text-indigo-500" /> Run Migration
          </CardTitle>
          <CardDescription>
            Assigns <code>permset_system_administrator</code> to every legacy-admin user.
            Idempotent — re-running is safe. Does NOT remove legacy role_ids (backward compat).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Button onClick={runMigration} disabled={running} data-testid="rbac-run-migration-btn">
            {running ? 'Running…' : 'Run RBAC R1 Migration'}
          </Button>

          {result && (
            <div className="border rounded-md p-4 bg-slate-50 text-sm space-y-2" data-testid="rbac-migration-result">
              <div className="flex items-center gap-2">
                <CheckCircle className="h-4 w-4 text-emerald-600" />
                <span className="font-medium">
                  Migration complete — {result.newly_migrated} newly migrated,
                  {' '}{result.already_assigned} already assigned.
                </span>
              </div>
              {result.migrated_users?.length > 0 && (
                <div className="ml-6 text-xs text-slate-700">
                  Newly migrated: {result.migrated_users.map(u => u.email).join(', ')}
                </div>
              )}
              <div className="ml-6 text-xs text-slate-500">
                Phase: {result.migration_phase} · Completed: {result.completed_at}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Education panel */}
      <Card className="border-dashed">
        <CardHeader>
          <CardTitle className="text-base text-slate-700">Why this matters</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-slate-600 space-y-2">
          <p>
            Before R1, admin capability was inferred from <code>role_id == "system_administrator"</code>,
            which conflated hierarchy (records) with capability (setup). After R1:
          </p>
          <ul className="list-disc ml-5 space-y-1">
            <li><strong>Roles</strong> control record visibility (Salesforce role hierarchy).</li>
            <li><strong>Permission Sets</strong> control capability — the new
              <Badge className="mx-1 bg-amber-100 text-amber-800">SystemAdministrator</Badge>
              PS is the source-of-truth for setup access.</li>
            <li>Legacy <code>role_id</code> still grants admin (backward compat). Migration adds the PS so future grants/revokes can use the canonical mechanism.</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}

function Stat({ icon, label, value, testid }) {
  return (
    <div className="border rounded-md p-3 flex items-center gap-3" data-testid={testid}>
      {icon}
      <div>
        <div className="text-2xl font-semibold">{value ?? '–'}</div>
        <div className="text-xs text-slate-500">{label}</div>
      </div>
    </div>
  );
}
