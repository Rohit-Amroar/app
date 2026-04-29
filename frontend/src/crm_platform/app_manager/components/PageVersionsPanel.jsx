/**
 * PageVersionsPanel — Round 2 / Batch D (May 1 2026)
 *
 * Lists historical snapshots for a Sales Console page and lets the user
 * snapshot the current state, restore any prior version, or delete one.
 *
 * Backend contract:
 *   POST    /api/app-manager/pages/{page_id}/versions               body {comment?}
 *   GET     /api/app-manager/pages/{page_id}/versions
 *   GET     /api/app-manager/pages/{page_id}/versions/{version_id}
 *   POST    /api/app-manager/pages/{page_id}/versions/{version_id}/restore
 *   DELETE  /api/app-manager/pages/{page_id}/versions/{version_id}
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  History, Save, RotateCcw, Trash2, Loader2, Sparkles, Clock, X,
  AlertTriangle,
} from 'lucide-react';
import { Card } from '../../../components/ui/card';
import { Button } from '../../../components/ui/button';
import { Input } from '../../../components/ui/input';
import { Badge } from '../../../components/ui/badge';
import { toast } from 'sonner';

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

const PageVersionsPanel = ({ pageId, onPageRestored }) => {
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [snapshotting, setSnapshotting] = useState(false);
  const [comment, setComment] = useState('');
  const [restoreConfirm, setRestoreConfirm] = useState(null);
  const [busyVersionId, setBusyVersionId] = useState(null);

  const refresh = useCallback(async () => {
    if (!pageId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/app-manager/pages/${pageId}/versions`);
      setVersions(Array.isArray(data) ? data : []);
    } catch (err) { toast.error(`Load failed: ${err.message}`); }
    finally { setLoading(false); }
  }, [pageId]);

  useEffect(() => { refresh(); }, [refresh]);

  const snapshot = async () => {
    setSnapshotting(true);
    try {
      const created = await apiFetch(`/api/app-manager/pages/${pageId}/versions`, {
        method: 'POST',
        body: JSON.stringify({ comment: comment.trim() || null }),
      });
      setVersions((vs) => [{ ...created, snapshot: undefined, components: undefined, layout: undefined }, ...vs]);
      setComment('');
      toast.success(`Version ${created.version_number} saved`);
    } catch (err) { toast.error(`Snapshot failed: ${err.message}`); }
    finally { setSnapshotting(false); }
  };

  const doRestore = async (version) => {
    setBusyVersionId(version.id);
    try {
      const result = await apiFetch(
        `/api/app-manager/pages/${pageId}/versions/${version.id}/restore`,
        { method: 'POST' },
      );
      toast.success(`Restored to v${version.version_number}`);
      setRestoreConfirm(null);
      await refresh();
      if (onPageRestored) onPageRestored(result.page);
    } catch (err) { toast.error(`Restore failed: ${err.message}`); }
    finally { setBusyVersionId(null); }
  };

  const doDelete = async (version) => {
    if (!window.confirm(`Delete version ${version.version_number}? This cannot be undone.`)) return;
    setBusyVersionId(version.id);
    try {
      await apiFetch(
        `/api/app-manager/pages/${pageId}/versions/${version.id}`,
        { method: 'DELETE' },
      );
      setVersions((vs) => vs.filter((v) => v.id !== version.id));
      toast.success('Version deleted');
    } catch (err) { toast.error(`Delete failed: ${err.message}`); }
    finally { setBusyVersionId(null); }
  };

  const stats = useMemo(() => {
    if (!versions.length) return null;
    const auto = versions.filter((v) => v.is_auto).length;
    return { total: versions.length, manual: versions.length - auto, auto };
  }, [versions]);

  return (
    <div data-testid="page-versions-panel" className="space-y-5">
      <Card className="p-5 border border-slate-200">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-lg bg-violet-50 text-violet-600">
            <Save className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <h3 className="font-semibold text-slate-900">Snapshot current page</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Saves the current layout, components and metadata as a new version. You can restore any prior version below.
            </p>
            <div className="flex gap-2 mt-3">
              <Input
                placeholder="Optional note (e.g. 'Pre-Q3 layout refresh')"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                maxLength={500}
                data-testid="version-snapshot-comment"
              />
              <Button
                onClick={snapshot} disabled={snapshotting}
                data-testid="version-snapshot-btn"
              >
                {snapshotting ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Save className="h-4 w-4 mr-1" />}
                Snapshot
              </Button>
            </div>
          </div>
        </div>
      </Card>

      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-slate-500" />
          <h3 className="text-sm font-semibold text-slate-700 uppercase tracking-wide">Version history</h3>
          {stats && (
            <Badge variant="outline" className="text-[11px] bg-slate-50">
              {stats.total} {stats.total === 1 ? 'version' : 'versions'}
            </Badge>
          )}
        </div>
      </div>

      {loading ? (
        <div className="flex items-center text-slate-500 py-10 justify-center">
          <Loader2 className="h-5 w-5 mr-2 animate-spin" /> Loading…
        </div>
      ) : versions.length === 0 ? (
        <Card className="p-12 text-center text-slate-500" data-testid="page-versions-empty">
          <Clock className="h-10 w-10 mx-auto mb-3 text-slate-300" />
          <p className="font-medium text-slate-700">No versions yet</p>
          <p className="text-xs mt-1">Take a snapshot to lock in the current state.</p>
        </Card>
      ) : (
        <div className="space-y-2" data-testid="page-versions-list">
          {versions.map((v) => (
            <Card
              key={v.id}
              className={`p-4 border transition-colors ${
                v.is_auto ? 'border-amber-200 bg-amber-50/30' : 'border-slate-200 hover:border-slate-300'
              }`}
              data-testid={`page-version-row-${v.version_number}`}
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3 min-w-0 flex-1">
                  <div className="shrink-0 w-10 h-10 rounded-lg bg-violet-50 text-violet-700 flex items-center justify-center font-semibold text-sm">
                    v{v.version_number}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-medium text-slate-900 text-sm truncate">{v.name || `Version ${v.version_number}`}</span>
                      {v.is_auto && (
                        <Badge variant="outline" className="bg-amber-50 text-amber-700 border-amber-200 text-[11px]">
                          <Sparkles className="h-3 w-3 mr-1" /> auto
                        </Badge>
                      )}
                    </div>
                    {v.comment && (
                      <p className="text-xs text-slate-600 mt-1 italic">“{v.comment}”</p>
                    )}
                    <p className="text-[11px] text-slate-500 mt-1.5">
                      {formatRelative(v.created_at)}
                      {v.created_by_email && ` · ${v.created_by_email}`}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <Button
                    variant="ghost" size="sm"
                    onClick={() => setRestoreConfirm(v)}
                    disabled={busyVersionId === v.id}
                    data-testid={`page-version-restore-${v.version_number}`}
                    className="text-slate-700 hover:text-violet-700"
                  >
                    {busyVersionId === v.id
                      ? <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />
                      : <RotateCcw className="h-3.5 w-3.5 mr-1" />}
                    Restore
                  </Button>
                  <Button
                    variant="ghost" size="sm"
                    onClick={() => doDelete(v)}
                    disabled={busyVersionId === v.id}
                    data-testid={`page-version-delete-${v.version_number}`}
                    className="text-slate-500 hover:text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {restoreConfirm && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4" data-testid="version-restore-modal">
          <Card className="w-full max-w-md p-6">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-start gap-3">
                <div className="p-2 rounded-lg bg-amber-50 text-amber-600">
                  <AlertTriangle className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900">Restore v{restoreConfirm.version_number}?</h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Your current layout will be auto-snapshotted first so you can always undo.
                  </p>
                </div>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setRestoreConfirm(null)}>
                <X className="h-4 w-4" />
              </Button>
            </div>
            <div className="flex justify-end gap-2 mt-5">
              <Button
                variant="outline" size="sm"
                onClick={() => setRestoreConfirm(null)}
                disabled={busyVersionId === restoreConfirm.id}
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={() => doRestore(restoreConfirm)}
                disabled={busyVersionId === restoreConfirm.id}
                data-testid="version-restore-confirm"
              >
                {busyVersionId === restoreConfirm.id
                  ? <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                  : <RotateCcw className="h-4 w-4 mr-1" />}
                Restore
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};

export default PageVersionsPanel;
