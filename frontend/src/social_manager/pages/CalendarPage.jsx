/**
 * Calendar — month grid built with date-fns + Tailwind.
 *  - Shows scheduled / published / failed posts per day.
 *  - Platform-color dots and a side panel with day detail on click.
 *  - Top toolbar with month nav, today, status filter, view toggle.
 */
import React, { useEffect, useMemo, useState } from 'react';
import {
  ChevronLeft, ChevronRight, Sparkles, Plus, Filter,
} from 'lucide-react';
import {
  addMonths, eachDayOfInterval, endOfMonth, endOfWeek,
  format, isSameDay, isSameMonth, parseISO, startOfMonth, startOfWeek, subMonths,
} from 'date-fns';
import { Link } from 'react-router-dom';
import { socialApi } from '../services/socialApi';
import { PLATFORMS } from '../constants/platforms';
import {
  PageContainer, PageHeader, SectionCard, PlatformBadge, StatusPill,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import {
  Select, SelectTrigger, SelectValue, SelectContent, SelectItem,
} from '../../components/ui/select';

const STATUS_DOT = {
  scheduled:      'bg-blue-500',
  published:      'bg-emerald-500',
  draft:          'bg-slate-400',
  needs_approval: 'bg-violet-500',
  failed:         'bg-rose-500',
};

const CalendarPage = () => {
  const [items, setItems] = useState([]);
  const [cursor, setCursor] = useState(new Date());
  const [selected, setSelected] = useState(new Date());
  const [statusFilter, setStatusFilter] = useState('all');

  useEffect(() => {
    socialApi.calendar().then((r) => setItems(r.items || []));
  }, []);

  const monthStart = startOfMonth(cursor);
  const monthEnd = endOfMonth(cursor);
  const gridStart = startOfWeek(monthStart, { weekStartsOn: 1 });
  const gridEnd = endOfWeek(monthEnd, { weekStartsOn: 1 });
  const days = useMemo(() => eachDayOfInterval({ start: gridStart, end: gridEnd }), [gridStart, gridEnd]);

  const itemsByDay = useMemo(() => {
    const map = {};
    items.forEach((p) => {
      if (statusFilter !== 'all' && p.status !== statusFilter) return;
      const d = format(parseISO(p.scheduled_at), 'yyyy-MM-dd');
      (map[d] = map[d] || []).push(p);
    });
    return map;
  }, [items, statusFilter]);

  const selectedItems = itemsByDay[format(selected, 'yyyy-MM-dd')] || [];

  return (
    <PageContainer className="!max-w-[1500px]">
      <PageHeader
        eyebrow="Content Calendar"
        title={format(cursor, 'MMMM yyyy')}
        description="Plan and publish content across every platform. Drag, drop, and approve from one unified timeline."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => setCursor(new Date())} data-testid="calendar-today">Today</Button>
            <Button variant="outline" size="sm" onClick={() => setCursor((c) => subMonths(c, 1))} data-testid="calendar-prev"><ChevronLeft className="w-4 h-4" /></Button>
            <Button variant="outline" size="sm" onClick={() => setCursor((c) => addMonths(c, 1))} data-testid="calendar-next"><ChevronRight className="w-4 h-4" /></Button>
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger className="h-9 w-36 text-xs" data-testid="calendar-filter">
                <Filter className="w-3.5 h-3.5 mr-1.5" />
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All statuses</SelectItem>
                <SelectItem value="scheduled">Scheduled</SelectItem>
                <SelectItem value="published">Published</SelectItem>
                <SelectItem value="needs_approval">Needs approval</SelectItem>
                <SelectItem value="draft">Draft</SelectItem>
                <SelectItem value="failed">Failed</SelectItem>
              </SelectContent>
            </Select>
            <Button size="sm" asChild className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white">
              <Link to="/social-manager/studio" data-testid="calendar-compose"><Plus className="w-4 h-4 mr-1.5" /> New post</Link>
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Grid */}
        <div className="xl:col-span-9">
          <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
            <div className="grid grid-cols-7 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-100 bg-slate-50/50">
              {['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map((d) => (
                <div key={d} className="px-3 py-2.5 text-center">{d}</div>
              ))}
            </div>
            <div className="grid grid-cols-7 grid-rows-6 divide-x divide-y divide-slate-100" data-testid="calendar-grid">
              {days.map((d) => {
                const key = format(d, 'yyyy-MM-dd');
                const dayItems = itemsByDay[key] || [];
                const inMonth = isSameMonth(d, cursor);
                const isSelected = isSameDay(d, selected);
                const isToday = isSameDay(d, new Date());
                return (
                  <button
                    key={key}
                    onClick={() => setSelected(d)}
                    className={`min-h-[112px] p-2 text-left transition relative ${
                      isSelected ? 'bg-violet-50/60 ring-2 ring-inset ring-violet-300' : 'bg-white hover:bg-slate-50/60'
                    } ${!inMonth ? 'opacity-50' : ''}`}
                    data-testid={`calendar-day-${key}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className={`text-xs font-semibold ${isToday ? 'w-6 h-6 rounded-full bg-violet-600 text-white flex items-center justify-center' : 'text-slate-700'}`}>
                        {format(d, 'd')}
                      </span>
                      {dayItems.length > 0 && (
                        <span className="text-[10px] font-bold text-slate-500 bg-slate-100 px-1.5 rounded">{dayItems.length}</span>
                      )}
                    </div>
                    <div className="mt-1.5 space-y-1">
                      {dayItems.slice(0, 3).map((p) => (
                        <div key={p.id} className="flex items-center gap-1.5 text-[10px] text-slate-700 truncate">
                          <span className={`w-1.5 h-1.5 rounded-full ${STATUS_DOT[p.status] || 'bg-slate-400'}`} />
                          <span className="truncate font-medium">{p.title}</span>
                        </div>
                      ))}
                      {dayItems.length > 3 && (
                        <div className="text-[10px] text-violet-600 font-semibold">+{dayItems.length - 3} more</div>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Legend */}
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-500">
            {Object.entries(STATUS_DOT).map(([k, v]) => (
              <span key={k} className="inline-flex items-center gap-1.5">
                <span className={`w-2 h-2 rounded-full ${v}`} /> {k.replace(/_/g, ' ')}
              </span>
            ))}
          </div>
        </div>

        {/* Day detail */}
        <div className="xl:col-span-3">
          <SectionCard
            title={format(selected, 'EEE, MMM d')}
            action={<Badge variant="secondary" className="bg-violet-100 text-violet-700 border-0">{selectedItems.length} items</Badge>}
          >
            {selectedItems.length === 0 ? (
              <div className="text-center py-8">
                <Sparkles className="w-7 h-7 mx-auto text-slate-300 mb-2" />
                <p className="text-xs text-slate-500">Nothing scheduled for this day yet.</p>
                <Button asChild size="sm" variant="outline" className="mt-3">
                  <Link to="/social-manager/studio">Schedule something</Link>
                </Button>
              </div>
            ) : (
              <div className="space-y-3 max-h-[calc(100vh-280px)] overflow-y-auto" data-testid="calendar-day-detail">
                {selectedItems.map((p) => (
                  <div key={p.id} className="group rounded-xl border border-slate-200 p-3 hover:border-violet-300 hover:shadow-sm transition">
                    {p.media?.[0]?.url && (
                      <img src={p.media[0].url} alt="" className="w-full aspect-video object-cover rounded-lg mb-2" />
                    )}
                    <div className="flex items-center gap-1.5 mb-1.5">
                      {p.platforms.map((pl) => <PlatformBadge key={pl} platform={pl} />)}
                    </div>
                    <p className="text-xs font-semibold text-slate-900 line-clamp-2">{p.title}</p>
                    <p className="text-[11px] text-slate-500 line-clamp-2 mt-0.5">{p.body}</p>
                    <div className="flex items-center justify-between mt-2 text-[10px]">
                      <StatusPill status={p.status} />
                      <span className="text-slate-500">{format(parseISO(p.scheduled_at), 'p')}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>
        </div>
      </div>
    </PageContainer>
  );
};

export default CalendarPage;
