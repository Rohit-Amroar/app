/**
 * Trends — discover what's hot across networks.
 */
import React, { useEffect, useState } from 'react';
import { Flame, TrendingUp, TrendingDown, Hash } from 'lucide-react';
import { socialApi } from '../services/socialApi';
import {
  PageContainer, PageHeader, SectionCard, PlatformBadgeStack, formatNumber, LoadingGrid,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';

const TrendsPage = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => { socialApi.trends().then((r) => setItems(r.items || [])).finally(() => setLoading(false)); }, []);

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Trends"
        title="What's trending right now"
        description="Live signals from the platforms you've connected — volume, growth and platform breakdown."
      />

      {loading ? <LoadingGrid rows={6} /> : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3" data-testid="trends-grid">
          {items.map((t, i) => {
            const up = t.growth_pct >= 0;
            return (
              <div key={t.id} className="bg-white rounded-2xl border border-slate-200 p-4 hover:shadow-md transition relative overflow-hidden">
                <div className="absolute -top-6 -right-6 w-24 h-24 rounded-full bg-gradient-to-br from-violet-100 to-fuchsia-100 opacity-50" />
                <div className="relative">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-[10px] font-bold text-violet-600 uppercase tracking-widest">#{i + 1}</span>
                      <h3 className="text-base font-bold text-slate-900 mt-1 flex items-center gap-1.5">
                        <Hash className="w-4 h-4 text-violet-500" />
                        {t.label}
                      </h3>
                    </div>
                    <div className={`flex items-center gap-1 text-xs font-bold ${up ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {up ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                      {Math.abs(t.growth_pct)}%
                    </div>
                  </div>
                  <div className="text-2xl font-bold text-slate-900 mt-3 tabular-nums">{formatNumber(t.volume)}</div>
                  <div className="text-[11px] text-slate-500">mentions in last 24h</div>
                  <div className="flex items-center justify-between mt-3">
                    <PlatformBadgeStack platforms={t.platforms} />
                    <Button variant="ghost" size="sm" className="text-xs h-7 text-violet-600 hover:text-violet-700">
                      <Flame className="w-3 h-3 mr-1" /> Ride this
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </PageContainer>
  );
};

export default TrendsPage;
