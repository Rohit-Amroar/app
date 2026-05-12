/**
 * GlobalHeader — Round 2 / Batch B (Apr 29 2026)
 *
 * Persistent top bar with:
 *   • App Launcher popover (replaces the legacy full-page grid for navigation)
 *   • Current user chip
 *   • Pinned apps quick-access strip
 *
 * Mounted globally inside AuthenticatedShell. The popover variant of
 * AppLauncher reuses the canonical /api/runtime/shell payload — same
 * source of truth, no duplicate fetch.
 *
 * Backwards-compat: when the shell payload isn't loaded yet (legacy or
 * pre-auth pages), the header collapses to a minimal logo-only mode.
 */

import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Grid3x3, ChevronDown, LayoutGrid, FileText, CheckSquare, Link2, Bot,
  Calendar, ListChecks, FormInput, Workflow, FolderOpen, Database, Settings,
  PieChart, ClipboardList, Download, Upload, Mail, Pin, Star, Sparkles,
  Zap, BookOpen, Cog, Users as UsersIcon,
} from 'lucide-react';
import { useShell } from '../contexts/ShellContext';
import { filterLauncherItems } from '../constants/launcherFilter';
import useIsSystemAdmin from '../../hooks/useIsSystemAdmin';

const ICON_MAP = {
  LayoutGrid, FileText, CheckSquare, Link2, Bot, Calendar, ListChecks,
  FormInput, Workflow, FolderOpen, Database, Settings, PieChart,
  ClipboardList, Download, Upload, Mail, Sparkles, Zap, BookOpen, Cog,
};

const resolveIcon = (name) => ICON_MAP[name] || LayoutGrid;

