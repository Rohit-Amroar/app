/**
 * Posts — searchable, filterable list of all scheduled / published
 * content with a grid + list view toggle.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { Search, Plus, LayoutGrid, List, Calendar, Eye } from 'lucide-react';
import { format, parseISO } from 'date-fns';
import { Link } from 'react-router-dom';
import { socialApi } from '../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, PlatformBadgeStack, StatusPill,
  LoadingGrid, EmptyState, formatNumber,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import {
  Select, SelectTrigger, SelectValue, SelectContent, SelectItem,
} from '../../components/ui/select';
import { Table, TableHeader, TableHead, TableRow, TableBody, TableCell } from '../../components/ui/table';

const PostsPage = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState('all');
  const [platform, setPlatform] = useState('all');
  const [search, setSearch] = useState('');
  const [view, setView] = useState('grid');

  useEffect(() => {
    socialApi.posts().then((r) => setItems(r.items || [])).finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => items
    .filter((p) => status === 'all' || p.status === status)
    .filter((p) => platform === 'all' || p.platforms.includes(platform))
    .filter((p) => !search || p.title.toLowerCase().includes(search.toLowerCase())),
    [items, status, platform, search]);

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Posts"
        title="Content library"
        description="Every post you've drafted, scheduled or shipped — all in one searchable archive."
        actions={
          <Button asChild size="sm" className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white">
            <Link to="/social-manager/studio"><Plus className="w-4 h-4 mr-1.5" /> New post</Link>
          </Button>
        }
      />

      {/* Filters bar */}
      <div className="bg-white rounded-2xl border border-slate-200 p-3 mb-4 flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search posts…" className="h-9 pl-8 text-xs" data-testid="posts-search" />
        </div>
        <Select value={status} onValueChange={setStatus}>
          <SelectTrigger className="h-9 w-40 text-xs" data-testid="posts-status-filter"><SelectValue placeholder="Status" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            <SelectItem value="scheduled">Scheduled</SelectItem>
            <SelectItem value="published">Published</SelectItem>
            <SelectItem value="draft">Draft</SelectItem>
            <SelectItem value="needs_approval">Needs approval</SelectItem>
            <SelectItem value="failed">Failed</SelectItem>
          </SelectContent>
        </Select>
        <Select value={platform} onValueChange={setPlatform}>
          <SelectTrigger className="h-9 w-40 text-xs" data-testid="posts-platform-filter"><SelectValue placeholder="Platform" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All platforms</SelectItem>
            <SelectItem value="facebook">Facebook</SelectItem>
            <SelectItem value="instagram">Instagram</SelectItem>
            <SelectItem value="linkedin">LinkedIn</SelectItem>
            <SelectItem value="x">X</SelectItem>
            <SelectItem value="tiktok">TikTok</SelectItem>
            <SelectItem value="youtube">YouTube</SelectItem>
          </SelectContent>
        </Select>
        <div className="flex items-center bg-slate-100 rounded-lg p-0.5">
          <button onClick={() => setView('grid')} className={`p-1.5 rounded-md transition ${view === 'grid' ? 'bg-white shadow text-violet-600' : 'text-slate-500'}`} data-testid="posts-view-grid">
            <LayoutGrid className="w-3.5 h-3.5" />
          </button>
          <button onClick={() => setView('list')} className={`p-1.5 rounded-md transition ${view === 'list' ? 'bg-white shadow text-violet-600' : 'text-slate-500'}`} data-testid="posts-view-list">
            <List className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingGrid rows={5} />
      ) : filtered.length === 0 ? (
        <EmptyState title="No posts match your filters" description="Try clearing filters or compose something new." />
      ) : view === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3" data-testid="posts-grid">
          {filtered.map((p) => (
            <div key={p.id} className="bg-white rounded-2xl border border-slate-200 overflow-hidden hover:shadow-md transition group">
              <div className="aspect-video bg-slate-100 overflow-hidden">
                {p.media?.[0]?.url && <img src={p.media[0].url} alt="" className="w-full h-full object-cover group-hover:scale-105 transition" />}
              </div>
              <div className="p-3">
                <div className="flex items-center justify-between mb-1.5">
                  <PlatformBadgeStack platforms={p.platforms} />
                  <StatusPill status={p.status} />
                </div>
                <p className="text-sm font-semibold text-slate-900 line-clamp-1">{p.title}</p>
                <p className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">{p.body}</p>
                <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500 border-t border-slate-100 pt-2">
                  <span className="inline-flex items-center gap-1"><Calendar className="w-3 h-3" /> {format(parseISO(p.scheduled_at), 'MMM d')}</span>
                  <span className="inline-flex items-center gap-1"><Eye className="w-3 h-3" /> {formatNumber(p.metrics.impressions)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <SectionCard>
          <Table data-testid="posts-table">
            <TableHeader>
              <TableRow>
                <TableHead>Post</TableHead>
                <TableHead>Platforms</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Scheduled</TableHead>
                <TableHead className="text-right">Impressions</TableHead>
                <TableHead className="text-right">Engagements</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((p) => (
                <TableRow key={p.id} className="hover:bg-slate-50">
                  <TableCell className="font-medium text-slate-900">{p.title}</TableCell>
                  <TableCell><PlatformBadgeStack platforms={p.platforms} /></TableCell>
                  <TableCell><StatusPill status={p.status} /></TableCell>
                  <TableCell className="text-xs text-slate-500">{format(parseISO(p.scheduled_at), 'PP p')}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatNumber(p.metrics.impressions)}</TableCell>
                  <TableCell className="text-right tabular-nums font-semibold text-violet-600">{formatNumber(p.metrics.engagements)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </SectionCard>
      )}
    </PageContainer>
  );
};

export default PostsPage;
