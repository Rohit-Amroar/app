/**
 * AppLauncher — renders launcher items from `/api/runtime/shell`.
 *
 * Purely presentational; does not mutate any data. Falls back to an empty
 * state if the shell is unavailable.
 */
import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  LayoutGrid,
  FileText,
  CheckSquare,
  Link2,
  Bot,
  Calendar,
  ListChecks,
  FormInput,
  Workflow,
  FolderOpen,
  Database,
  Settings,
  PieChart,
  ClipboardList,
  Download,
  Upload,
  Mail,
} from 'lucide-react';
import { Card } from '../../components/ui/card';
import { useShell } from '../contexts/ShellContext';

const ICON_MAP = {
  LayoutGrid,
  FileText,
  CheckSquare,
  Link2,
  Bot,
  Calendar,
  ListChecks,
  FormInput,
  Workflow,
  FolderOpen,
  Database,
  Settings,
  PieChart,
  ClipboardList,
  Download,
  Upload,
  Mail,
};

const AppLauncher = ({ className = '' }) => {
  const navigate = useNavigate();
  const { launcherItems, loading, accessPending } = useShell();

  if (loading && !launcherItems.length) {
    return (
      <div className={className} data-testid="app-launcher-loading">
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="h-28 rounded-xl bg-slate-100 animate-pulse"
            />
          ))}
        </div>
      </div>
    );
  }

  if (accessPending || !launcherItems.length) {
    return (
      <div className={className} data-testid="app-launcher-empty">
        <Card className="p-8 text-center text-sm text-slate-500">
          No apps are enabled for your account yet. Contact your administrator.
        </Card>
      </div>
    );
  }

  return (
    <div className={className} data-testid="app-launcher">
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {launcherItems.map((app) => {
          const Icon = ICON_MAP[app.icon] || LayoutGrid;
          return (
            <button
              key={app.app_code}
              data-testid={`app-launcher-item-${app.app_code}`}
              onClick={() => navigate(app.route || app.legacy_route || '/setup')}
              className="group flex flex-col items-start gap-3 p-5 bg-white border border-slate-200 rounded-xl hover:border-indigo-300 hover:shadow-md transition-all text-left"
            >
              <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white">
                <Icon className="w-5 h-5" />
              </div>
              <div>
                <div className="font-semibold text-slate-900 text-sm">
                  {app.label}
                </div>
                <div className="text-xs text-slate-500 mt-0.5 capitalize">
                  {app.category?.replace(/_/g, ' ')}
                </div>
              </div>
              {app.is_default_app && (
                <span className="absolute top-3 right-3 text-[10px] font-medium text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">
                  Default
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default AppLauncher;
