/**
 * Inbox — unified comments / DMs panel with split view.
 *  - Left list with sentiment + status filters.
 *  - Right detail with reply composer.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { formatDistanceToNow, parseISO } from 'date-fns';
import {
  Inbox as InboxIcon, MessageCircle, ThumbsUp, ThumbsDown, Minus,
  Send, Archive, Forward, MoreHorizontal, Search, Smile, Frown, Meh,
} from 'lucide-react';
import { toast } from 'sonner';
import { socialApi } from '../services/socialApi';
import {
  PageContainer, PageHeader, PlatformBadge, StatusPill, EmptyState, LoadingGrid,
} from '../components/Primitives';
import { Avatar, AvatarFallback, AvatarImage } from '../../components/ui/avatar';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Badge } from '../../components/ui/badge';

const SENT_ICON = { positive: Smile, neutral: Meh, negative: Frown };
const SENT_TONE = {
  positive: 'text-emerald-600 bg-emerald-50',
  neutral:  'text-slate-600 bg-slate-100',
  negative: 'text-rose-600 bg-rose-50',
};

const FILTERS = [
  { key: 'new',       label: 'New',       icon: InboxIcon },
  { key: 'replied',   label: 'Replied',   icon: MessageCircle },
  { key: 'archived',  label: 'Archived',  icon: Archive },
];

const InboxPage = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [active, setActive] = useState(null);
  const [filter, setFilter] = useState('new');
  const [sentiment, setSentiment] = useState('all');
  const [reply, setReply] = useState('');
  const [search, setSearch] = useState('');

  useEffect(() => {
    socialApi.inbox().then((r) => {
      setItems(r.items || []);
      if ((r.items || []).length) setActive(r.items[0]);
    }).finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    return items
      .filter((c) => filter === 'all' || c.status === filter)
      .filter((c) => sentiment === 'all' || c.sentiment === sentiment)
      .filter((c) => !search || c.body.toLowerCase().includes(search.toLowerCase()) || c.author.toLowerCase().includes(search.toLowerCase()));
  }, [items, filter, sentiment, search]);

  const counts = useMemo(() => ({
    new:      items.filter((c) => c.status === 'new').length,
    replied:  items.filter((c) => c.status === 'replied').length,
    archived: items.filter((c) => c.status === 'archived').length,
  }), [items]);

  const handleReply = () => {
    if (!reply.trim()) return;
    toast.success('Reply sent (mock)');
    setItems((prev) =>
      prev.map((c) => (c.id === active.id ? { ...c, status: 'replied', reply } : c))
    );
    setActive((a) => ({ ...a, status: 'replied', reply }));
    setReply('');
  };

  return (
    <PageContainer className="!max-w-[1500px] !py-4">
      <PageHeader
        eyebrow="Inbox"
        title="Unified social inbox"
        description="Reply to comments, DMs and mentions from every connected platform in one queue."
      />
      <div className="grid grid-cols-1 md:grid-cols-12 gap-4 bg-white rounded-2xl border border-slate-200 overflow-hidden min-h-[calc(100vh-220px)]">
        {/* Sidebar filters */}
        <div className="md:col-span-3 border-r border-slate-100 p-3 bg-slate-50/50">
          <div className="relative mb-3">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search comments…"
              className="h-9 pl-7 text-xs bg-white"
              data-testid="inbox-search"
            />
          </div>
          <div className="space-y-0.5 mb-4">
            {FILTERS.map((f) => {
              const Icon = f.icon;
              return (
                <button
                  key={f.key}
                  onClick={() => setFilter(f.key)}
                  data-testid={`inbox-filter-${f.key}`}
                  className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs transition ${
                    filter === f.key ? 'bg-violet-100 text-violet-700 font-semibold' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span className="flex-1 text-left">{f.label}</span>
                  <span className="text-[10px] text-slate-500">{counts[f.key]}</span>
                </button>
              );
            })}
          </div>
          <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-1.5">Sentiment</div>
          <div className="space-y-0.5">
            {[
              { k: 'all', l: 'All' },
              { k: 'positive', l: 'Positive', I: ThumbsUp },
              { k: 'neutral', l: 'Neutral', I: Minus },
              { k: 'negative', l: 'Negative', I: ThumbsDown },
            ].map(({ k, l, I }) => (
              <button
                key={k}
                onClick={() => setSentiment(k)}
                data-testid={`inbox-sentiment-${k}`}
                className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs transition ${
                  sentiment === k ? 'bg-slate-100 text-slate-900 font-medium' : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {I && <I className="w-3.5 h-3.5" />}
                <span>{l}</span>
              </button>
            ))}
          </div>
        </div>

        {/* List */}
        <div className="md:col-span-4 border-r border-slate-100 max-h-[calc(100vh-220px)] overflow-y-auto">
          {loading ? (
            <div className="p-4"><LoadingGrid rows={6} /></div>
          ) : filtered.length === 0 ? (
            <div className="p-6"><EmptyState title="Nothing here yet" description="Try adjusting your filters." /></div>
          ) : (
            <div className="divide-y divide-slate-100" data-testid="inbox-list">
              {filtered.map((c) => {
                const SIcon = SENT_ICON[c.sentiment] || Meh;
                const isActive = active?.id === c.id;
                return (
                  <button
                    key={c.id}
                    onClick={() => setActive(c)}
                    className={`w-full text-left p-3 flex gap-2.5 hover:bg-slate-50 transition ${isActive ? 'bg-violet-50/60' : ''}`}
                    data-testid={`inbox-item-${c.id}`}
                  >
                    <Avatar className="w-8 h-8 shrink-0">
                      <AvatarImage src={c.avatar_url} />
                      <AvatarFallback>{c.author[0]}</AvatarFallback>
                    </Avatar>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-semibold text-slate-900 truncate">{c.author}</span>
                        <PlatformBadge platform={c.platform} />
                        <span className={`px-1 py-0.5 rounded ${SENT_TONE[c.sentiment]}`}><SIcon className="w-2.5 h-2.5" /></span>
                      </div>
                      <p className="text-xs text-slate-600 mt-0.5 line-clamp-2">{c.body}</p>
                      <div className="flex items-center justify-between mt-1.5">
                        <span className="text-[10px] text-slate-400">{formatDistanceToNow(parseISO(c.received_at), { addSuffix: true })}</span>
                        <StatusPill status={c.status} />
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Detail */}
        <div className="md:col-span-5 flex flex-col" data-testid="inbox-detail">
          {!active ? (
            <div className="flex-1 flex items-center justify-center p-6">
              <EmptyState title="Select a message" description="Pick a comment from the list to start responding." />
            </div>
          ) : (
            <>
              <div className="p-5 border-b border-slate-100 flex items-start gap-3">
                <Avatar className="w-10 h-10">
                  <AvatarImage src={active.avatar_url} />
                  <AvatarFallback>{active.author[0]}</AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-slate-900">{active.author}</span>
                    <PlatformBadge platform={active.platform} label />
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    on post <strong>{active.post_id}</strong> · {formatDistanceToNow(parseISO(active.received_at), { addSuffix: true })}
                  </div>
                </div>
                <Button variant="ghost" size="sm"><MoreHorizontal className="w-4 h-4" /></Button>
              </div>

              <div className="p-5 flex-1 overflow-y-auto bg-slate-50/50">
                <div className="bg-white rounded-2xl p-4 ring-1 ring-slate-200">
                  <p className="text-sm text-slate-700">{active.body}</p>
                  <div className="mt-2 flex items-center gap-2 text-[11px]">
                    <Badge variant="secondary" className={`${SENT_TONE[active.sentiment]} border-0 capitalize`}>{active.sentiment}</Badge>
                  </div>
                </div>
                {active.reply && (
                  <div className="mt-3 ml-8 bg-violet-50 rounded-2xl p-4 ring-1 ring-violet-100">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-violet-600 mb-1">Your reply</div>
                    <p className="text-sm text-slate-700">{active.reply}</p>
                  </div>
                )}
              </div>

              <div className="p-4 border-t border-slate-100">
                <Textarea
                  rows={3}
                  value={reply}
                  onChange={(e) => setReply(e.target.value)}
                  placeholder={`Reply to ${active.author}…`}
                  className="resize-none border-slate-200 focus-visible:ring-violet-300 text-sm"
                  data-testid="inbox-reply-textarea"
                />
                <div className="flex items-center justify-between mt-2">
                  <div className="flex gap-1">
                    <Button variant="outline" size="sm"><Archive className="w-3.5 h-3.5 mr-1" /> Archive</Button>
                    <Button variant="outline" size="sm"><Forward className="w-3.5 h-3.5 mr-1" /> Forward</Button>
                  </div>
                  <Button onClick={handleReply} size="sm" className="bg-violet-600 hover:bg-violet-700 text-white" data-testid="inbox-send-reply">
                    <Send className="w-3.5 h-3.5 mr-1.5" /> Send reply
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </PageContainer>
  );
};

export default InboxPage;
