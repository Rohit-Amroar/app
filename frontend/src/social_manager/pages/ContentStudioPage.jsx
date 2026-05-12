/**
 * Content Studio — post composer.
 *  - Left: rich editor with platform multi-select, media uploader,
 *    schedule picker, tags. Saves drafts (mock) via API.
 *  - Right: live multi-platform preview cards.
 */
import React, { useState, useMemo } from 'react';
import {
  Image as ImageIcon, Smile, Hash, Calendar as CalendarIcon, Clock,
  Send, Save, Sparkles, Heart, MessageCircle, Share2, Bookmark,
  AtSign, ChevronDown,
} from 'lucide-react';
import { toast } from 'sonner';
import { socialApi } from '../services/socialApi';
import { PLATFORMS } from '../constants/platforms';
import {
  PageContainer, PageHeader, SectionCard, PlatformBadge,
} from '../components/Primitives';
import { Button } from '../../components/ui/button';
import { Textarea } from '../../components/ui/textarea';
import { Input } from '../../components/ui/input';
import { Label } from '../../components/ui/label';
import { Badge } from '../../components/ui/badge';

const AI_SUGGESTIONS = [
  "🚀 Big news! Our newest AI-powered automations engine drops next week — built to save your reps 12+ hours every single week.",
  "📊 We crunched the numbers: teams using Cluvik close deals 28% faster. Here's how →",
  "💡 Pro tip: stop manually copying form data into your CRM. Web-to-Lead does it instantly. ⚡",
];

const Preview = ({ platform, content, mediaPreview, author = 'Cluvik CRM' }) => {
  if (platform === 'instagram') {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden">
        <div className="flex items-center gap-2 px-3 py-2 border-b border-slate-100">
          <div className="w-7 h-7 rounded-full bg-gradient-to-tr from-yellow-400 via-pink-500 to-purple-600 p-0.5">
            <div className="bg-white rounded-full w-full h-full flex items-center justify-center text-[10px] font-bold">CL</div>
          </div>
          <div className="text-xs font-semibold flex-1">@cluvik.crm</div>
          <PlatformBadge platform="instagram" />
        </div>
        {mediaPreview && <img src={mediaPreview} alt="" className="w-full aspect-square object-cover" />}
        <div className="px-3 py-2 flex items-center gap-3 text-slate-700">
          <Heart className="w-5 h-5" /><MessageCircle className="w-5 h-5" /><Share2 className="w-5 h-5" />
          <Bookmark className="w-5 h-5 ml-auto" />
        </div>
        <div className="px-3 pb-3 text-xs"><strong>@cluvik.crm</strong> {content || '✨ Your caption appears here…'}</div>
      </div>
    );
  }
  if (platform === 'linkedin') {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-9 h-9 rounded bg-blue-700 text-white flex items-center justify-center text-xs font-bold">CL</div>
          <div>
            <div className="text-xs font-semibold">{author}</div>
            <div className="text-[10px] text-slate-500">B2B SaaS · 2 min</div>
          </div>
          <PlatformBadge platform="linkedin" />
        </div>
        <p className="text-sm text-slate-700 whitespace-pre-wrap">{content || 'Your post text appears here…'}</p>
        {mediaPreview && <img src={mediaPreview} alt="" className="w-full mt-3 rounded-lg" />}
      </div>
    );
  }
  if (platform === 'x') {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="flex items-start gap-2">
          <div className="w-9 h-9 rounded-full bg-black text-white flex items-center justify-center text-xs font-bold shrink-0">CL</div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-1 text-xs">
              <strong>Cluvik CRM</strong> <span className="text-slate-500">@cluvikcrm</span>
              <PlatformBadge platform="x" />
            </div>
            <p className="text-sm text-slate-700 mt-1 whitespace-pre-wrap">{content || 'What is happening?'}</p>
            {mediaPreview && <img src={mediaPreview} alt="" className="w-full mt-3 rounded-2xl" />}
          </div>
        </div>
      </div>
    );
  }
  // Facebook fallback
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-center gap-2 mb-2">
        <div className="w-9 h-9 rounded-full bg-blue-600 text-white flex items-center justify-center text-xs font-bold">CL</div>
        <div className="text-xs">
          <strong>{author}</strong>
          <div className="text-slate-500 text-[10px]">Just now · 🌐</div>
        </div>
        <PlatformBadge platform={platform} />
      </div>
      <p className="text-sm text-slate-700 whitespace-pre-wrap">{content || 'Your post text appears here…'}</p>
      {mediaPreview && <img src={mediaPreview} alt="" className="w-full mt-3 rounded-lg" />}
    </div>
  );
};

