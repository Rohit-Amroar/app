/**
 * App-code → canonical top-level route map.
 *
 * Single source of truth for the Phase 4 frontend rollout. Only contains
 * apps whose canonical top-level route is ACTUALLY mounted in
 * `AppRoutes.jsx`. As more routes are migrated (Phase 5+), append entries
 * here.
 *
 * Why a hand-curated map and not the backend's `app_registry.default_route`?
 *   - Backend route `/sales-console` exists in seed data but is NOT mounted
 *     in the React app yet (still using `/crm-platform`). Blindly trusting
 *     the backend would 404 CRM tenants. This whitelist makes the migration
 *     opt-in and 1-by-1.
 *
 * Usage:
 *   import { resolveLandingRoute } from './utils/appRouteMap';
 *   const path = resolveLandingRoute(loginResponse);
 */

// Maps `default_app_code` → canonical top-level route (must be a real
// React route mounted in AppRoutes.jsx).
const CANONICAL_ROUTE_BY_APP_CODE = {
  docflow: '/docflow',
  chatbot: '/chatbot',
  // sales_console intentionally omitted — still on legacy /crm-platform
  // until Phase 5 mounts /sales-console.
};

/**
 * Pick the best landing route from a login response, in priority order:
 *   1. canonical route mapped from `default_app_code` (preferred when known)
 *   2. legacy `default_landing_page` (always present from the backend)
 *   3. final fallback: `/crm-platform`
 */
export function resolveLandingRoute(loginResponseOrModuleCtx) {
  if (!loginResponseOrModuleCtx) return '/crm-platform';

  // Login response shape: { default_app_code, default_landing_page }
  // ModuleContext shape:  { defaultAppCode | tenantPlan?.default_app_code, defaultLandingPage }
  const code =
    loginResponseOrModuleCtx.default_app_code ||
    loginResponseOrModuleCtx.defaultAppCode ||
    null;
  const legacy =
    loginResponseOrModuleCtx.default_landing_page ||
    loginResponseOrModuleCtx.defaultLandingPage ||
    null;

  if (code && CANONICAL_ROUTE_BY_APP_CODE[code]) {
    return CANONICAL_ROUTE_BY_APP_CODE[code];
  }
  return legacy || '/crm-platform';
}

export { CANONICAL_ROUTE_BY_APP_CODE };
