/**
 * Object Registry
 * ---------------
 * Single client-side coordinator for object-list state. All UI surfaces
 * (Home dropdown in Sales Console, Object Manager listing, App Launcher
 * object grid, etc.) read the same canonical `/api/objects` endpoint, but
 * they need a way to know when that endpoint's payload has changed so
 * they can refetch.
 *
 * This module provides:
 *   - invalidateObjectsCache()  — wipes the local `crm_nav_objects_cache`
 *     used by Sales Console for instant-display, so the next read goes
 *     straight to the network.
 *   - notifyObjectsChanged(reason) — fires a `cluvik:objects-changed`
 *     custom event on `window`. Any component can listen and refetch.
 *   - subscribeToObjectsChanged(callback) — returns an unsubscribe fn.
 *
 * Callers (anything that mutates objects via /api/objects, e.g.
 * create / delete / rename) should call BOTH `invalidateObjectsCache()`
 * and `notifyObjectsChanged(reason)`.
 */

const CACHE_KEY = 'crm_nav_objects_cache';
const EVENT_NAME = 'cluvik:objects-changed';

export function invalidateObjectsCache() {
  try {
    localStorage.removeItem(CACHE_KEY);
  } catch (err) {
    // swallow — sandboxed iframes/private mode can throw
  }
}

export function notifyObjectsChanged(reason = 'mutation') {
  try {
    window.dispatchEvent(
      new CustomEvent(EVENT_NAME, { detail: { reason, at: Date.now() } })
    );
  } catch (err) {
    // CustomEvent unsupported — no-op
  }
}

export function subscribeToObjectsChanged(callback) {
  if (typeof callback !== 'function') return () => {};
  const handler = (e) => {
    try {
      callback(e.detail);
    } catch (err) {
      // never let a listener kill the broadcast
      // eslint-disable-next-line no-console
      console.error('[objectRegistry] listener error:', err);
    }
  };
  window.addEventListener(EVENT_NAME, handler);
  return () => window.removeEventListener(EVENT_NAME, handler);
}

export const OBJECTS_CHANGED_EVENT = EVENT_NAME;
