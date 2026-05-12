/**
 * AppRoutes - Centralized routing configuration
 * Extracted from App.js to improve maintainability
 */
import React from 'react';
import { Routes, Route, Navigate, useParams } from 'react-router-dom';

// Admin Module (Isolated Super Admin Portal)
import { AdminRoutes } from '../modules/admin';

// Phase 6 — canonical AppAccessGate (silently falls back to legacy ModuleGate
// internally when the canonical shell endpoint is unavailable).
import AppAccessGate from '../platform/components/AppAccessGate';
import AccessPendingPage from '../platform/pages/AccessPendingPage';
import { resolveLandingRoute } from '../platform/utils/appRouteMap';

// Module context for dynamic catch-all redirect
import ModuleContext from '../context/ModuleContext';

/**
 * LegacyRouteRedirect - Redirects old /:objectName/:recordId/view to /crm/:objectName/:recordId
 * This component handles legacy URLs and redirects them to the new CRM routes
 */
const LegacyRouteRedirect = () => {
  const { objectName, recordId } = useParams();
  return <Navigate to={`/crm/${objectName}/${recordId}`} replace />;
};

// Form Builder Components
import FormBuilderPage from '../modules/form-builder/pages/FormBuilderPage';
import FormEditorPro from '../modules/form-builder/pages/FormEditorPro';
import FormSubmissions from '../modules/form-builder/pages/FormSubmissions';
import PublicFormViewPro from '../modules/form-builder/pages/PublicFormViewPro';
import WebToLeadGenerator from '../modules/form-builder/pages/WebToLeadGenerator';

// Flow Builder Components
import FlowListPage from '../pages/FlowBuilder/FlowListPage';
import FlowEditorPage from '../pages/FlowBuilder/FlowEditorPage';
import FlowInfoPage from '../pages/FlowBuilder/FlowInfoPage';
import ChooseAutomationType from '../pages/FlowBuilder/ChooseAutomationType';
import ChooseScreenFlowMode from '../pages/FlowBuilder/ChooseScreenFlowMode';
import ScreenFlowRunner from '../pages/FlowBuilder/ScreenFlowRunner';

// Data Operations - Import/Export Builder
import ImportWizard from '../pages/Setup/ImportBuilder/ImportWizard';
import ExportWizard from '../pages/Setup/ExportBuilder/ExportWizard';
import ExportBuilderIndex from '../pages/Setup/ExportBuilder/index';
import JobList from '../pages/Setup/Jobs/JobList';
import ImportJobDetail from '../pages/Setup/Jobs/ImportJobDetail';
import ExportJobDetail from '../pages/Setup/Jobs/ExportJobDetail';

// Chatbot Manager
import ChatbotDashboard from '../chatbot-manager/pages/ChatbotDashboard';
import BotWizard from '../chatbot-manager/pages/BotWizardNew';
import BotStudioPage from '../chatbot-manager/pages/BotStudioPage';
import AnalyticsDashboard from '../chatbot-manager/pages/AnalyticsDashboard';
import DocFlowDashboard from '../docflow/pages/DocFlowDashboard';
import TemplateEditor from '../docflow/pages/TemplateEditor';
import PublicDocumentView from '../docflow/pages/PublicDocumentViewEnhanced';
import GenerateDocumentWizard from '../docflow/pages/GenerateDocumentWizard';
import DocumentDetailPage from '../docflow/pages/DocumentDetailPage';
import PackageDetailPage from '../docflow/pages/PackageDetailPage';
import CreatePackagePage from '../docflow/pages/CreatePackagePage';
import SendPackagePage from '../docflow/pages/SendPackagePage';
import RunDetailPage from '../docflow/pages/RunDetailPage';
import PackagePublicView from '../docflow/pages/PackagePublicView';
import PackagePublicLinkView from '../docflow/pages/PackagePublicLinkView';

// Booking Module
import ServicesPage from '../booking/pages/ServicesPage';

// Record Inspector (Admin Utility) - Rendered globally, uses route detection
import RecordInspector from '../components/record/RecordInspector';
import StaffPage from '../booking/pages/StaffPage';
import CalendarPage from '../booking/pages/CalendarPage';
import DashboardPage from '../booking/pages/DashboardPage';
import BookingsPage from '../booking/pages/BookingsPage';
import PublicBooking from '../booking/pages/PublicBooking';
import WidgetGenerator from '../booking/pages/WidgetGenerator';
import ManageBooking from '../booking/pages/ManageBooking';

