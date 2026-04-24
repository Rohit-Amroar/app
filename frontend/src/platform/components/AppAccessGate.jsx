/**
 * AppAccessGate — drop-in replacement for <ModuleGate moduleCode=...>.
 *
 * Strategy (Phase 4, non-enforcing):
 *   1. Prefer canonical app state from ShellContext (new runtime/shell endpoint).
 *   2. Silent fallback to legacy ModuleGate when shell is unavailable.
 *   3. Same visual states (ACTIVE / ADMIN_DISABLED / LICENSE_REQUIRED / PLAN_LOCKED).
 *
 * API:
 *   <AppAccessGate appCode="docflow">...</AppAccessGate>
 *   <AppAccessGate appCode="docflow" legacyModuleCode="docflow">...</AppAccessGate>
 */
import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, ShieldAlert, ArrowLeft, Loader2, Clock } from 'lucide-react';
import { Button } from '../../components/ui/button';
import ModuleGate from '../../components/ModuleGate';
import { useShell } from '../contexts/ShellContext';

const GateSkeleton = () => (
  <div
    className="flex items-center justify-center min-h-[60vh]"
    data-testid="app-access-gate-loading"
  >
    <Loader2 className="w-8 h-8 animate-spin text-slate-400" />
  </div>
);

const GateAdminDisabled = ({ reason, navigate }) => (
  <div
    className="flex items-center justify-center min-h-[60vh]"
    data-testid="app-access-gate-admin-disabled"
  >
    <div className="text-center max-w-md space-y-4">
      <div className="mx-auto w-16 h-16 rounded-full bg-slate-100 flex items-center justify-center">
        <ShieldAlert className="w-8 h-8 text-slate-400" />
      </div>
      <h2 className="text-lg font-semibold text-slate-800">App Disabled</h2>
      <p className="text-sm text-slate-500">
        {reason || 'This app has been disabled by your administrator.'}
      </p>
      <Button variant="outline" onClick={() => navigate('/setup')} className="mt-4">
        <ArrowLeft className="w-4 h-4 mr-2" /> Back to Setup
      </Button>
    </div>
  </div>
);

const GateLicenseRequired = ({ reason, navigate }) => (
  <div
    className="flex items-center justify-center min-h-[60vh]"
    data-testid="app-access-gate-license-required"
  >
    <div className="text-center max-w-md space-y-4">
      <div className="mx-auto w-16 h-16 rounded-full bg-amber-50 flex items-center justify-center">
        <Lock className="w-8 h-8 text-amber-500" />
      </div>
      <h2 className="text-lg font-semibold text-slate-800">License Required</h2>
      <p className="text-sm text-slate-500">
        {reason ||
          "You don't have a seat assigned for this app. Contact your administrator to request access."}
      </p>
      <Button variant="outline" onClick={() => navigate('/setup')} className="mt-4">
        <ArrowLeft className="w-4 h-4 mr-2" /> Back to Setup
      </Button>
    </div>
  </div>
);

const GatePlanLocked = ({ reason, navigate }) => (
  <div
    className="flex items-center justify-center min-h-[60vh]"
    data-testid="app-access-gate-plan-locked"
  >
    <div className="text-center max-w-md space-y-4">
      <div className="mx-auto w-16 h-16 rounded-full bg-violet-50 flex items-center justify-center">
        <Lock className="w-8 h-8 text-violet-500" />
      </div>
      <h2 className="text-lg font-semibold text-slate-800">Upgrade Required</h2>
      <p className="text-sm text-slate-500">
        {reason ||
          'This app is not included in your current plan. Upgrade to access this feature.'}
      </p>
      <div className="flex gap-3 justify-center mt-4">
        <Button variant="outline" onClick={() => navigate('/setup')}>
          <ArrowLeft className="w-4 h-4 mr-2" /> Back to Setup
        </Button>
        <Button
          onClick={() => navigate('/setup/license-plans')}
          className="bg-violet-600 hover:bg-violet-700 text-white"
        >
          View Plans
        </Button>
      </div>
    </div>
  </div>
);

const GateAccessPending = ({ navigate }) => (
  <div
    className="flex items-center justify-center min-h-[60vh]"
    data-testid="app-access-gate-pending"
  >
    <div className="text-center max-w-md space-y-4">
      <div className="mx-auto w-16 h-16 rounded-full bg-indigo-50 flex items-center justify-center">
        <Clock className="w-8 h-8 text-indigo-500" />
      </div>
      <h2 className="text-lg font-semibold text-slate-800">Access Pending</h2>
      <p className="text-sm text-slate-500">
        Your administrator has not granted you access to any apps yet.
      </p>
      <Button variant="outline" onClick={() => navigate('/access-pending')} className="mt-4">
        More details
      </Button>
    </div>
  </div>
);

const AppAccessGate = ({ appCode, legacyModuleCode, children }) => {
  const navigate = useNavigate();
  const { getAppState, loading, error, accessPending } = useShell();

  const canonical = getAppState(appCode);

  // Fallback path: shell unavailable (error or not yet loaded and no cache hit).
  // Delegate to the legacy ModuleGate so Phase 4 is non-breaking.
  if (!canonical || error) {
    if (process.env.NODE_ENV !== 'production') {
      // One-line dev diagnostic so we can tell at a glance when a route fell
      // through to legacy. Silenced in production to avoid noisy consoles.
      // eslint-disable-next-line no-console
      console.warn(
        `[AppAccessGate] falling back to ModuleGate for appCode="${appCode}"`,
        { reason: error || 'shell_not_loaded' }
      );
    }
    return <ModuleGate moduleCode={legacyModuleCode || appCode}>{children}</ModuleGate>;
  }

  const { state, reason } = canonical;

  if (state === 'LOADING' || loading) return <GateSkeleton />;
  if (state === 'ACTIVE') return children;
  if (accessPending) return <GateAccessPending navigate={navigate} />;
  if (state === 'ADMIN_DISABLED')
    return <GateAdminDisabled reason={reason} navigate={navigate} />;
  if (state === 'LICENSE_REQUIRED')
    return <GateLicenseRequired reason={reason} navigate={navigate} />;
  return <GatePlanLocked reason={reason} navigate={navigate} />;
};

export default AppAccessGate;
