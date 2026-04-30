/**
 * AppManagerPage — Round 2 / Batch B (Apr 29 2026)
 *
 * Per-user customisation of the app launcher. Admins (with system.manage_apps
 * — gated in a future round) will additionally see tenant-level controls,
 * but Batch B is strictly self-service: every signed-in user can:
 *   • Pick a default landing app
 *   • Pin / unpin apps
 *   • Override label & icon per app
 *
 * Backend contract:
 *   GET    /api/runtime/shell                          (already-fetched via ShellContext)
 *   PUT    /api/platform/me/app-preferences/default    body {app_code|null}
 *   PUT    /api/platform/me/app-preferences/{code}     body {label_override?, icon_override?, is_pinned?, sort_order?}
 *   DELETE /api/platform/me/app-preferences/{code}     (reset overrides for that app)
 *
 * Coexists with the legacy `/setup/app-manager` page if any — uses a unique
 * route at /setup/app-manager (this is the new canonical surface).
 */

import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Loader2, Pin, Star, Sparkles, RotateCcw, Save, X, ShieldCheck,
  LayoutGrid, FileText, CheckSquare, Link2, Bot, Calendar, ListChecks,
  FormInput, Workflow, FolderOpen, Database, Settings, PieChart,
  ClipboardList, Download, Upload, Mail, Zap, BookOpen, Cog, FolderCog,
} from 'lucide-react';
import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { toast } from '../../components/ui/sonner';
import { useShell } from '../contexts/ShellContext';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const ICON_OPTIONS = [
  'LayoutGrid', 'FileText', 'CheckSquare', 'Link2', 'Bot', 'Calendar',
  'ListChecks', 'FormInput', 'Workflow', 'FolderOpen', 'Database',
  'Settings', 'PieChart', 'ClipboardList', 'Download', 'Upload', 'Mail',
  'Zap', 'BookOpen', 'Cog', 'Sparkles',
];

const ICON_MAP = {
  LayoutGrid, FileText, CheckSquare, Link2, Bot, Calendar, ListChecks,
  FormInput, Workflow, FolderOpen, Database, Settings, PieChart,
  ClipboardList, Download, Upload, Mail, Sparkles, Zap, BookOpen, Cog,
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
  const text = await res.text();
  let body;
  try { body = text ? JSON.parse(text) : null; } catch { body = text; }
  if (!res.ok) {
    const e = new Error(body?.detail || `HTTP ${res.status}`);
    e.status = res.status;
    throw e;
  }
  return body;
};

