/**
 * Isolated route tree for Cluvik Social Manager.
 * Mounted at `/social-manager/*` from the top-level AppRoutes.
 */
import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import SocialManagerLayout from './components/SocialManagerLayout';
import HomePage from './pages/HomePage';
import ContentStudioPage from './pages/ContentStudioPage';
import CalendarPage from './pages/CalendarPage';
import ConnectionsPage from './pages/ConnectionsPage';
import InboxPage from './pages/InboxPage';
import PostsPage from './pages/PostsPage';
import TrendsPage from './pages/TrendsPage';
import AdsOverviewPage from './pages/ads/AdsOverviewPage';
import CampaignsPage from './pages/ads/CampaignsPage';
import { AdGroupsPage, AdsListPage, CreativesPage, AudiencesPage, AdLeadsPage, RulesPage } from './pages/ads/AdsListsPages';
import OrganicOverviewPage from './pages/analytics/OrganicOverviewPage';
import {
  PaidOverviewPage, PlatformComparisonPage, ContentPerformancePage,
  EngagementPage, SentimentPage, AttributionPage,
} from './pages/analytics/AnalyticsPages';
import {
  ReportsPage, DashboardsPage, ApprovalsPage, AutomationsPage,
  MediaPage, SocialLeadsPage, SettingsPage,
} from './pages/MiscPages';

const SocialManagerRoutes = () => (
  <Routes>
    <Route element={<SocialManagerLayout />}>
      <Route index element={<HomePage />} />
      <Route path="studio" element={<ContentStudioPage />} />
      <Route path="calendar" element={<CalendarPage />} />
      <Route path="connections" element={<ConnectionsPage />} />
      <Route path="inbox" element={<InboxPage />} />
      <Route path="posts" element={<PostsPage />} />
      <Route path="trends" element={<TrendsPage />} />

      {/* Ads */}
      <Route path="ads" element={<AdsOverviewPage />} />
      <Route path="ads/campaigns" element={<CampaignsPage />} />
      <Route path="ads/ad-groups" element={<AdGroupsPage />} />
      <Route path="ads/ads" element={<AdsListPage />} />
      <Route path="ads/creatives" element={<CreativesPage />} />
      <Route path="ads/audiences" element={<AudiencesPage />} />
      <Route path="ads/leads" element={<AdLeadsPage />} />
      <Route path="ads/rules" element={<RulesPage />} />

      {/* Analytics */}
      <Route path="analytics/organic" element={<OrganicOverviewPage />} />
      <Route path="analytics/paid" element={<PaidOverviewPage />} />
      <Route path="analytics/platforms" element={<PlatformComparisonPage />} />
      <Route path="analytics/content" element={<ContentPerformancePage />} />
      <Route path="analytics/engagement" element={<EngagementPage />} />
      <Route path="analytics/sentiment" element={<SentimentPage />} />
      <Route path="analytics/attribution" element={<AttributionPage />} />

      {/* Misc */}
      <Route path="reports" element={<ReportsPage />} />
      <Route path="dashboards" element={<DashboardsPage />} />
      <Route path="approvals" element={<ApprovalsPage />} />
      <Route path="automations" element={<AutomationsPage />} />
      <Route path="media" element={<MediaPage />} />
      <Route path="leads" element={<SocialLeadsPage />} />
      <Route path="settings" element={<SettingsPage />} />

      <Route path="*" element={<Navigate to="/social-manager" replace />} />
    </Route>
  </Routes>
);

export default SocialManagerRoutes;