// Task Manager Module
import TaskManagerModule from '../task-manager';

// Survey Builder V2
import SurveyList from '../survey-builder-v2/pages/SurveyList';
import SurveyBuilder from '../survey-builder-v2/pages/SurveyBuilder';
import SurveyResponses from '../survey-builder-v2/pages/SurveyResponses';
import ResponseViewer from '../survey-builder-v2/pages/ResponseViewer';
import SurveyAnalytics from '../survey-builder-v2/pages/SurveyAnalytics';
import PublicSurveyView from '../survey-builder-v2/pages/PublicSurveyView';

// CRM Platform
import CRMPlatformPage from '../crm_platform/pages/CRMPlatformPage';
import ObjectManagerPage from '../crm_platform/pages/ObjectManagerPage';
import ObjectManagerListPage from '../crm_platform/pages/ObjectManagerListPage';
import ObjectManagerDetailPage from '../crm_platform/pages/ObjectManagerDetailPage';
import LightningPageBuilderPage from '../crm_platform/lightning_builder/pages/LightningPageBuilderPage';

// App Manager - Page Builder & Admin Pages
import { PageBuilder } from '../crm_platform/app_manager/page_builder';
import AppManagerListPage from '../crm_platform/app_manager/pages/AppManagerListPage';
import AppDetailPage from '../crm_platform/app_manager/pages/AppDetailPage';

// Email Templates Module
import EmailTemplatesPage from '../modules/email_templates/EmailTemplatesPage';
import EmailManagerPage from '../modules/email_templates/EmailManagerPage';

// Phase 1: User Management Pages
import AcceptInvitePage from '../auth-pages/AcceptInvitePage';
import ForgotPasswordPage from '../auth-pages/ForgotPasswordPage';
import ResetPasswordPage from '../auth-pages/ResetPasswordPage';
import UsersPage from '../setup/pages/UsersPage';
// Round 2 / Batch A — new platform pages.
import UserManagementPage from '../platform/pages/UserManagementPage';
import PermissionManagerPage from '../platform/pages/PermissionManagerPage';
// Round 2 / Batch B — App Manager redesign.
import AppManagerPage from '../platform/pages/AppManagerPage';
// Round 2 / Batch C — Quotas page.
import QuotasPage from '../platform/pages/QuotasPage';
// Round 2 / Batch D — Data Operations Hub.
import DataOpsHubPage from '../pages/Setup/DataOps/DataOpsHubPage';
// Round 2 / Batch B — Global Header (mounted inside Router so it can use useNavigate/useLocation).
import GlobalHeader from '../platform/components/GlobalHeader';
import UserDetailPage from '../pages/UserDetailPage';
import RBACMigrationPage from '../pages/RBACMigrationPage';

// Step 5: Security Center Module
import SecurityCenterPage from '../modules/security-center/pages/SecurityCenterPage';

// Feb 2026 — Access & Security IA reorg: Permission Sets + Effective
// Access live at the top level of Setup, NOT inside Security Center.
import PermissionSetsList from '../modules/security-center/pages/PermissionSetsList';
import PermissionSetDetail from '../modules/security-center/pages/PermissionSetDetail';
import PermissionSetEditor from '../modules/security-center/pages/PermissionSetEditor';
import AssignPermissionSet from '../modules/security-center/pages/AssignPermissionSet';
import EffectiveAccessView from '../pages/Setup/security-center/EffectiveAccessView';
import AccessSecurityShell from '../components/access-security/AccessSecurityShell';

// Phase 7: Roles Module
import { RolesHierarchyPage } from '../modules/roles';

// Phase 8: Sharing Module
import { SharingSettingsPage } from '../modules/sharing';

// Phase 9: Field Security Module
import { FieldPermissionsPage } from '../modules/field-security';

// Phase 10: Groups & Queues Module
import { GroupsPage } from '../modules/groups';
import { QueuesPage } from '../modules/queues';

// Phase 11: Sharing Rules Module
import { SharingRulesPage } from '../modules/sharing-rules';