/** Minimal app tile used inside the popover. */
const PopoverAppTile = ({ app, onSelect, isCurrent }) => {
  const Icon = resolveIcon(app.icon);
  return (
    <button
      data-testid={`global-launcher-tile-${app.app_code}`}
      onClick={() => onSelect(app)}
      className={`group relative w-full flex items-start gap-3 p-3 rounded-lg border text-left transition ${
        isCurrent
          ? 'border-indigo-300 bg-indigo-50/60'
          : 'border-transparent hover:border-slate-200 hover:bg-slate-50'
      }`}
    >
      <div className="relative shrink-0 w-9 h-9 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white">
        <Icon className="w-4.5 h-4.5" />
        {app.is_pinned && (
          <Pin
            className="absolute -top-1 -right-1 w-3 h-3 text-amber-500 fill-amber-400"
            data-testid={`global-launcher-pin-${app.app_code}`}
          />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="text-sm font-semibold text-slate-900 truncate flex items-center gap-1.5">
          {app.label}
          {(app.label_overridden || app.icon_overridden) && (
            <Sparkles className="w-3 h-3 text-violet-500" title="Customised" />
          )}
        </div>
        <div className="text-[11px] text-slate-500 capitalize truncate">
          {app.category?.replace(/_/g, ' ') || 'app'}
        </div>
      </div>
      {app.is_default_app && (
        <Star className="w-3 h-3 text-emerald-600 fill-emerald-400 shrink-0" />
      )}
    </button>
  );
};

const GlobalHeader = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { launcherItems: rawLauncherItems = [], loading, currentUser, defaultLandingApp } = useShell();
  // Phase R1 (Feb 2026): hide setup-class UI for non-admin business users.
  // Backend authorization still enforces — this is the UX completion of
  // the Salesforce-style hierarchy/capability separation.
  const { isSystemAdmin } = useIsSystemAdmin();
  // Phase 1 cleanup (May 4 2026): hide setup utilities + builders from the
  // app launcher. Source: platform/constants/launcherFilter.js — frontend
  // cosmetic only; access control and routes are unchanged.
  const launcherItems = useMemo(() => filterLauncherItems(rawLauncherItems), [rawLauncherItems]);
  const [open, setOpen] = useState(false);
  const popRef = useRef(null);

  // Close popover on outside click + ESC.
  useEffect(() => {
    if (!open) return;
    const onDown = (e) => {
      if (popRef.current && !popRef.current.contains(e.target)) setOpen(false);
    };
    const onEsc = (e) => { if (e.key === 'Escape') setOpen(false); };
    window.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onEsc);
    return () => {
      window.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onEsc);
    };
  }, [open]);

  const pinned = useMemo(
    () => launcherItems.filter(a => a.is_pinned).slice(0, 5),
    [launcherItems]
  );

  const currentApp = useMemo(() => {
    // Naive match by route prefix or legacy_route prefix.
    const path = location.pathname;
    return launcherItems.find(a => {
      const r = a.route || a.legacy_route;
      return r && path.startsWith(r);
    });
  }, [launcherItems, location.pathname]);

  const onSelect = (app) => {
    setOpen(false);
    navigate(app.route || app.legacy_route || '/setup');
  };

  // Phase 1 cleanup (May 4 2026) — top thin header strip is now hidden
  // platform-wide. The CRM ConsoleHeader and the Setup page each have
  // their own brand row + navigation, so this strip was a duplicate.
  // Returning `null` removes the element entirely (no gap left).
  // To re-enable it on a specific route in the future, replace the
  // `return null;` below with a path-based `if (...) return null;`.
  return null;
  // eslint-disable-next-line no-unreachable
  if (
    location.pathname === '/'
    || location.pathname.startsWith('/sign/')
    || location.pathname.startsWith('/p/')
    || location.pathname.startsWith('/access-pending')
    || location.pathname === '/crm-platform'
    || location.pathname.startsWith('/crm-platform/')
  ) {
    return null;
  }

  return (
    <header
      data-testid="global-header"
      className="sticky top-0 z-40 h-12 bg-white/85 backdrop-blur-md border-b border-slate-200 flex items-center px-4 gap-3"
    >
      {/* App launcher trigger — Phase 1 cleanup: collapsed to grid-icon-only.
          The "Apps ▼" dropdown text was removed because the CRM Sales Console
          (and other apps) already expose their own current-app label, making
          the global "Apps" dropdown a duplicate header. The launcher itself
          is preserved — clicking the grid icon still opens the popover. */}
      <div className="relative" ref={popRef}>
        <button
          data-testid="global-header-launcher-trigger"
          onClick={() => setOpen(o => !o)}
          title="App Launcher"
          aria-label="App Launcher"
          className="flex items-center justify-center w-8 h-8 rounded-md hover:bg-slate-100 text-slate-700 hover:text-slate-900 transition"
        >
          <Grid3x3 className="w-4 h-4" />
        </button>

        {open && (
          <div
            data-testid="global-header-launcher-popover"
            className="absolute left-0 top-full mt-1.5 w-[420px] max-h-[70vh] overflow-y-auto bg-white border border-slate-200 rounded-xl shadow-2xl p-3"
          >
            <div className="flex items-center justify-between px-2 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Your Apps
              </span>
              {isSystemAdmin && (
                <Link
                  to="/setup/app-manager"
                  onClick={() => setOpen(false)}
                  className="text-[11px] text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1"
                  data-testid="global-header-manage-link"
                >
                  <Cog className="w-3 h-3" /> Manage
                </Link>
              )}
            </div>
            {loading && launcherItems.length === 0 ? (
              <div className="grid grid-cols-2 gap-1.5">
                {Array.from({ length: 6 }).map((_, i) => (
                  <div key={i} className="h-14 rounded-lg bg-slate-100 animate-pulse" />
                ))}
              </div>
            ) : launcherItems.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                No apps enabled. Contact your administrator.
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-1.5">
                {launcherItems.map(app => (
                  <PopoverAppTile
                    key={app.app_code}
                    app={app}
                    onSelect={onSelect}
                    isCurrent={currentApp?.app_code === app.app_code}
                  />
                ))}
              </div>
            )}
            {defaultLandingApp && (
              <div className="mt-3 pt-2 border-t border-slate-100 text-[11px] text-slate-500 flex items-center gap-1.5 px-2">
                <Star className="w-3 h-3 text-emerald-600" />
                Default landing: <span className="font-semibold text-slate-700">{defaultLandingApp.app_code}</span>
                <span className="text-[10px] text-slate-400">({defaultLandingApp.source})</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Current app indicator */}
      {currentApp && (
        <>
          <div className="h-5 w-px bg-slate-200" />
          <div className="flex items-center gap-2 text-sm font-medium text-slate-700" data-testid="global-header-current-app">
            {React.createElement(resolveIcon(currentApp.icon), { className: 'w-4 h-4 text-indigo-600' })}
            {currentApp.label}
          </div>
        </>
      )}

      {/* Pinned strip (desktop only) */}
      {pinned.length > 0 && (
        <div className="hidden md:flex items-center gap-1 ml-2" data-testid="global-header-pinned-strip">
          {pinned.map(app => {
            const Icon = resolveIcon(app.icon);
            const active = currentApp?.app_code === app.app_code;
            return (
              <button
                key={app.app_code}
                data-testid={`global-header-pinned-${app.app_code}`}
                onClick={() => onSelect(app)}
                title={app.label}
                className={`p-1.5 rounded-md transition ${
                  active
                    ? 'bg-indigo-100 text-indigo-700'
                    : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'
                }`}
              >
                <Icon className="w-4 h-4" />
              </button>
            );
          })}
        </div>
      )}

      {/* Right side */}
      <div className="ml-auto flex items-center gap-3">
        {currentUser?.email && (
          <div className="hidden sm:flex items-center gap-2 text-xs text-slate-600" data-testid="global-header-user-chip">
            <div className="w-6 h-6 rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-white flex items-center justify-center text-[10px] font-semibold">
              {(currentUser.first_name || currentUser.email).charAt(0).toUpperCase()}
            </div>
            <span className="font-medium text-slate-800 truncate max-w-[160px]">
              {currentUser.first_name || currentUser.email}
            </span>
          </div>
        )}
      </div>
    </header>
  );
};

export default GlobalHeader;
