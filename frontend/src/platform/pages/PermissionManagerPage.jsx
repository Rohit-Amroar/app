/**
 * PermissionManagerPage — Round 2 / Batch A (Apr 28 2026)
 *
 * Browse the canonical permission catalog and the system permission groups.
 * Read-only inventory in this batch — write operations on tenant-scoped
 * groups will land in Batch B.
 *
 * Backend contract:
 *   GET /api/platform/permission-catalog
 *   GET /api/platform/permission-groups?include_codes=true
 */

import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, ShieldCheck, Search, Users, ChevronRight, Layers } from 'lucide-react';
import { Card } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { toast } from '../../components/ui/sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const apiFetch = async (path) => {
  const token = localStorage.getItem('token') || localStorage.getItem('access_token');
  const res = await fetch(`${BACKEND_URL}${path}`, {
    headers: { Authorization: token ? `Bearer ${token}` : '' },
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`HTTP ${res.status}: ${txt.slice(0, 100)}`);
  }
  return res.json();
};

const CATEGORY_LABEL = {
  app_access: 'App Access',
  setup_access: 'Setup Utilities',
  feature: 'Feature Permissions',
};

const CATEGORY_COLOR = {
  app_access: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  setup_access: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  feature: 'bg-amber-50 text-amber-700 border-amber-200',
};