// Phase 12: Access Bundles Module (also used for Permission Bundles)
import { AccessBundlesPage } from '../modules/access-bundles';

// License Module
import { LicensePlansPage } from '../modules/license';

// Company Information
// CompanyInfoPage is rendered inside SetupPage, not as a standalone route

// Schema Builder Module (Isolated Admin Module)
import SchemaBuilderPage from '../schema-builder/pages/SchemaBuilderPage';
import SchemaPreviewPage from '../schema-builder/pages/SchemaPreviewPage';

// File Manager Module
import { FileManagerPage } from '../features/file-manager';
import FileManagerAdminPage from '../features/file-manager/pages/FileManagerAdminPage';

// Search Configuration Module
import { SearchMetadataAdminPage } from '../features/search-config';

// Notifications Module
import { NotificationPreferencesPage } from '../modules/notifications';

// Import components defined in App.js
import {
  ProtectedRoute,
  RootRouteHandler,
  AuthForm,
} from '../App';

// Import SetupPage from its own file
import SetupPage from '../pages/Setup/SetupPage';

// Import Connections Page
// import ConnectionsPage from '../pages/Setup/connections/ConnectionsPage'; 
// Import Billing Page
import BillingPage from '../pages/Setup/BillingPage';

// Import Search Results Page
import SearchResultsPage from '../pages/SearchResultsPage';

// Cluvik Social Manager (isolated module)
import SocialManagerRoutes from '../social_manager/SocialManagerRoutes';

/**
 * Application Routes Component
 * Contains all route definitions
 */
