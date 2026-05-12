/**
 * SocialManagerLayout
 * -------------------
 * Persistent shell for the Cluvik Social Manager module.
 *  - Left sidebar (collapsible groups)
 *  - Top bar (search, workspace switcher, quick compose, user)
 *  - Content slot rendered via <Outlet />
 *
 * Kept intentionally isolated from the rest of the CRM —
 * everything visual lives under /social-manager/* and depends on
 * the /api/social/* surface only.
 */
import React, { useState, useMemo } from 'react';
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Search, Plus, Bell, ChevronDown, ChevronRight, ArrowLeft,
  Sparkles, HelpCircle, Sun,
} from 'lucide-react';
import { NAV } from '../constants/navigation';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Avatar, AvatarFallback } from '../../components/ui/avatar';
import { Badge } from '../../components/ui/badge';

const SidebarItem = ({ item, depth = 0 }) => {
  const location = useLocation();
  const [open, setOpen] = useState(true);
  const Icon = item.icon;

  if (item.children) {
    const anyActive = item.children.some((c) => location.pathname === c.path || location.pathname.startsWith(c.path + '/'));
    return (
      <div className="mb-0.5">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm rounded-lg transition group ${
            anyActive
              ? 'text-slate-900 bg-slate-100/80'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
          data-testid={`social-nav-group-${item.key}`}
        >
          <Icon className="w-4 h-4 shrink-0" />
          <span className="flex-1 text-left font-medium">{item.label}</span>
          {open ? <ChevronDown className="w-3.5 h-3.5 text-slate-400" /> : <ChevronRight className="w-3.5 h-3.5 text-slate-400" />}
        </button>
        {open && (
          <div className="ml-3 pl-3 border-l border-slate-200 my-1 space-y-0.5">
            {item.children.map((c) => (
              <SidebarItem key={c.key} item={c} depth={depth + 1} />
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <NavLink
      to={item.path}
      end={item.path === '/social-manager'}
      data-testid={`social-nav-${item.key}`}
      className={({ isActive }) =>
        `flex items-center gap-2.5 px-3 py-2 text-sm rounded-lg transition relative ${
          isActive
            ? 'bg-gradient-to-r from-violet-50 to-indigo-50 text-violet-700 font-semibold shadow-sm ring-1 ring-violet-100'
            : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
        }`
      }
    >
      <Icon className="w-4 h-4 shrink-0" />
      <span className="flex-1 truncate">{item.label}</span>
      {item.badge && (
        <Badge variant="secondary" className="h-4 px-1.5 text-[10px] uppercase tracking-wide bg-violet-100 text-violet-700 border-violet-200">
          {item.badge}
        </Badge>
      )}
    </NavLink>
  );
};

const Sidebar = () => {
  const navigate = useNavigate();
  return (
    <aside className="hidden lg:flex w-64 shrink-0 flex-col bg-white border-r border-slate-200 h-screen sticky top-0" data-testid="social-sidebar">
      {/* Brand */}
      <div className="px-4 pt-4 pb-3 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-violet-600 via-fuchsia-500 to-rose-500 flex items-center justify-center text-white shadow-md">
            <Sparkles className="w-4.5 h-4.5" />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-900 tracking-tight">Cluvik Social</div>
            <div className="text-[11px] text-slate-500 -mt-0.5">Social Manager · v1.0</div>
          </div>
        </div>

        <button
          onClick={() => navigate('/')}
          className="mt-3 inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-violet-600 transition"
          data-testid="social-back-to-crm"
        >
          <ArrowLeft className="w-3 h-3" /> Back to CRM
        </button>
      </div>

      {/* Nav scrollable */}
      <div className="flex-1 overflow-y-auto px-2.5 py-3 space-y-0.5">
        {NAV.map((item) => (
          <SidebarItem key={item.key} item={item} />
        ))}
      </div>

      {/* Workspace footer */}
      <div className="px-3 py-3 border-t border-slate-100">
        <div className="flex items-center gap-2 px-2 py-2 rounded-lg hover:bg-slate-50 cursor-pointer transition" data-testid="social-workspace-pill">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-500 flex items-center justify-center text-white text-xs font-bold">CL</div>
          <div className="flex-1 min-w-0">
            <div className="text-xs font-semibold text-slate-900 truncate">Cluvik Workspace</div>
            <div className="text-[10px] text-slate-500">5 connections · Pro plan</div>
          </div>
          <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
        </div>
      </div>
    </aside>
  );
};

const TopBar = ({ onCompose }) => {
  return (
    <header className="sticky top-0 z-30 h-14 bg-white/90 backdrop-blur border-b border-slate-200 flex items-center gap-3 px-5">
      <div className="flex-1 max-w-xl relative">
        <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <Input
          placeholder="Search posts, campaigns, leads, comments…"
          className="pl-9 h-9 bg-slate-50 border-slate-200 focus-visible:ring-violet-300"
          data-testid="social-topbar-search"
        />
      </div>
      <div className="hidden md:flex items-center gap-1">
        <Button variant="ghost" size="sm" className="text-slate-500" data-testid="social-topbar-help">
          <HelpCircle className="w-4 h-4" />
        </Button>
        <Button variant="ghost" size="sm" className="text-slate-500" data-testid="social-topbar-theme">
          <Sun className="w-4 h-4" />
        </Button>
        <Button variant="ghost" size="sm" className="text-slate-500 relative" data-testid="social-topbar-notifications">
          <Bell className="w-4 h-4" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-rose-500 rounded-full ring-2 ring-white" />
        </Button>
      </div>
      <Button
        onClick={onCompose}
        size="sm"
        className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white shadow-sm"
        data-testid="social-topbar-compose"
      >
        <Plus className="w-4 h-4 mr-1.5" /> Compose
      </Button>
      <div className="flex items-center gap-2 pl-2 ml-1 border-l border-slate-200">
        <Avatar className="w-8 h-8 ring-2 ring-white">
          <AvatarFallback className="bg-gradient-to-br from-violet-500 to-fuchsia-500 text-white text-xs">CL</AvatarFallback>
        </Avatar>
      </div>
    </header>
  );
};

const SocialManagerLayout = () => {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen flex bg-slate-50">
      <Sidebar />
      <div className="flex-1 min-w-0 flex flex-col">
        <TopBar onCompose={() => navigate('/social-manager/studio')} />
        <main className="flex-1 overflow-y-auto" data-testid="social-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default SocialManagerLayout;