const ContentStudioPage = () => {
  const [content, setContent] = useState('');
  const [platforms, setPlatforms] = useState(['linkedin', 'instagram', 'x']);
  const [media, setMedia] = useState(null);
  const [scheduledAt, setScheduledAt] = useState('');
  const [tags, setTags] = useState('#launch #ai');
  const [submitting, setSubmitting] = useState(false);

  const togglePlatform = (key) => {
    setPlatforms((p) => (p.includes(key) ? p.filter((x) => x !== key) : [...p, key]));
  };

  const charLimit = useMemo(() => (platforms.includes('x') ? 280 : 2200), [platforms]);
  const overLimit = content.length > charLimit;

  const handleSubmit = async (mode) => {
    if (!content.trim()) {
      toast.error('Post cannot be empty');
      return;
    }
    if (overLimit) {
      toast.error(`Content exceeds ${charLimit} char limit`);
      return;
    }
    setSubmitting(true);
    try {
      await socialApi.createPost({
        title: content.split('\n')[0].slice(0, 60),
        body: content,
        platforms,
        status: mode === 'schedule' ? 'scheduled' : mode === 'approval' ? 'needs_approval' : 'draft',
        scheduled_at: scheduledAt || new Date().toISOString(),
        tags: tags.split(/\s+/).filter(Boolean),
        media: media ? [{ type: 'image', url: media }] : [],
      });
      toast.success(mode === 'schedule' ? 'Scheduled successfully' : mode === 'approval' ? 'Sent for approval' : 'Draft saved');
      setContent('');
      setMedia(null);
    } catch {
      toast.error('Failed to save');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PageContainer className="!max-w-[1400px]">
      <PageHeader
        eyebrow="Content Studio"
        title="Compose, schedule & ship"
        description="Craft a single post and adapt it across every platform with a live preview."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => handleSubmit('draft')} disabled={submitting} data-testid="studio-save-draft">
              <Save className="w-4 h-4 mr-1.5" /> Save draft
            </Button>
            <Button variant="outline" size="sm" onClick={() => handleSubmit('approval')} disabled={submitting} data-testid="studio-request-approval">
              Request approval
            </Button>
            <Button size="sm" onClick={() => handleSubmit('schedule')} disabled={submitting} className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white" data-testid="studio-schedule">
              <Send className="w-4 h-4 mr-1.5" /> Schedule
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* LEFT — composer */}
        <div className="xl:col-span-7 space-y-4">
          <SectionCard
            title="Compose"
            action={
              <div className="flex items-center gap-1.5 text-xs">
                <Sparkles className="w-3.5 h-3.5 text-violet-500" />
                <span className="text-slate-500">AI Assist ON</span>
              </div>
            }
          >
            <div>
              <Label className="text-xs text-slate-700 mb-2 block">Publish to</Label>
              <div className="flex flex-wrap gap-2 mb-4">
                {Object.values(PLATFORMS).map((p) => {
                  const active = platforms.includes(p.key);
                  const Icon = p.Icon;
                  return (
                    <button
                      key={p.key}
                      onClick={() => togglePlatform(p.key)}
                      className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                        active
                          ? 'border-violet-300 bg-violet-50 text-violet-700'
                          : 'border-slate-200 bg-white text-slate-500 hover:border-slate-300'
                      }`}
                      data-testid={`studio-platform-${p.key}`}
                    >
                      <span className="w-4 h-4 rounded-md flex items-center justify-center text-white" style={{ backgroundColor: p.color }}>
                        <Icon className="w-2.5 h-2.5" />
                      </span>
                      {p.name}
                    </button>
                  );
                })}
              </div>

              <Textarea
                placeholder="What's on your mind? Tag, mention, drop your boldest take…"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={7}
                className="resize-none border-slate-200 focus-visible:ring-violet-300 text-sm"
                data-testid="studio-textarea"
              />
              <div className="flex items-center justify-between text-[11px] mt-2">
                <div className="flex items-center gap-3">
                  <button className="text-slate-500 hover:text-violet-600 inline-flex items-center gap-1"><Smile className="w-3.5 h-3.5" /> Emoji</button>
                  <button className="text-slate-500 hover:text-violet-600 inline-flex items-center gap-1"><Hash className="w-3.5 h-3.5" /> Hashtags</button>
                  <button className="text-slate-500 hover:text-violet-600 inline-flex items-center gap-1"><AtSign className="w-3.5 h-3.5" /> Mention</button>
                </div>
                <span className={`tabular-nums font-medium ${overLimit ? 'text-rose-600' : 'text-slate-400'}`}>{content.length}/{charLimit}</span>
              </div>
            </div>

            <div className="mt-5 grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs text-slate-700 mb-2 block">Media</Label>
                <button
                  type="button"
                  onClick={() => setMedia(`https://picsum.photos/seed/studio${Date.now()}/600/600`)}
                  className="w-full h-24 rounded-xl border-2 border-dashed border-slate-200 flex items-center justify-center gap-2 text-xs text-slate-500 hover:border-violet-300 hover:text-violet-600 transition"
                  data-testid="studio-add-media"
                >
                  <ImageIcon className="w-4 h-4" />
                  {media ? 'Replace image (mock)' : 'Add image (mock)'}
                </button>
              </div>
              <div>
                <Label className="text-xs text-slate-700 mb-2 block">Schedule for</Label>
                <Input
                  type="datetime-local"
                  value={scheduledAt}
                  onChange={(e) => setScheduledAt(e.target.value)}
                  className="h-10 border-slate-200"
                  data-testid="studio-schedule-input"
                />
                <div className="text-[11px] text-slate-500 mt-1 inline-flex items-center gap-1">
                  <Clock className="w-3 h-3" /> Asia/Kolkata · or leave blank for immediate
                </div>
              </div>
            </div>

            <div className="mt-4">
              <Label className="text-xs text-slate-700 mb-2 block">Hashtags & tags</Label>
              <Input
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="#launch #ai #cluvik"
                className="h-9 border-slate-200"
                data-testid="studio-tags"
              />
            </div>
          </SectionCard>

          <SectionCard title="✨ AI suggestions">
            <div className="space-y-2">
              {AI_SUGGESTIONS.map((s, i) => (
                <button
                  key={i}
                  onClick={() => setContent(s)}
                  className="block w-full text-left text-xs text-slate-700 p-3 rounded-lg border border-slate-200 hover:border-violet-300 hover:bg-violet-50/50 transition"
                  data-testid={`studio-ai-suggestion-${i}`}
                >
                  {s}
                </button>
              ))}
            </div>
          </SectionCard>
        </div>

        {/* RIGHT — preview */}
        <div className="xl:col-span-5 space-y-3">
          <div className="flex items-center justify-between mb-1 px-1">
            <span className="text-xs font-semibold text-slate-700 uppercase tracking-wider">Live preview</span>
            <Badge variant="secondary" className="bg-violet-100 text-violet-700 border-0 text-[10px]">{platforms.length} platforms</Badge>
          </div>
          {platforms.length === 0 && (
            <div className="text-center text-sm text-slate-500 py-12 border border-dashed border-slate-200 rounded-2xl">
              Select at least one platform to see a preview.
            </div>
          )}
          <div className="space-y-3 max-h-[calc(100vh-220px)] overflow-y-auto pr-1" data-testid="studio-previews">
            {platforms.map((p) => (
              <Preview key={p} platform={p} content={content} mediaPreview={media} />
            ))}
          </div>
        </div>
      </div>
    </PageContainer>
  );
};

export default ContentStudioPage;
