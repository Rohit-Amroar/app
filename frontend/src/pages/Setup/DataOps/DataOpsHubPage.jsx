/**
 * DataOpsHubPage — Round 2 / Batch D (May 1 2026)
 *
 * Unified entry point for Import / Export / Jobs. Replaces the bare
 * /setup/import-builder and /setup/export-builder split with a single
 * landing that summarises recent activity and routes users to the
 * existing wizards.
 *
 * Backend reads:
 *   GET /api/data-operations/jobs?limit=10
 *   (Falls back to empty if endpoint unavailable.)
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Upload, Download, Briefcase, RefreshCw, Loader2, ChevronLeft,
  ArrowRight, Clock, CheckCircle2, AlertCircle, Layers,
} from 'lucide-react';
import { Card } from '../../../components/ui/card';
import { Button } from '../../../components/ui/button';
import { Badge } from '../../../components/ui/badge';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const apiFetch = async (path) => {
  const token = localStorage.getItem('token') || localStorage.getItem('access_token');
  const res = await fetch(`${BACKEND_URL}${path}`, {
    headers: { Authorization: token ? `Bearer ${token}` : '' },
  });
  if (!res.ok) throw new Error(`${res.status}`);
  return res.json();
};

const STATUS_META = {
  completed: { label: 'Completed', icon: CheckCircle2, cls: 'text-emerald-600 bg-emerald-50 border-emerald-200' },
  succeeded: { label: 'Completed', icon: CheckCircle2, cls: 'text-emerald-600 bg-emerald-50 border-emerald-200' },
  running:   { label: 'Running',   icon: Loader2,      cls: 'text-blue-600 bg-blue-50 border-blue-200' },
  pending:   { label: 'Pending',   icon: Clock,        cls: 'text-slate-600 bg-slate-50 border-slate-200' },
  queued:    { label: 'Queued',    icon: Clock,        cls: 'text-slate-600 bg-slate-50 border-slate-200' },
  failed:    { label: 'Failed',    icon: AlertCircle,  cls: 'text-rose-600 bg-rose-50 border-rose-200' },
  error:     { label: 'Failed',    icon: AlertCircle,  cls: 'text-rose-600 bg-rose-50 border-rose-200' },
};

const formatRelative = (iso) => {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    const diffMs = Date.now() - d.getTime();
    const mins = Math.floor(diffMs / 60000);
    if (mins < 1) return 'just now';
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    if (days < 7) return `${days}d ago`;
    return d.toLocaleDateString();
  } catch { return iso; }
};

const ActionTile = ({ icon: Icon, title, description, to, accentBg, accentText, testid }) => (
  <Link to={to} data-testid={testid} className="group">
    <Card className="p-6 border border-slate-200 hover:border-slate-300 hover:shadow-md transition-all h-full">
      <div className="flex items-start gap-4">
        <div className={`shrink-0 w-12 h-12 rounded-xl flex items-center justify-center ${accentBg} ${accentText}`}>
          <Icon className="h-6 w-6" />
        </div>
        <div className="flex-1">
          <h3 className="font-semibold text-slate-900">{title}</h3>
          <p className="text-sm text-slate-500 mt-1">{description}</p>
          <div className="flex items-center gap-1 mt-3 text-sm font-medium text-slate-700 group-hover:text-indigo-600 transition-colors">
            Open <ArrowRight className="h-4 w-4 ml-0.5 group-hover:translate-x-0.5 transition-transform" />
          </div>
        </div>
      </div>
    </Card>
  </Link>
);

const DataOpsHubPage = () => {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch('/api/data-operations/jobs?limit=10');
      setJobs(Array.isArray(data) ? data : (data?.jobs || []));
    } catch {
      setJobs([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const summary = {
    total: jobs.length,
    completed: jobs.filter((j) => ['completed', 'succeeded'].includes((j.status || '').toLowerCase())).length,
    failed:    jobs.filter((j) => ['failed', 'error'].includes((j.status || '').toLowerCase())).length,
    running:   jobs.filter((j) => ['running', 'pending', 'queued'].includes((j.status || '').toLowerCase())).length,
  };

  return (
    <div className="min-h-screen bg-slate-50" data-testid="data-ops-hub-page">
      <div className="max-w-6xl mx-auto px-6 py-8">
        <div className="flex items-center justify-between mb-6">
          <div>
            <Link to="/setup" className="inline-flex items-center text-xs text-slate-500 hover:text-indigo-600 mb-2" data-testid="data-ops-back-link">
              <ChevronLeft className="h-3.5 w-3.5 mr-1" /> Back to Setup
            </Link>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2" data-testid="data-ops-hub-title">
              <Layers className="h-6 w-6 text-indigo-600" /> Data Operations
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Import, export, and manage data movement jobs in one place.
            </p>
          </div>
          <Button variant="outline" size="sm" onClick={refresh} disabled={loading} data-testid="data-ops-refresh-btn">
            <RefreshCw className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </Button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8" data-testid="data-ops-actions">
          <ActionTile
            icon={Upload} title="Import Data"
            description="Upload CSVs, map columns to fields, run validation, and stage records."
            to="/setup/import-builder"
            accentBg="bg-emerald-50" accentText="text-emerald-600"
            testid="data-ops-action-import"
          />
          <ActionTile
            icon={Download} title="Export Data"
            description="Build a query, choose fields, and export records to CSV/Excel."
            to="/setup/export-builder"
            accentBg="bg-blue-50" accentText="text-blue-600"
            testid="data-ops-action-export"
          />
          <ActionTile
            icon={Briefcase} title="All Jobs"
            description="View every running, completed, and failed import/export job."
            to="/setup/jobs"
            accentBg="bg-violet-50" accentText="text-violet-600"
            testid="data-ops-action-jobs"
          />
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6" data-testid="data-ops-summary">
          <Card className="p-4 border border-slate-200">
            <div className="text-[11px] uppercase tracking-wide text-slate-500 font-medium">Recent</div>
            <div className="text-2xl font-bold text-slate-900 mt-0.5">{summary.total}</div>
          </Card>
          <Card className="p-4 border border-slate-200">
            <div className="text-[11px] uppercase tracking-wide text-emerald-600 font-medium">Completed</div>
            <div className="text-2xl font-bold text-slate-900 mt-0.5">{summary.completed}</div>
          </Card>
          <Card className="p-4 border border-slate-200">
            <div className="text-[11px] uppercase tracking-wide text-blue-600 font-medium">Running</div>
            <div className="text-2xl font-bold text-slate-900 mt-0.5">{summary.running}</div>
          </Card>
          <Card className="p-4 border border-slate-200">
            <div className="text-[11px] uppercase tracking-wide text-rose-600 font-medium">Failed</div>
            <div className="text-2xl font-bold text-slate-900 mt-0.5">{summary.failed}</div>
          </Card>
        </div>

        <Card className="border border-slate-200" data-testid="data-ops-recent-jobs">
          <div className="flex items-center justify-between px-5 py-3 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-700 uppercase tracking-wide">Recent jobs</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate('/setup/jobs')} className="text-xs text-slate-600 hover:text-indigo-600">
              View all <ArrowRight className="h-3.5 w-3.5 ml-1" />
            </Button>
          </div>
          {loading ? (
            <div className="p-8 flex items-center justify-center text-slate-500">
              <Loader2 className="h-4 w-4 mr-2 animate-spin" /> Loading…
            </div>
          ) : jobs.length === 0 ? (
            <div className="p-12 text-center text-slate-500" data-testid="data-ops-jobs-empty">
              <Briefcase className="h-8 w-8 mx-auto mb-2 text-slate-300" />
              <p>No jobs yet — start with an import or export above.</p>
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="text-left px-5 py-2.5">Type</th>
                  <th className="text-left px-5 py-2.5">Object</th>
                  <th className="text-left px-5 py-2.5">Status</th>
                  <th className="text-left px-5 py-2.5">Records</th>
                  <th className="text-left px-5 py-2.5">When</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => {
                  const meta = STATUS_META[(j.status || '').toLowerCase()] || STATUS_META.pending;
                  const StatusIcon = meta.icon;
                  return (
                    <tr key={j.id || j.job_id} className="border-t border-slate-100 hover:bg-slate-50/50" data-testid={`data-ops-job-row-${j.id || j.job_id}`}>
                      <td className="px-5 py-3 capitalize">{j.job_type || j.type || '—'}</td>
                      <td className="px-5 py-3 font-medium text-slate-700">{j.object_name || j.target_object || '—'}</td>
                      <td className="px-5 py-3">
                        <Badge variant="outline" className={`${meta.cls} text-[11px]`}>
                          <StatusIcon className={`h-3 w-3 mr-1 ${(j.status || '').toLowerCase() === 'running' ? 'animate-spin' : ''}`} />
                          {meta.label}
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-slate-600">{j.records_processed ?? j.total_records ?? '—'}</td>
                      <td className="px-5 py-3 text-slate-500">{formatRelative(j.created_at || j.started_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </div>
  );
};

export default DataOpsHubPage;
