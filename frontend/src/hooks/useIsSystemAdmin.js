/**
 * useIsSystemAdmin — Phase R1 / Phase B++ (Feb 2026)
 *
 * Salesforce-style admin capability check that resolves SYNCHRONOUSLY
 * on the very first render from `localStorage.user`, so admins never
 * see a flicker / disabled state while async resolution runs. The
 * async refresh still happens in the background to confirm against
 * the canonical RBAC endpoint, but it can only *upgrade* the local
 * decision — never downgrade — until the network call returns.
 *
 *   GET /api/rbac/users/{currentUserId}/effective-access  → is_system_admin
 *
 * Backend authorization remains the final source of truth — this hook
 * is purely a UX gate.
 */
import { useEffect, useState } from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;
// DEMO MODE (Feb 2026): when REACT_APP_DEMO_RELAXED_RBAC === 'true' every
// authenticated user is surfaced as System Administrator so the full
// enterprise CRM (including Access & Security) is visible during demos.
// Flip back to 'false' to restore strict Salesforce-style RBAC gating.
const DEMO_RELAXED_RBAC =
  (process.env.REACT_APP_DEMO_RELAXED_RBAC || '').trim().toLowerCase() === 'true';

const LEGACY_ADMIN_ROLE_IDS = new Set([
  'system_admin', 'system_administrator', 'tenant_admin', 'platform_admin',
]);
const ADMIN_PS_ID = 'permset_system_administrator';

function readLocalUser() {
  try {
    const raw = localStorage.getItem('user');
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function computeAdminFromLocalUser(u) {
  if (!u) return { isSystemAdmin: false, capabilitySource: 'no_session' };
  // DEMO MODE: any authenticated user is treated as admin so the
  // Security & Access section stays fully visible during the demo.
  if (DEMO_RELAXED_RBAC) {
    return { isSystemAdmin: true, capabilitySource: 'demo_relaxed_rbac' };
  }
  if (u.is_super_admin) return { isSystemAdmin: true, capabilitySource: 'super_admin' };
  const psids = Array.isArray(u.permission_set_ids) ? u.permission_set_ids : [];
  if (psids.includes(ADMIN_PS_ID)) {
    return { isSystemAdmin: true, capabilitySource: 'permission_set' };
  }
  if (LEGACY_ADMIN_ROLE_IDS.has(u.role_id)) {
    return { isSystemAdmin: true, capabilitySource: 'legacy_role' };
  }
  return { isSystemAdmin: false, capabilitySource: 'none' };
}

export function useIsSystemAdmin() {
  // Initial state computed SYNCHRONOUSLY from localStorage so admins
  // get the right gate value on first render — no flicker.
  const [state, setState] = useState(() => {
    const seed = computeAdminFromLocalUser(readLocalUser());
    return {
      // `loading` is true only when we have NO local signal. Admins
      // resolved locally as true do not block the UI on the network.
      loading: !readLocalUser(),
      ...seed,
    };
  });

  useEffect(() => {
    let cancelled = false;

    async function refresh() {
      // DEMO MODE: skip network reconciliation; the local seed already
      // grants admin to every authenticated user.
      if (DEMO_RELAXED_RBAC) {
        if (!cancelled) {
          setState({ loading: false, isSystemAdmin: true, capabilitySource: 'demo_relaxed_rbac' });
        }
        return;
      }

      const token = localStorage.getItem('token');
      if (!token) {
        if (!cancelled) {
          setState({ loading: false, isSystemAdmin: false, capabilitySource: 'no_session' });
        }
        return;
      }

      try {
        const meRes = await axios.get(`${API}/api/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        const me = meRes.data || {};

        if (me.is_super_admin) {
          if (!cancelled) {
            setState({ loading: false, isSystemAdmin: true, capabilitySource: 'super_admin' });
          }
          return;
        }

        const rbacRes = await axios.get(
          `${API}/api/rbac/users/${me.id}/effective-access`,
          { headers: { Authorization: `Bearer ${token}` } },
        );
        const data = rbacRes.data || {};
        if (!cancelled) {
          setState({
            loading: false,
            isSystemAdmin: !!data.is_system_admin,
            capabilitySource: data.capability_source || 'unknown',
          });
        }
      } catch (_err) {
        // Network failure — keep the locally-resolved state from the
        // initial useState seed, just mark loading=false.
        if (!cancelled) {
          setState((prev) => ({ ...prev, loading: false }));
        }
      }
    }

    refresh();
    return () => { cancelled = true; };
  }, []);

  return state;
}

export default useIsSystemAdmin;