const PermissionManagerPage = () => {
  const [catalog, setCatalog] = useState([]);
  const [groups, setGroups] = useState([]);
  const [search, setSearch] = useState('');
  const [activeTab, setActiveTab] = useState('catalog');
  const [selectedGroup, setSelectedGroup] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const [c, g] = await Promise.all([
          apiFetch('/api/platform/permission-catalog'),
          apiFetch('/api/platform/permission-groups?include_codes=true'),
        ]);
        setCatalog(c || []);
        setGroups(g || []);
        if ((g || []).length > 0) setSelectedGroup(g[0]);
      } catch (e) {
        toast.error(`Could not load: ${e.message}`);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const filteredCatalog = useMemo(() => {
    const q = search.toLowerCase().trim();
    if (!q) return catalog;
    return catalog.filter(p => (
      (p.permission_code || '').toLowerCase().includes(q)
      || (p.label || '').toLowerCase().includes(q)
      || (p.description || '').toLowerCase().includes(q)
      || (p.app_code || '').toLowerCase().includes(q)
    ));
  }, [catalog, search]);

  const grouped = useMemo(() => {
    const m = {};
    for (const p of filteredCatalog) {
      const k = p.category || 'other';
      (m[k] ??= []).push(p);
    }
    return m;
  }, [filteredCatalog]);

  const groupCodeLookup = useMemo(() => {
    const m = new Map();
    for (const p of catalog) m.set(p.permission_code, p);
    return m;
  }, [catalog]);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-6 py-12 text-center text-sm text-slate-500">
        <Loader2 className="w-5 h-5 animate-spin inline mr-2" /> Loading permission catalog…
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-6 py-8" data-testid="permission-manager-page">
      <div className="flex items-center justify-between mb-6">
        <div>
          <div className="text-xs font-medium uppercase tracking-widest text-indigo-600 mb-1">Round 2 · Batch A</div>
          <h1 className="text-2xl font-bold text-slate-900">Permission Manager</h1>
          <p className="text-sm text-slate-500 mt-1">
            Canonical permission catalog ({catalog.length} codes) and system permission groups ({groups.length}).
          </p>
        </div>
        <Link
          to="/setup/user-management"
          className="text-sm font-medium text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1"
          data-testid="link-to-user-management"
        >
          <Users className="w-4 h-4" /> User Management →
        </Link>
      </div>

      {/* Tab switcher — kept lightweight to avoid a Tabs dependency cycle. */}
      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 mb-4">
        {[
          { id: 'catalog', label: 'Permission Catalog', icon: Layers },
          { id: 'groups', label: 'System Groups', icon: ShieldCheck },
        ].map(t => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              data-testid={`perm-mgr-tab-${t.id}`}
              className={`px-3 py-1.5 text-sm font-medium rounded-md inline-flex items-center gap-1.5 transition ${
                active
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {activeTab === 'catalog' && (
        <Card className="p-0 overflow-hidden border-slate-200">
          <div className="px-5 py-3 border-b border-slate-100 flex items-center gap-3">
            <Search className="w-4 h-4 text-slate-400" />
            <Input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Filter by code, label, app, or description…"
              className="border-0 shadow-none focus-visible:ring-0 px-0 h-7"
              data-testid="catalog-search"
            />
            <span className="ml-auto text-xs text-slate-500">
              {filteredCatalog.length} of {catalog.length}
            </span>
          </div>

          <div className="divide-y divide-slate-100 max-h-[70vh] overflow-y-auto">
            {Object.entries(grouped).map(([category, rows]) => (
              <div key={category}>
                <div className="px-5 py-2 bg-slate-50 sticky top-0">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    {CATEGORY_LABEL[category] || category}
                  </span>
                  <span className="ml-2 text-xs text-slate-400">{rows.length}</span>
                </div>
                {rows.map(p => (
                  <div
                    key={p.permission_code}
                    data-testid={`catalog-row-${p.permission_code}`}
                    className="px-5 py-3 hover:bg-slate-50 flex items-start gap-3"
                  >
                    <span className={`px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider rounded-full border ${CATEGORY_COLOR[p.category] || 'bg-slate-100 text-slate-700 border-slate-200'}`}>
                      {p.category}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-baseline gap-2">
                        <code className="font-mono text-xs text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded">
                          {p.permission_code}
                        </code>
                        <span className="text-sm font-medium text-slate-900">
                          {p.label}
                        </span>
                        {p.app_code && (
                          <Badge variant="outline" className="text-[10px]">{p.app_code}</Badge>
                        )}
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5">{p.description}</div>
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </Card>
      )}

      {activeTab === 'groups' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Card className="p-0 overflow-hidden border-slate-200 lg:col-span-1">
            <div className="px-5 py-3 border-b border-slate-100">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Groups</span>
            </div>
            <div className="divide-y divide-slate-100 max-h-[70vh] overflow-y-auto">
              {groups.map(g => {
                const active = selectedGroup?.id === g.id;
                return (
                  <button
                    key={g.id}
                    onClick={() => setSelectedGroup(g)}
                    data-testid={`group-row-${g.system_key}`}
                    className={`w-full text-left px-5 py-3 transition flex items-center gap-2 ${
                      active ? 'bg-indigo-50 border-l-2 border-l-indigo-600' : 'hover:bg-slate-50'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-semibold text-slate-900 truncate">{g.name}</div>
                      <div className="text-[11px] text-slate-500 truncate">{g.system_key}</div>
                    </div>
                    <Badge variant="outline" className="text-[10px]">
                      {(g.permission_codes || []).length}
                    </Badge>
                    <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
                  </button>
                );
              })}
            </div>
          </Card>

          <Card className="lg:col-span-2 p-6 border-slate-200">
            {!selectedGroup ? (
              <div className="text-sm text-slate-500">Select a group to inspect its permission codes.</div>
            ) : (
              <>
                <div className="flex items-start justify-between gap-4 pb-4 border-b border-slate-100 mb-4">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">{selectedGroup.name}</h2>
                    <code className="text-xs text-slate-500">{selectedGroup.system_key}</code>
                    <p className="text-sm text-slate-600 mt-2">{selectedGroup.description}</p>
                  </div>
                  <Badge className="text-xs">
                    {(selectedGroup.permission_codes || []).length} permissions
                  </Badge>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-[55vh] overflow-y-auto">
                  {(selectedGroup.permission_codes || []).map(code => {
                    const p = groupCodeLookup.get(code);
                    return (
                      <div
                        key={code}
                        className="px-3 py-2 rounded-md border border-slate-200 bg-slate-50"
                        data-testid={`group-code-${code}`}
                      >
                        <code className="font-mono text-xs text-indigo-700">{code}</code>
                        {p && <div className="text-[11px] text-slate-500 mt-0.5">{p.label}</div>}
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};

export default PermissionManagerPage;