const AppRoutes = () => {
  return (
    <>
    <GlobalHeader />
    <Routes>
      {/* Super Admin Portal Routes - Completely isolated */}
      <Route path="/admin/*" element={<AdminRoutes />} />

      {/* Cluvik Social Manager - Isolated module */}
      <Route path="/social-manager/*" element={
        <ProtectedRoute>
          <SocialManagerRoutes />
        </ProtectedRoute>
      } />

      {/* Public route - NO authentication required */}
      <Route path="/form/:formId" element={<PublicFormViewPro />} />

      <Route path="/auth" element={<AuthForm />} />
      <Route path="/login" element={<AuthForm />} />
      <Route path="/" element={
        <ProtectedRoute>
          <RootRouteHandler />
        </ProtectedRoute>
      } />
      <Route path="/setup" element={
        <ProtectedRoute>
          <SetupPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/*" element={
        <ProtectedRoute>
          <SetupPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/users" element={
        <ProtectedRoute>
          <UsersPage />
        </ProtectedRoute>
      } />
      {/* Round 2 / Batch A — new platform pages (additive, do not replace legacy /setup/users). */}
      <Route path="/setup/user-management" element={
        <ProtectedRoute>
          <UserManagementPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/permission-manager" element={
        <ProtectedRoute>
          <PermissionManagerPage />
        </ProtectedRoute>
      } />
      {/* Round 2 / Batch B — App Manager (per-user app customisation). */}
      <Route path="/setup/app-manager" element={
        <ProtectedRoute>
          <AppManagerPage />
        </ProtectedRoute>
      } />
      {/* Round 2 / Batch C — Quotas & Usage. */}
      <Route path="/setup/quotas" element={
        <ProtectedRoute>
          <QuotasPage />
        </ProtectedRoute>
      } />
      <Route path="/users/:userId" element={
        <ProtectedRoute>
          <UserDetailPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/rbac-migration" element={
        <ProtectedRoute>
          <RBACMigrationPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/security-center/*" element={
        <ProtectedRoute>
          <SecurityCenterPage />
        </ProtectedRoute>
      } />
      {/* Feb 2026 — Top-level Access & Security routes (moved out of
          Security Center per Salesforce-style IA). Legacy URLs under
          /setup/security-center/permission-sets still work via the
          backward-compat handler in SecurityCenterPage. */}
      <Route path="/setup/permission-sets" element={
        <ProtectedRoute>
          <AccessSecurityShell title="Permission Sets" description="Capability grants — control what users can do.">
            <PermissionSetsList />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/permission-sets/new" element={
        <ProtectedRoute>
          <AccessSecurityShell title="New Permission Set" description="Define a new capability grant.">
            <PermissionSetEditor />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/permission-sets/assign" element={
        <ProtectedRoute>
          <AccessSecurityShell title="Assign Permission Set" description="Grant permission sets to users or bundles.">
            <AssignPermissionSet />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/permission-sets/:permissionSetId/edit" element={
        <ProtectedRoute>
          <AccessSecurityShell title="Edit Permission Set" description="Modify a permission set's capabilities.">
            <PermissionSetEditor />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/permission-sets/:permissionSetId" element={
        <ProtectedRoute>
          <AccessSecurityShell title="Permission Set" description="View capability details.">
            <PermissionSetDetail />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/effective-access" element={
        <ProtectedRoute>
          <AccessSecurityShell title="Effective Access" description="See the calculated permissions for each user across roles + permission sets.">
            <EffectiveAccessView />
          </AccessSecurityShell>
        </ProtectedRoute>
      } />
      <Route path="/setup/roles-hierarchy" element={
        <ProtectedRoute>
          <RolesHierarchyPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/public-groups" element={
        <ProtectedRoute>
          <GroupsPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/queues" element={
        <ProtectedRoute>
          <QueuesPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/sharing-settings" element={
        <ProtectedRoute>
          <SharingSettingsPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/sharing-rules" element={
        <ProtectedRoute>
          <SharingRulesPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/access-bundles" element={
        <ProtectedRoute>
          <AccessBundlesPage />
        </ProtectedRoute>
      } />
      {/* Permission Bundles - alias for Access Bundles with new naming */}
      <Route path="/setup/permission-bundles" element={
        <ProtectedRoute>
          <AccessBundlesPage />
        </ProtectedRoute>
      } />
      {/* License & Plans */}
      <Route path="/setup/license-plans" element={
        <ProtectedRoute>
          <LicensePlansPage />
        </ProtectedRoute>
      } />
      {/* Company Information - rendered inside SetupPage via wildcard */}
      <Route path="/setup/field-permissions/:roleId" element={
        <ProtectedRoute>
          <FieldPermissionsPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/email-templates" element={
        <ProtectedRoute>
          <EmailTemplatesPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/email-drafts" element={
        <ProtectedRoute>
          <EmailManagerPage />
        </ProtectedRoute>
      } />
      
      {/* Billing / Plans Page */}
      <Route path="/setup/billing" element={
        <ProtectedRoute>
          <BillingPage />
        </ProtectedRoute>
      } />
      
      {/* Schema Builder Module (Isolated Admin Module) */}
      <Route path="/setup/schema-builder" element={
        <ProtectedRoute>
          <SchemaBuilderPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/schema-builder/preview" element={
        <ProtectedRoute>
          <SchemaPreviewPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/schema-builder/:objectId" element={
        <ProtectedRoute>
          <SchemaBuilderPage />
        </ProtectedRoute>
      } />
      
      {/* Search Configuration - Configure Search Metadata */}
      <Route path="/setup/features/configure-search" element={
        <ProtectedRoute>
          <SearchMetadataAdminPage />
        </ProtectedRoute>
      } />
      
      {/* Notification Configuration */}
      <Route path="/setup/notification-configuration" element={
        <ProtectedRoute>
          <NotificationPreferencesPage />
        </ProtectedRoute>
      } />
      
      {/* Data Operations - Import/Export Builder */}
      <Route path="/setup/data-operations" element={
        <ProtectedRoute>
          <DataOpsHubPage />
        </ProtectedRoute>
      } />
      <Route path="/setup/import-builder" element={
        <ProtectedRoute>
          <ImportWizard />
        </ProtectedRoute>
      } />
      <Route path="/setup/import-builder/:jobId" element={
        <ProtectedRoute>
          <ImportWizard />
        </ProtectedRoute>
      } />
      <Route path="/setup/export-builder" element={
        <ProtectedRoute>
          <ExportBuilderIndex />
        </ProtectedRoute>
      } />
      <Route path="/setup/export-builder/wizard" element={
        <ProtectedRoute>
          <ExportWizard />
        </ProtectedRoute>
      } />
      <Route path="/setup/export-builder/:jobId" element={
        <ProtectedRoute>
          <ExportWizard />
        </ProtectedRoute>
      } />
      <Route path="/setup/jobs" element={
        <ProtectedRoute>
          <JobList />
        </ProtectedRoute>
      } />
      <Route path="/setup/jobs/import/:jobId" element={
        <ProtectedRoute>
          <ImportJobDetail />
        </ProtectedRoute>
      } />
      <Route path="/setup/jobs/export/:jobId" element={
        <ProtectedRoute>
          <ExportJobDetail />
        </ProtectedRoute>
      } />
      
      {/* Phase 1: Public auth pages (no protection) */}
      <Route path="/accept-invite/:token" element={<AcceptInvitePage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password/:token" element={<ResetPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      
      {/* Legacy route redirect - /:objectName/:recordId/view -> /crm/:objectName/:recordId */}
      <Route path="/:objectName/:recordId/view" element={
        <LegacyRouteRedirect />
      } />
      
      <Route path="/flows" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <FlowListPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/form-builder" element={
        <ProtectedRoute>
          <AppAccessGate appCode="form_builder" legacyModuleCode="form_builder">
            <FormBuilderPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/form-builder/editor/:formId?" element={
        <ProtectedRoute>
          <AppAccessGate appCode="form_builder" legacyModuleCode="form_builder">
            <FormEditorPro />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/form-builder/submissions/:formId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="form_builder" legacyModuleCode="form_builder">
            <FormSubmissions />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/form-builder/web-to-lead" element={
        <ProtectedRoute>
          <AppAccessGate appCode="form_builder" legacyModuleCode="form_builder">
            <WebToLeadGenerator />
          </AppAccessGate>
        </ProtectedRoute>
      } />
     
      <Route path="/flows/new" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <ChooseAutomationType />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/flows/new/screen-mode" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <ChooseScreenFlowMode />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/flows/:flowId/edit" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <FlowEditorPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/flows/:flowId/info" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <FlowInfoPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/flows/:flowId/run" element={
        <ProtectedRoute>
          <AppAccessGate appCode="flow_builder" legacyModuleCode="flow_builder">
            <ScreenFlowRunner />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* Chatbot Manager Routes */}
      <Route path="/setup/chatbot-manager" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <ChatbotDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/chatbot-manager/create" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotStudioPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/chatbot-manager/edit/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotStudioPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/chatbot-manager/legacy-edit/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotWizard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/chatbot-manager/analytics/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <AnalyticsDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* DocFlow Routes */}
      <Route path="/setup/docflow" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <DocFlowDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/templates/new" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <TemplateEditor />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/templates/:templateId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <TemplateEditor />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/documents/generate" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <GenerateDocumentWizard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/documents/:id" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <DocumentDetailPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* Public DocFlow Routes (no auth) */}
      <Route path="/docflow/view/:token" element={<PublicDocumentView />} />
      <Route path="/docflow/package/:packageId/view/:token" element={<PackagePublicView />} />
      <Route path="/docflow/package/:packageId/public/:token" element={<PackagePublicLinkView />} />

      {/* Phase 4 — Top-level app routes (canonical gating via AppAccessGate) */}
      <Route path="/access-pending" element={
        <ProtectedRoute>
          <AccessPendingPage />
        </ProtectedRoute>
      } />
      <Route path="/docflow" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow">
            <DocFlowDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/chatbot" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <ChatbotDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/chatbot/create" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotStudioPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/chatbot/edit/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotStudioPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/chatbot/legacy-edit/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <BotWizard />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/chatbot/analytics/:botId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="chatbot" legacyModuleCode="chatbot_manager">
            <AnalyticsDashboard />
          </AppAccessGate>
        </ProtectedRoute>
      } />

      {/* DocFlow Package Routes */}
      <Route path="/setup/docflow/packages/create" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <CreatePackagePage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/packages/:packageId/send" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <SendPackagePage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/packages/:packageId/runs/:runId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <RunDetailPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/setup/docflow/packages/:packageId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="docflow" legacyModuleCode="docflow">
            <PackageDetailPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* Booking Routes */}
      <Route path="/booking" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <DashboardPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/booking/bookings" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <BookingsPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/booking/services" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <ServicesPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/booking/staff" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <StaffPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/booking/calendar" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <CalendarPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/booking/widget" element={
        <ProtectedRoute>
          <AppAccessGate appCode="booking" legacyModuleCode="booking">
            <WidgetGenerator />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* Public Booking Page (No Auth Required) */}
      <Route path="/booking/:tenantId" element={<PublicBooking />} />
      <Route path="/booking/manage/:bookingId" element={<ManageBooking />} />

      {/* CRM Platform Routes */}
      {/* Global Search Results Page */}
      <Route path="/search" element={
        <ProtectedRoute>
          <SearchResultsPage />
        </ProtectedRoute>
      } />
      
      {/* CRM Platform - Gated by crm module */}
      <Route path="/crm-platform" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <CRMPlatformPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* CRM Deep-link Routes - Object list and record views */}
      <Route path="/crm" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <CRMPlatformPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/crm/:objectType" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <CRMPlatformPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/crm/:objectType/:recordId" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <CRMPlatformPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      <Route path="/crm-platform/object-manager" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <ObjectManagerPage tenantId={localStorage.getItem('tenant_id')} />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      
      {/* Salesforce-style Object Manager */}
      <Route path="/object-manager" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <ObjectManagerListPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/object-manager/:objectName" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <ObjectManagerDetailPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />
      <Route path="/crm-platform/lightning-builder" element={
        <ProtectedRoute>
          <AppAccessGate appCode="sales_console" legacyModuleCode="crm">
            <LightningPageBuilderPage />
          </AppAccessGate>
        </ProtectedRoute>
      } />

      {/* App Manager - Page Builder */}
      <Route path="/setup/page-builder/:pageId" element={
        <ProtectedRoute>
          <PageBuilder />
        </ProtectedRoute>
      } />

      {/* Round 2 / Batch B — App Manager single entry point.
          The list page at L235 (<AppManagerPage />) is the user-facing
          customization grid; each card exposes a "Manage Pages" action that
          routes to <AppDetailPage /> below. The legacy /setup/app-manager
          bare route that pointed at AppManagerListPage was removed (route
          collision) — AppManagerPage is now the single entry point. */}
      <Route path="/setup/app-manager/:appId" element={
        <ProtectedRoute>
          <AppDetailPage />
        </ProtectedRoute>
      } />

      {/* Survey Builder V2 Routes */}
      <Route path="/survey-builder-v2" element={
        <ProtectedRoute>
          <SurveyList />
        </ProtectedRoute>
      } />
      <Route path="/survey-builder-v2/builder/:surveyId" element={
        <ProtectedRoute>
          <SurveyBuilder />
        </ProtectedRoute>
      } />
      <Route path="/survey-builder-v2/responses/:surveyId" element={
        <ProtectedRoute>
          <SurveyResponses />
        </ProtectedRoute>
      } />
      <Route path="/survey-builder-v2/responses/:surveyId/view/:responseId" element={
        <ProtectedRoute>
          <ResponseViewer />
        </ProtectedRoute>
      } />
      <Route path="/survey-builder-v2/analytics/:surveyId" element={
        <ProtectedRoute>
          <SurveyAnalytics />
        </ProtectedRoute>
      } />

      {/* Public Survey View */}
      <Route path="/survey-public/:publicLink" element={<PublicSurveyView />} />

      {/* Task Manager Module */}
      <Route path="/task-manager/*" element={
        <ProtectedRoute>
          <TaskManagerModule />
        </ProtectedRoute>
      } />

      {/* File Manager Module */}
      <Route path="/files" element={
        <ProtectedRoute>
          <FileManagerPage />
        </ProtectedRoute>
      } />
      <Route path="/files/*" element={
        <ProtectedRoute>
          <FileManagerPage />
        </ProtectedRoute>
      } />
      
      {/* File Manager Admin Setup */}
      <Route path="/setup/file-manager" element={
        <ProtectedRoute>
          <FileManagerAdminPage />
        </ProtectedRoute>
      } />
      
      <Route path="*" element={<DynamicCatchAll />} />
    </Routes>
    
    {/* Record Inspector - Global Admin Utility (uses route detection internally) */}
    <RecordInspector />
  </>
  );
};

/**
 * DynamicCatchAll - Redirects unknown routes to tenant's default landing page.
 * Phase 4: routes DocFlow-only tenants to /docflow (canonical) when known.
 */
const DynamicCatchAll = () => {
  const ctx = React.useContext(ModuleContext);
  const landing = resolveLandingRoute(ctx);
  return <Navigate to={landing} replace />;
};

export default AppRoutes;
