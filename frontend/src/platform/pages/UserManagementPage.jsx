/**
 * UserManagementPage — Round 2 / Batch A (Apr 28 2026)
 *
 * New unified user management UI living under the platform shell.
 * Lists tenant users, surfaces their effective permission groups, and
 * lets a permitted admin assign / revoke groups inline. Coexists with
 * the legacy /setup/users page (different route, no replacement of
 * existing functionality).
 *
 * Backend contract:
 *   GET  /api/users
 *   GET  /api/platform/users/:userId/permission-groups
 *   POST /api/platform/users/:userId/permission-groups   { group_id }
 *   DELETE /api/platform/users/:userId/permission-groups/:groupId
 *   GET  /api/platform/permission-groups
 */

import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, ShieldCheck, Search, Users, X, Plus } from 'lucide-react';
import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { toast } from '../../components/ui/sonner';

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
  const text = await res.text();
  let body;
  try { body = text ? JSON.parse(text) : null; } catch { body = text; }
  if (!res.ok) {
    const err = new Error(body?.detail || `Request failed (${res.status})`);
    err.status = res.status;
    err.requiredPermission = res.headers.get('X-Permission-Required');
    err.body = body;
    throw err;
  }
  return body;
};

const SystemKeyBadge = ({ systemKey }) => {
  const COLOR = {
    cluvik_super_admin: 'bg-violet-100 text-violet-700 border-violet-200',
    tenant_admin: 'bg-indigo-100 text-indigo-700 border-indigo-200',
    standard_user: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    read_only_user: 'bg-slate-100 text-slate-600 border-slate-200',
    pending_access_user: 'bg-amber-100 text-amber-700 border-amber-200',
  };
  const cls = COLOR[systemKey] || 'bg-sky-100 text-sky-700 border-sky-200';
  return (
    <span
      data-testid={`group-badge-${systemKey}`}
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-medium rounded-full border ${cls}`}
    >
      {systemKey}
    </span>
  );
};

const AssignDrawer = ({ user, allGroups, onClose, onChanged }) => {
  const [assigned, setAssigned] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const rows = await apiFetch(`/api/platform/users/${user.id}/permission-groups`);
        if (alive) setAssigned(rows || []);
      } catch (e) {
        toast.error(`Could not load: ${e.message}`);
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [user.id]);

  const assignedIds = useMemo(() => new Set(assigned.map(g => g.id)), [assigned]);

  const grant = async (group) => {
    setBusy(group.id);
    try {
      await apiFetch(`/api/platform/users/${user.id}/permission-groups`, {
        method: 'POST',
        body: JSON.stringify({ group_id: group.id }),
      });
      setAssigned(prev => [...prev, group]);
      toast.success(`Granted "${group.name}"`);
      onChanged?.();
    } catch (e) {
      const hint = e.requiredPermission ? ` (need: ${e.requiredPermission})` : '';
      toast.error(`Grant failed: ${e.message}${hint}`);
    } finally {
      setBusy(null);
    }
  };

  const revoke = async (group) => {
    setBusy(group.id);
    try {
      await apiFetch(`/api/platform/users/${user.id}/permission-groups/${group.id}`, {
        method: 'DELETE',
      });
      setAssigned(prev => prev.filter(g => g.id !== group.id));
      toast.success(`Revoked "${group.name}"`);
      onChanged?.();
    } catch (e) {
      const hint = e.requiredPermission ? ` (need: ${e.requiredPermission})` : '';
      toast.error(`Revoke failed: ${e.message}${hint}`);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div
      data-testid="user-mgmt-drawer"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md h-full bg-white shadow-2xl border-l border-slate-200 flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-6 py-4 border-b border-slate-100 flex items-start justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">User</div>
            <div className="text-base font-semibold text-slate-900">{user.first_name || user.full_name || user.email}</div>
            <div className="text-xs text-slate-500">{user.email}</div>
          </div>
          <button
            onClick={onClose}
            data-testid="user-mgmt-drawer-close"
            className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Currently Assigned
          </div>
          {loading ? (
            <div className="py-6 flex items-center gap-2 text-sm text-slate-500">
              <Loader2 className="w-4 h-4 animate-spin" /> Loading…
            </div>
          ) : assigned.length === 0 ? (
            <div className="text-sm text-slate-500 italic mb-4">No groups assigned.</div>
          ) : (
            <div className="space-y-2 mb-4">
              {assigned.map(g => (
                <div key={g.id} className="flex items-center justify-between p-3 rounded-lg border border-slate-200 bg-slate-50">
                  <div>
                    <div className="text-sm font-medium text-slate-900">{g.name}</div>
                    <div className="text-xs text-slate-500">{g.description}</div>
                    <SystemKeyBadge systemKey={g.system_key} />
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy === g.id || g.system_key === 'cluvik_super_admin'}
                    onClick={() => revoke(g)}
                    data-testid={`revoke-${g.system_key}`}
                  >
                    {busy === g.id ? <Loader2 className="w-3 h-3 animate-spin" /> : 'Revoke'}
                  </Button>
                </div>
              ))}
            </div>
          )}

          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2 mt-6">
            Available Groups
          </div>
          <div className="space-y-2">
            {allGroups
              .filter(g => !assignedIds.has(g.id))
              .map(g => (
                <div key={g.id} className="flex items-center justify-between p-3 rounded-lg border border-slate-200 bg-white hover:border-indigo-300 transition">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 truncate">{g.name}</div>
                    <div className="text-xs text-slate-500 line-clamp-2">{g.description}</div>
                    <SystemKeyBadge systemKey={g.system_key} />
                  </div>
                  <Button
                    size="sm"
                    disabled={busy === g.id}
                    onClick={() => grant(g)}
                    data-testid={`grant-${g.system_key}`}
                  >
                    {busy === g.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <><Plus className="w-3 h-3 mr-1" /> Assign</>}
                  </Button>
                </div>
              ))}
          </div>
        </div>
      </div>
    </div>
  );
};

const UserManagementPage = () => {
  const [users, setUsers] = useState([]);
  const [groups, setGroups] = useState([]);
  const [groupsByUser, setGroupsByUser] = useState({}); // userId -> [group rows]
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [drawerUser, setDrawerUser] = useState(null);

  const reloadAll = async () => {
    setLoading(true);
    try {
      const [u, g] = await Promise.all([
        apiFetch('/api/users'),
        apiFetch('/api/platform/permission-groups?include_codes=false'),
      ]);
      setUsers(u || []);
      setGroups(g || []);
      // Hydrate groups per user (best-effort, parallel).
      const entries = await Promise.all((u || []).map(async user => {
        try {
          const rows = await apiFetch(`/api/platform/users/${user.id}/permission-groups`);
          return [user.id, rows || []];
        } catch { return [user.id, []]; }
      }));
      setGroupsByUser(Object.fromEntries(entries));
    } catch (e) {
      toast.error(`Could not load users: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { reloadAll(); }, []);

  const filtered = useMemo(() => {
    const q = search.toLowerCase().trim();
    if (!q) return users;
    return users.filter(u => (
      (u.email || '').toLowerCase().includes(q)
      || (u.full_name || u.first_name || '').toLowerCase().includes(q)
    ));
  }, [users, search]);

  return (
    <div className="max-w-7xl mx-auto px-6 py-8" data-testid="user-management-page">
      <div className="flex items-center justify-between mb-6">
        <div>
          <div className="text-xs font-medium uppercase tracking-widest text-indigo-600 mb-1">Round 2 · Batch A</div>
          <h1 className="text-2xl font-bold text-slate-900">User Management</h1>
          <p className="text-sm text-slate-500 mt-1">
            View users in your tenant and assign them to permission groups.
          </p>
        </div>
        <Link
          to="/setup/permission-manager"
          className="text-sm font-medium text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1"
          data-testid="link-to-permission-manager"
        >
          <ShieldCheck className="w-4 h-4" /> Permission Manager →
        </Link>
      </div>

      <Card className="p-0 overflow-hidden border-slate-200">
        <div className="px-5 py-3 border-b border-slate-100 flex items-center gap-3">
          <Search className="w-4 h-4 text-slate-400" />
          <Input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search by email or name…"
            className="border-0 shadow-none focus-visible:ring-0 px-0 h-7"
            data-testid="user-mgmt-search"
          />
          <span className="ml-auto text-xs text-slate-500">
            <Users className="inline w-3 h-3 mr-1" />
            {filtered.length} user{filtered.length === 1 ? '' : 's'}
          </span>
        </div>

        {loading ? (
          <div className="p-12 text-center text-sm text-slate-500">
            <Loader2 className="w-5 h-5 animate-spin inline mr-2" /> Loading users…
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">No users match.</div>
        ) : (
          <div className="divide-y divide-slate-100">
            {filtered.map(user => {
              const userGroups = groupsByUser[user.id] || [];
              return (
                <div
                  key={user.id}
                  data-testid={`user-row-${user.id}`}
                  className="px-5 py-4 hover:bg-slate-50 transition cursor-pointer"
                  onClick={() => setDrawerUser(user)}
                >
                  <div className="flex items-center gap-4">
                    <div className="w-9 h-9 rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white text-sm font-semibold">
                      {(user.first_name || user.email || '?').charAt(0).toUpperCase()}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-baseline gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {user.full_name || user.first_name || user.email}
                        </span>
                        {user.is_super_admin && (
                          <Badge variant="secondary" className="text-[10px]">super</Badge>
                        )}
                        {user.is_active === false && (
                          <Badge variant="destructive" className="text-[10px]">deactivated</Badge>
                        )}
                      </div>
                      <div className="text-xs text-slate-500 truncate">{user.email}</div>
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {userGroups.length === 0
                          ? <span className="text-[11px] text-amber-600">No permission groups</span>
                          : userGroups.map(g => <SystemKeyBadge key={g.id} systemKey={g.system_key} />)}
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={(e) => { e.stopPropagation(); setDrawerUser(user); }}
                      data-testid={`manage-user-${user.id}`}
                    >
                      Manage
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {drawerUser && (
        <AssignDrawer
          user={drawerUser}
          allGroups={groups}
          onClose={() => setDrawerUser(null)}
          onChanged={reloadAll}
        />
      )}
    </div>
  );
};

export default UserManagementPage;
