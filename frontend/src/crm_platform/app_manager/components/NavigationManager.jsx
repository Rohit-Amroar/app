/**
 * NavigationManager — Round 2 / Batch D (May 1 2026)
 *
 * Standalone reorderable nav-item editor for a single Sales Console app.
 * Backed by the existing app_manager nav endpoints:
 *   GET  /api/app-manager/apps/{app_id}/navigation
 *   PUT  /api/app-manager/apps/{app_id}/navigation        (full reorder)
 *   POST /api/app-manager/apps/{app_id}/navigation/items
 *   DELETE /api/app-manager/apps/{app_id}/navigation/items/{item_id}
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
  Loader2, GripVertical, Plus, Trash2, Save, Menu, RefreshCw,
  ArrowUp, ArrowDown, Eye, EyeOff,
} from 'lucide-react';
import { Card } from '../../../components/ui/card';
import { Button } from '../../../components/ui/button';
import { Input } from '../../../components/ui/input';
import { Badge } from '../../../components/ui/badge';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '../../../components/ui/select';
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

const ITEM_TYPES = [
  { value: 'object',        label: 'Object',         description: 'CRM object (Accounts, Contacts…)' },
  { value: 'page',          label: 'Page',           description: 'A configured app page' },
  { value: 'external_link', label: 'External link',  description: 'Open a URL in a new tab' },
  { value: 'divider',       label: 'Divider',        description: 'Visual separator' },
];

const NavigationManager = ({ appId, embedded = false }) => {
  const [nav, setNav] = useState({ app_id: appId, items: [], style: 'horizontal' });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [adding, setAdding] = useState(false);
  const [newItem, setNewItem] = useState({
    label: '', type: 'object', target: '', visible: true,
  });
  const [dirty, setDirty] = useState(false);

  const refresh = useCallback(async () => {
    if (!appId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/app-manager/apps/${appId}/navigation`);
      setNav({
        app_id: appId,
        items: Array.isArray(data?.items) ? data.items : [],
        style: data?.style || 'horizontal',
      });
      setDirty(false);
    } catch (err) { toast.error(`Load failed: ${err.message}`); }
    finally { setLoading(false); }
  }, [appId]);

  useEffect(() => { refresh(); }, [refresh]);

  const move = (idx, direction) => {
    setNav((n) => {
      const items = [...n.items];
      const swap = direction === 'up' ? idx - 1 : idx + 1;
      if (swap < 0 || swap >= items.length) return n;
      [items[idx], items[swap]] = [items[swap], items[idx]];
      return { ...n, items };
    });
    setDirty(true);
  };

  const removeItem = (idx) => {
    setNav((n) => ({ ...n, items: n.items.filter((_, i) => i !== idx) }));
    setDirty(true);
  };

  const toggleVisible = (idx) => {
    setNav((n) => ({
      ...n,
      items: n.items.map((it, i) => (i === idx ? { ...it, visible: !it.visible } : it)),
    }));
    setDirty(true);
  };

  const updateLabel = (idx, value) => {
    setNav((n) => ({
      ...n,
      items: n.items.map((it, i) => (i === idx ? { ...it, label: value } : it)),
    }));
    setDirty(true);
  };

  const addItem = async () => {
    if (!newItem.label.trim()) { toast.error('Label is required'); return; }
    setAdding(true);
    try {
      await apiFetch(`/api/app-manager/apps/${appId}/navigation/items`, {
        method: 'POST',
        body: JSON.stringify({
          label: newItem.label.trim(),
          type: newItem.type,
          target: newItem.target.trim() || null,
          visible: !!newItem.visible,
        }),
      });
      setNewItem({ label: '', type: 'object', target: '', visible: true });
      toast.success('Item added');
      await refresh();
    } catch (err) { toast.error(`Add failed: ${err.message}`); }
    finally { setAdding(false); }
  };

  const saveOrder = async () => {
    setSaving(true);
    try {
      await apiFetch(`/api/app-manager/apps/${appId}/navigation`, {
        method: 'PUT',
        body: JSON.stringify({
          items: nav.items.map((it, i) => ({ ...it, order: i })),
          style: nav.style,
        }),
      });
      toast.success('Navigation saved');
      setDirty(false);
    } catch (err) { toast.error(`Save failed: ${err.message}`); }
    finally { setSaving(false); }
  };

  if (loading) {
    return (
      <div className="flex items-center text-slate-500 py-10 justify-center" data-testid="nav-manager-loading">
        <Loader2 className="h-5 w-5 mr-2 animate-spin" /> Loading navigation…
      </div>
    );
  }

  return (
    <div data-testid="nav-manager-panel" className={embedded ? '' : 'p-6'}>
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-center gap-2">
          <Menu className="h-5 w-5 text-blue-600" />
          <h2 className="text-lg font-semibold text-slate-900">Navigation</h2>
          <Badge variant="outline" className="text-[11px] bg-slate-50">
            {nav.items.length} {nav.items.length === 1 ? 'item' : 'items'}
          </Badge>
          {dirty && (
            <Badge className="bg-amber-50 text-amber-700 border-amber-200 text-[11px] gap-1" variant="outline">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
              Unsaved
            </Badge>
          )}
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={refresh} disabled={loading} data-testid="nav-manager-refresh">
            <RefreshCw className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </Button>
          <Button size="sm" onClick={saveOrder} disabled={saving || !dirty} data-testid="nav-manager-save">
            {saving ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Save className="h-4 w-4 mr-1" />}
            Save Order
          </Button>
        </div>
      </div>

      <Card className="p-4 border border-slate-200 mb-5" data-testid="nav-manager-add-form">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">Add item</h3>
        <div className="grid grid-cols-1 md:grid-cols-12 gap-2">
          <div className="md:col-span-3">
            <Input
              placeholder="Label"
              value={newItem.label}
              onChange={(e) => setNewItem({ ...newItem, label: e.target.value })}
              data-testid="nav-manager-new-label"
            />
          </div>
          <div className="md:col-span-3">
            <Select
              value={newItem.type}
              onValueChange={(v) => setNewItem({ ...newItem, type: v })}
            >
              <SelectTrigger data-testid="nav-manager-new-type">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {ITEM_TYPES.map((t) => (
                  <SelectItem key={t.value} value={t.value}>{t.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="md:col-span-5">
            <Input
              placeholder="Target (object name / page id / URL)"
              value={newItem.target}
              onChange={(e) => setNewItem({ ...newItem, target: e.target.value })}
              data-testid="nav-manager-new-target"
            />
          </div>
          <div className="md:col-span-1">
            <Button
              size="sm" className="w-full h-9"
              onClick={addItem} disabled={adding}
              data-testid="nav-manager-new-submit"
            >
              {adding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            </Button>
          </div>
        </div>
      </Card>

      {nav.items.length === 0 ? (
        <Card className="p-12 text-center text-slate-500 border border-dashed border-slate-300" data-testid="nav-manager-empty">
          <Menu className="h-8 w-8 mx-auto mb-2 text-slate-300" />
          No navigation items yet. Add the first one above.
        </Card>
      ) : (
        <div className="space-y-1.5" data-testid="nav-manager-list">
          {nav.items.map((it, idx) => (
            <Card
              key={`${it.id || it.label}-${idx}`}
              className={`px-3 py-2 border border-slate-200 flex items-center gap-2 ${
                !it.visible ? 'opacity-60' : ''
              }`}
              data-testid={`nav-manager-row-${idx}`}
            >
              <GripVertical className="h-4 w-4 text-slate-400 shrink-0" />
              <Badge variant="outline" className="text-[10px] bg-slate-50 shrink-0">
                {it.type || 'object'}
              </Badge>
              <Input
                value={it.label || ''}
                onChange={(e) => updateLabel(idx, e.target.value)}
                className="h-8 text-sm"
                data-testid={`nav-manager-label-${idx}`}
              />
              <span className="text-xs text-slate-500 truncate min-w-0 flex-1 max-w-xs">
                {it.target || it.object_name || it.page_id || '—'}
              </span>
              <Button
                variant="ghost" size="sm"
                onClick={() => toggleVisible(idx)}
                data-testid={`nav-manager-toggle-${idx}`}
                className="text-slate-500 h-7 w-7 p-0"
              >
                {it.visible !== false ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              </Button>
              <Button
                variant="ghost" size="sm"
                onClick={() => move(idx, 'up')} disabled={idx === 0}
                data-testid={`nav-manager-up-${idx}`}
                className="h-7 w-7 p-0 text-slate-500"
              >
                <ArrowUp className="h-3.5 w-3.5" />
              </Button>
              <Button
                variant="ghost" size="sm"
                onClick={() => move(idx, 'down')} disabled={idx === nav.items.length - 1}
                data-testid={`nav-manager-down-${idx}`}
                className="h-7 w-7 p-0 text-slate-500"
              >
                <ArrowDown className="h-3.5 w-3.5" />
              </Button>
              <Button
                variant="ghost" size="sm"
                onClick={() => removeItem(idx)}
                data-testid={`nav-manager-delete-${idx}`}
                className="h-7 w-7 p-0 text-slate-500 hover:text-rose-600"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default NavigationManager;
