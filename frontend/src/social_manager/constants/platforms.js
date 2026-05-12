/**
 * Cluvik Social Manager — shared constants.
 *
 * Centralised platform/provider catalogue so platform badges, colours
 * and labels stay consistent across every page in the module.
 */
import {
  Facebook, Instagram, Linkedin, Twitter, Youtube, Music2,
} from 'lucide-react';

export const PLATFORMS = {
  facebook:  { key: 'facebook',  name: 'Facebook',  color: '#1877F2', Icon: Facebook   },
  instagram: { key: 'instagram', name: 'Instagram', color: '#E4405F', Icon: Instagram  },
  linkedin:  { key: 'linkedin',  name: 'LinkedIn',  color: '#0A66C2', Icon: Linkedin   },
  x:         { key: 'x',         name: 'X',         color: '#000000', Icon: Twitter    },
  youtube:   { key: 'youtube',   name: 'YouTube',   color: '#FF0000', Icon: Youtube    },
  tiktok:    { key: 'tiktok',    name: 'TikTok',    color: '#010101', Icon: Music2     },
};

export const PROVIDERS = {
  meta:     { key: 'meta',     name: 'Meta',     subtext: 'Facebook + Instagram', color: '#1877F2' },
  google:   { key: 'google',   name: 'Google',   subtext: 'YouTube + Google Ads', color: '#EA4335' },
  linkedin: { key: 'linkedin', name: 'LinkedIn', subtext: 'Company pages',        color: '#0A66C2' },
  tiktok:   { key: 'tiktok',   name: 'TikTok',   subtext: 'Business accounts',    color: '#010101' },
  x:        { key: 'x',        name: 'X',        subtext: 'Twitter / X Business', color: '#000000' },
};

export const STATUS_TONES = {
  active:          'bg-emerald-50 text-emerald-700 border-emerald-200',
  scheduled:       'bg-blue-50 text-blue-700 border-blue-200',
  published:       'bg-emerald-50 text-emerald-700 border-emerald-200',
  draft:           'bg-slate-100 text-slate-600 border-slate-200',
  paused:          'bg-amber-50 text-amber-700 border-amber-200',
  completed:       'bg-indigo-50 text-indigo-700 border-indigo-200',
  failed:          'bg-rose-50 text-rose-700 border-rose-200',
  needs_approval:  'bg-violet-50 text-violet-700 border-violet-200',
  rejected:        'bg-rose-50 text-rose-700 border-rose-200',
  connected:       'bg-emerald-50 text-emerald-700 border-emerald-200',
  needs_reauth:    'bg-amber-50 text-amber-700 border-amber-200',
  error:           'bg-rose-50 text-rose-700 border-rose-200',
  syncing:         'bg-blue-50 text-blue-700 border-blue-200',
};