const CustomizeDrawer = ({ app, onClose, onSaved }) => {
  const [label, setLabel] = useState(app.label_overridden ? app.label : '');
  const [icon, setIcon] = useState(app.icon_overridden ? app.icon : '');
  const [busy, setBusy] = useState(false);

  const PreviewIcon = ICON_MAP[icon || app.icon] || LayoutGrid;

  const save = async () => {
    setBusy(true);
    try {
      const payload = {};
      payload.label_override = label.trim() || null;
      payload.icon_override = icon || null;
      // null values are not sent — we let backend treat unset as "leave unchanged".
      const cleaned = Object.fromEntries(Object.entries(payload).filter(([, v]) => v !== null));
      if (Object.keys(cleaned).length === 0) {
        toast.info('No changes to save.');
        setBusy(false);
        return;
      }
      await apiFetch(`/api/platform/me/app-preferences/${app.app_code}`, {
        method: 'PUT', body: JSON.stringify(cleaned),
      });
      toast.success(`Saved customisation for ${app.label}`);
      onSaved?.();
      onClose();
    } catch (e) {
      toast.error(`Save failed: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  const reset = async () => {
    setBusy(true);
    try {
      await apiFetch(`/api/platform/me/app-preferences/${app.app_code}`, { method: 'DELETE' });
      toast.success(`Reset overrides for ${app.app_code}`);
      onSaved?.();
      onClose();
    } catch (e) {
      toast.error(`Reset failed: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      data-testid="app-customize-drawer"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md h-full bg-white shadow-2xl border-l border-slate-200 flex flex-col"
        onClick={e => e.stopPropagation()}
      >
        <div className="px-6 py-4 border-b border-slate-100 flex items-start justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">Customise</div>
            <div className="text-base font-semibold text-slate-900">{app.label}</div>
            <code className="text-[11px] text-slate-500">{app.app_code}</code>
          </div>
          <button
            onClick={onClose}
            data-testid="app-customize-close"
            className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {/* Preview */}
          <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 flex items-center gap-3">
            <div className="w-12 h-12 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white">
              <PreviewIcon className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs text-slate-500">Preview</div>
              <div className="font-semibold text-slate-900">
                {label.trim() || app.label}
              </div>
            </div>
          </div>

          {/* Label override */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              Custom Label
            </label>
            <Input
              value={label}
              onChange={e => setLabel(e.target.value)}
              placeholder={app.label}
              maxLength={80}
              data-testid="app-customize-label"
            />
            <p className="mt-1 text-[11px] text-slate-500">
              Leave blank to use the default label.
            </p>
          </div>

          {/* Icon override */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
              Custom Icon
            </label>
            <div className="grid grid-cols-7 gap-1.5">
              <button
                onClick={() => setIcon('')}
                data-testid="app-customize-icon-default"
                className={`aspect-square flex items-center justify-center rounded-md border text-[10px] ${
                  !icon ? 'border-indigo-500 bg-indigo-50 text-indigo-700' : 'border-slate-200 text-slate-500 hover:bg-slate-50'
                }`}
                title="Default"
              >
                —
              </button>
              {ICON_OPTIONS.map(name => {
                const Icon = ICON_MAP[name];
                if (!Icon) return null;
                const active = icon === name;
                return (
                  <button
                    key={name}
                    onClick={() => setIcon(name)}
                    title={name}
                    data-testid={`app-customize-icon-${name}`}
                    className={`aspect-square flex items-center justify-center rounded-md border ${
                      active
                        ? 'border-indigo-500 bg-indigo-50 text-indigo-700'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                  </button>
                );
              })}
            </div>
          </div>
        </div>
        <div className="px-6 py-4 border-t border-slate-100 flex items-center justify-between gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={reset}
            disabled={busy}
            data-testid="app-customize-reset"
            className="text-slate-500"
          >
            <RotateCcw className="w-3.5 h-3.5 mr-1" /> Reset
          </Button>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={onClose} disabled={busy}>
              Cancel
            </Button>
            <Button size="sm" onClick={save} disabled={busy} data-testid="app-customize-save">
              {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin mr-1" /> : <Save className="w-3.5 h-3.5 mr-1" />}
              Save
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

const AppManagerPage = () => {
  const { launcherItems = [], defaultLandingApp, refresh, loading } = useShell();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(null);
  const [drawerApp, setDrawerApp] = useState(null);

  // Round 2 / Batch B follow-up — map canonical `app_code` → editable `crm_apps.id`
  // so each card can navigate to the AppDetailPage (Pages / Navigation / Versions).
  // Apps without a matching `crm_apps` row show a disabled "Manage Pages" state.
  const [editableAppMap, setEditableAppMap] = useState({});
  const [editableAppsLoaded, setEditableAppsLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await apiFetch('/api/app-manager/apps');
        if (cancelled) return;
        const rows = res?.apps || res || [];
        const map = {};
        for (const a of rows) {
          if (a.api_name) map[a.api_name] = a.id;
        }
        setEditableAppMap(map);
      } catch {
        // Non-fatal: if the fetch fails we just render cards without the "Manage Pages" link.
      } finally {
        if (!cancelled) setEditableAppsLoaded(true);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const openBuilder = (app) => {
    const appId = editableAppMap[app.app_code];
    if (appId) {
      navigate(`/setup/app-manager/${appId}`);
      return;
    }
    toast.error(
      `${app.label} has no editable builder rows yet. Seed a default app for this tenant first.`
    );
  };

  const togglePin = async (app) => {
    setBusy(`pin:${app.app_code}`);
    try {
      await apiFetch(`/api/platform/me/app-preferences/${app.app_code}`, {
        method: 'PUT',
        body: JSON.stringify({ is_pinned: !app.is_pinned }),
      });
      toast.success(app.is_pinned ? `Unpinned ${app.label}` : `Pinned ${app.label}`);
      await refresh?.();
    } catch (e) {
      toast.error(`Pin failed: ${e.message}`);
    } finally {
      setBusy(null);
    }
  };

  const setAsDefault = async (app) => {
    setBusy(`default:${app.app_code}`);
    try {
      await apiFetch('/api/platform/me/app-preferences/default', {
        method: 'PUT',
        body: JSON.stringify({ app_code: app.app_code }),
      });
      toast.success(`${app.label} is now your default landing app`);
      await refresh?.();
    } catch (e) {
      toast.error(`Set default failed: ${e.message}`);
    } finally {
      setBusy(null);
    }
  };

  const clearDefault = async () => {
    setBusy('default:clear');
    try {
      await apiFetch('/api/platform/me/app-preferences/default', {
        method: 'PUT',
        body: JSON.stringify({ app_code: null }),
      });
      toast.success('Reverted to tenant default');
      await refresh?.();
    } catch (e) {
      toast.error(`Clear default failed: ${e.message}`);
    } finally {
      setBusy(null);
    }
  };

  const userDefault = defaultLandingApp?.source === 'user_preference'
    ? defaultLandingApp.app_code : null;

  return (
    <div className="max-w-6xl mx-auto px-6 py-8" data-testid="app-manager-page">
      <div className="flex items-center justify-between mb-6">
        <div>
          <div className="text-xs font-medium uppercase tracking-widest text-indigo-600 mb-1">Round 2 · Batch B</div>
          <h1 className="text-2xl font-bold text-slate-900">App Manager</h1>
          <p className="text-sm text-slate-500 mt-1">
            Customise your app experience — pick a default landing app, pin favourites, override labels and icons.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/setup/permission-manager"
            className="text-sm font-medium text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1"
            data-testid="link-permission-manager"
          >
            <ShieldCheck className="w-4 h-4" /> Permission Manager →
          </Link>
        </div>
      </div>

      {/* Default landing banner */}
      <Card
        data-testid="app-manager-default-banner"
        className="mb-6 p-4 border-emerald-200 bg-gradient-to-r from-emerald-50 to-white"
      >
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center">
              <Star className="w-4 h-4 fill-emerald-400" />
            </div>
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-700">Default Landing App</div>
              <div className="text-sm text-slate-900 font-medium">
                {defaultLandingApp ? (
                  <>
                    <span data-testid="app-manager-default-code">{defaultLandingApp.app_code}</span>
                    <span className="ml-2 text-xs text-slate-500">
                      ({defaultLandingApp.source === 'user_preference' ? 'your override' : 'tenant default'})
                    </span>
                  </>
                ) : 'Not set'}
              </div>
            </div>
          </div>
          {userDefault && (
            <Button
              variant="outline"
              size="sm"
              onClick={clearDefault}
              disabled={busy === 'default:clear'}
              data-testid="app-manager-clear-default"
            >
              {busy === 'default:clear' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : 'Revert to tenant default'}
            </Button>
          )}
        </div>
      </Card>

      {/* App grid */}
      {loading && launcherItems.length === 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-28 rounded-xl bg-slate-100 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {launcherItems.map(app => {
            const Icon = ICON_MAP[app.icon] || LayoutGrid;
            const isUserDefault = userDefault === app.app_code;
            return (
              <Card
                key={app.app_code}
                data-testid={`app-manager-row-${app.app_code}`}
                className="p-4 border-slate-200 hover:border-indigo-300 transition group"
              >
                <div className="flex items-start gap-3">
                  <div className="relative w-11 h-11 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white shrink-0">
                    <Icon className="w-5 h-5" />
                    {app.is_pinned && (
                      <Pin className="absolute -top-1 -right-1 w-3 h-3 text-amber-500 fill-amber-400" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900 text-sm truncate">{app.label}</span>
                      {(app.label_overridden || app.icon_overridden) && (
                        <Badge variant="outline" className="text-[10px] gap-0.5 border-violet-300 text-violet-700">
                          <Sparkles className="w-2.5 h-2.5" /> Custom
                        </Badge>
                      )}
                      {isUserDefault && (
                        <Badge className="text-[10px] gap-0.5 bg-emerald-600">
                          <Star className="w-2.5 h-2.5 fill-white" /> Default
                        </Badge>
                      )}
                    </div>
                    <div className="text-xs text-slate-500 capitalize mt-0.5">
                      {app.category?.replace(/_/g, ' ')} · <code className="text-slate-400">{app.app_code}</code>
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex items-center gap-2 flex-wrap">
                  <Button
                    size="sm"
                    variant={app.is_pinned ? 'default' : 'outline'}
                    onClick={() => togglePin(app)}
                    disabled={busy === `pin:${app.app_code}`}
                    data-testid={`app-manager-pin-${app.app_code}`}
                    className="text-xs"
                  >
                    {busy === `pin:${app.app_code}`
                      ? <Loader2 className="w-3 h-3 animate-spin" />
                      : <><Pin className="w-3 h-3 mr-1" /> {app.is_pinned ? 'Unpin' : 'Pin'}</>}
                  </Button>
                  <Button
                    size="sm"
                    variant={isUserDefault ? 'default' : 'outline'}
                    onClick={() => setAsDefault(app)}
                    disabled={busy === `default:${app.app_code}` || isUserDefault}
                    data-testid={`app-manager-default-${app.app_code}`}
                    className="text-xs"
                  >
                    {busy === `default:${app.app_code}`
                      ? <Loader2 className="w-3 h-3 animate-spin" />
                      : <><Star className="w-3 h-3 mr-1" /> {isUserDefault ? 'Default' : 'Set Default'}</>}
                  </Button>
                  {/* Round 2 / Batch B follow-up — Manage Pages opens the
                      AppDetailPage (Pages / Navigation / Versions tabs).
                      Disabled when the app has no editable crm_apps row. */}
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => openBuilder(app)}
                    disabled={!editableAppsLoaded || !editableAppMap[app.app_code]}
                    title={
                      !editableAppsLoaded
                        ? 'Loading…'
                        : editableAppMap[app.app_code]
                          ? 'Edit pages, navigation and versions'
                          : 'No editable builder rows for this app yet'
                    }
                    data-testid={`app-manager-manage-${app.app_code}`}
                    className="text-xs"
                  >
                    <FolderCog className="w-3 h-3 mr-1" /> Manage Pages
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setDrawerApp(app)}
                    data-testid={`app-manager-customize-${app.app_code}`}
                    className="text-xs ml-auto"
                  >
                    <Cog className="w-3 h-3 mr-1" /> Customise
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {drawerApp && (
        <CustomizeDrawer
          app={drawerApp}
          onClose={() => setDrawerApp(null)}
          onSaved={() => refresh?.()}
        />
      )}
    </div>
  );
};

export default AppManagerPage;
