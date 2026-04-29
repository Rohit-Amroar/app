/**
 * ShellContext — Phase 4 canonical runtime shell.
 *
 * Single source of truth for the new App Registry world. Fetches
 * `/api/runtime/shell` once per auth session and exposes:
 *   - effectiveAppAccessList / launcherItems / defaultLandingApp
 *   - accessPending flag (user has zero enabled apps)
 *   - getAppState(appCode) — compatible with ModuleGate legacy shape:
 *       { state: 'ACTIVE' | 'ADMIN_DISABLED' | 'LICENSE_REQUIRED' | 'PLAN_LOCKED' | 'LOADING',
 *         reason: string }
 *
 * Backward-compat: on shell fetch failure, falls through to the legacy
 * ModuleContext via a consumer-level bridge (each consumer decides whether
 * to fall back). This context itself never throws.
 */
import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useRef,
} from 'react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const CACHE_KEY = 'platform_shell_cache_v1';
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes

const ShellContext = createContext(null);

// State mapping: canonical shell → legacy ModuleGate states
const STATE_MAP = {
  ACTIVE: 'ACTIVE',
  ADMIN_DISABLED: 'ADMIN_DISABLED',
  LICENSE_REQUIRED: 'LICENSE_REQUIRED',
  PLAN_LOCKED: 'PLAN_LOCKED',
};

function readCache() {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (Date.now() - parsed.ts > CACHE_TTL) {
      localStorage.removeItem(CACHE_KEY);
      return null;
    }
    return parsed.shell;
  } catch {
    return null;
  }
}

function writeCache(shell) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify({ ts: Date.now(), shell }));
  } catch {
    /* quota — ignore */
  }
}

export const ShellProvider = ({ children }) => {
  const cached = useRef(readCache());
  const [shell, setShell] = useState(cached.current);
  const [loading, setLoading] = useState(!cached.current);
  const [error, setError] = useState(null);
  const isFetching = useRef(false);
  const lastTokenRef = useRef(localStorage.getItem('token'));

  const fetchShell = useCallback(async (force = false) => {
    if (isFetching.current && !force) return;
    isFetching.current = true;
    try {
      const token = localStorage.getItem('token');
      if (!token) {
        setShell(null);
        setLoading(false);
        return;
      }
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 8000);
      try {
        const res = await axios.get(`${BACKEND_URL}/api/runtime/shell`, {
          headers: {
            Authorization: `Bearer ${token}`,
            'Cache-Control': 'no-cache',
          },
          signal: controller.signal,
        });
        clearTimeout(timeout);
        setShell(res.data);
        writeCache(res.data);
        setError(null);
      } catch (e) {
        clearTimeout(timeout);
        // Silent fallback: leave cached data (if any) in place; consumers
        // will fall back to ModuleContext via AppAccessGate.
        setError(e.message || 'shell_fetch_failed');
      }
    } finally {
      setLoading(false);
      isFetching.current = false;
    }
  }, []);

  // Initial load
  useEffect(() => {
    fetchShell(false);
  }, [fetchShell]);

  // Re-fetch on auth change (polled — mirrors ModuleContext)
  useEffect(() => {
    const interval = setInterval(() => {
      const t = localStorage.getItem('token');
      if (t !== lastTokenRef.current) {
        lastTokenRef.current = t;
        cached.current = null;
        localStorage.removeItem(CACHE_KEY);
        if (t) {
          setShell(null);
          setLoading(true);
          fetchShell(true);
        } else {
          setShell(null);
          setLoading(false);
        }
      }
    }, 400);
    return () => clearInterval(interval);
  }, [fetchShell]);

  const refresh = useCallback(() => {
    cached.current = null;
    localStorage.removeItem(CACHE_KEY);
    setLoading(true);
    return fetchShell(true);
  }, [fetchShell]);

  /**
   * getAppState — returns a shape identical to the legacy ModuleContext
   * so AppAccessGate can emit the same UI as ModuleGate.
   * Returns null when the shell is unavailable (caller should fall back).
   */
  const getAppState = useCallback(
    (appCode) => {
      if (loading && !shell) return { state: 'LOADING', reason: '' };
      if (!shell) return null;
      const list = shell.effectiveAppAccessList || [];
      const entry = list.find((a) => a.app_code === appCode);
      if (!entry) return null;
      const state = STATE_MAP[entry.state] || 'PLAN_LOCKED';
      return { state, reason: entry.state_reason || '' };
    },
    [shell, loading]
  );

  const value = {
    shell,
    loading,
    error,
    refresh,
    getAppState,
    launcherItems: shell?.launcherItems || [],
    defaultLandingApp: shell?.defaultLandingApp || null,
    currentUser: shell?.currentUser || null,
    accessPending: shell?.accessPending === true,
    setupVisibility: shell?.setupVisibility || null,
    dataSource: shell?.meta?.data_source || null,
  };

  return <ShellContext.Provider value={value}>{children}</ShellContext.Provider>;
};

export const useShell = () => {
  const ctx = useContext(ShellContext);
  if (!ctx) {
    return {
      shell: null,
      loading: false,
      error: 'no_provider',
      refresh: () => Promise.resolve(),
      getAppState: () => null,
      launcherItems: [],
      defaultLandingApp: null,
      currentUser: null,
      accessPending: false,
      setupVisibility: null,
      dataSource: null,
    };
  }
  return ctx;
};

export default ShellContext;
