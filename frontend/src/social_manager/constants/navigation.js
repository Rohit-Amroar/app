/** Social Manager sidebar navigation tree. */
import {
  Home, Calendar, PenSquare, FileText, Inbox, TrendingUp, Megaphone,
  BarChart3, ClipboardList, LayoutDashboard, Image as ImageIcon,
  CheckSquare, Workflow, UserPlus, Settings,
  Target, Layers, Boxes, Sparkles, Users, MousePointerClick,
  Activity, Smile, Link2,
} from 'lucide-react';

export const NAV = [
  { key: 'home',         label: 'Home',          icon: Home,           path: '/social-manager' },
  { key: 'calendar',     label: 'Calendar',      icon: Calendar,       path: '/social-manager/calendar' },
  { key: 'studio',       label: 'Content Studio',icon: PenSquare,      path: '/social-manager/studio' },
  { key: 'posts',        label: 'Posts',         icon: FileText,       path: '/social-manager/posts' },
  { key: 'inbox',        label: 'Inbox',         icon: Inbox,          path: '/social-manager/inbox',     badge: 'new' },
  { key: 'trends',       label: 'Trends',        icon: TrendingUp,     path: '/social-manager/trends' },
  {
    key: 'ads', label: 'Ads', icon: Megaphone,
    children: [
      { key: 'ads-overview',   label: 'Overview',   icon: BarChart3,        path: '/social-manager/ads' },
      { key: 'ads-campaigns',  label: 'Campaigns',  icon: Target,           path: '/social-manager/ads/campaigns' },
      { key: 'ads-adgroups',   label: 'Ad Groups',  icon: Layers,           path: '/social-manager/ads/ad-groups' },
      { key: 'ads-ads',        label: 'Ads',        icon: Boxes,            path: '/social-manager/ads/ads' },
      { key: 'ads-creatives',  label: 'Creatives',  icon: Sparkles,         path: '/social-manager/ads/creatives' },
      { key: 'ads-audiences',  label: 'Audiences',  icon: Users,            path: '/social-manager/ads/audiences' },
      { key: 'ads-leads',      label: 'Leads',      icon: MousePointerClick,path: '/social-manager/ads/leads' },
      { key: 'ads-rules',      label: 'Rules',      icon: Activity,         path: '/social-manager/ads/rules' },
    ],
  },
  {
    key: 'analytics', label: 'Analytics', icon: BarChart3,
    children: [
      { key: 'an-organic',    label: 'Organic Overview',    icon: Activity, path: '/social-manager/analytics/organic' },
      { key: 'an-paid',       label: 'Paid Overview',       icon: Target,   path: '/social-manager/analytics/paid' },
      { key: 'an-platforms',  label: 'Platform Comparison', icon: Layers,   path: '/social-manager/analytics/platforms' },
      { key: 'an-content',    label: 'Content Performance', icon: FileText, path: '/social-manager/analytics/content' },
      { key: 'an-engagement', label: 'Engagement',          icon: Activity, path: '/social-manager/analytics/engagement' },
      { key: 'an-sentiment',  label: 'Sentiment',           icon: Smile,    path: '/social-manager/analytics/sentiment' },
      { key: 'an-attribution',label: 'Lead Attribution',    icon: UserPlus, path: '/social-manager/analytics/attribution' },
    ],
  },
  { key: 'reports',      label: 'Reports',      icon: ClipboardList,   path: '/social-manager/reports' },
  { key: 'dashboards',   label: 'Dashboards',   icon: LayoutDashboard, path: '/social-manager/dashboards' },
  { key: 'media',        label: 'Media Library',icon: ImageIcon,       path: '/social-manager/media' },
  { key: 'approvals',    label: 'Approvals',    icon: CheckSquare,     path: '/social-manager/approvals' },
  { key: 'automations',  label: 'Automations',  icon: Workflow,        path: '/social-manager/automations' },
  { key: 'leads',        label: 'Social Leads', icon: UserPlus,        path: '/social-manager/leads' },
  { key: 'connections',  label: 'Connections',  icon: Link2,           path: '/social-manager/connections' },
  { key: 'settings',     label: 'Settings',     icon: Settings,        path: '/social-manager/settings' },
];
