/**
 * useIsSystemAdmin — Phase R1 hook
 *
 * Salesforce-style admin capability check. Resolves whether the current
 * user has System Administrator capability via the canonical RBAC endpoint:
 *
 *   GET /api/rbac/users/{currentUserId}/effective-access  → is_system_admin
 *
 * Falls back to local-storage user role if the endpoint is unreachable.
 * The hook never permits unauthorized access — backend authorization is
 * still the final source of truth. This hook is purely a UX gate so
 * non-admins don't see setup menu items.
 */
import { useEffect, useState } from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

const LEGACY_ADMIN_ROLE_IDS = new Set([
  'system_admin', 'system_administrator', 'tenant_admin', 'platform_admin',
]);

export function useIsSystemAdmin() {
  const [state, setState] = useState({
    loading: true,
    isSystemAdmin: false,
    capabilitySource: 'unknown',
  });

  useEffect(() => {
    let cancelled = false;

    async function resolve() {
      const token = localStorage.getItem('token');
      if (!token) {
        if (!cancelled) {
          setState({ loading: false, isSystemAdmin: false, capabilitySource: 'no_session' });
        }
        return;
      }

      // 1. Try the canonical RBAC effective-access endpoint
      try {
        const meRes = await axios.get(`${API}/api/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        const me = meRes.data || {};

        // Super admin platform flag wins immediately
        if (me.is_super_admin) {
          if (!cancelled) {
            setState({ loading: false, isSystemAdmin: true, capabilitySource: 'super_admin' });
          }
          return;
        }

        // Canonical RBAC endpoint
        const rbacRes = await axios.get(
          `${API}/api/rbac/users/${me.id}/effective-access`,
          { headers: { Authorization: `Bearer ${token}` } }
        );
        const data = rbacRes.data || {};
        if (!cancelled) {
          setState({
            loading: false,
            isSystemAdmin: !!data.is_system_admin,
            capabilitySource: data.capability_source || 'unknown',
          });
        }
        return;
      } catch (_err) {
        // Endpoint not yet reachable — fall through to legacy local check
      }

      // 2. Legacy fallback: trust the role_id stored in /api/me
      try {
        const meRes = await axios.get(`${API}/api/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        const me = meRes.data || {};
        const isAdmin = !!me.is_super_admin || LEGACY_ADMIN_ROLE_IDS.has(me.role_id);
        if (!cancelled) {
          setState({
            loading: false,
            isSystemAdmin: isAdmin,
            capabilitySource: isAdmin ? 'legacy_role' : 'none',
          });
        }
      } catch (_err) {
        if (!cancelled) {
          setState({ loading: false, isSystemAdmin: false, capabilitySource: 'error' });
        }
      }
    }

    resolve();
    return () => { cancelled = true; };
  }, []);

  return state;
}

export default useIsSystemAdmin;
