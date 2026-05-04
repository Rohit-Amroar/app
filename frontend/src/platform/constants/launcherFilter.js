/**
 * Frontend launcher filter (Phase 1 — May 4 2026)
 * ===============================================
 *
 * Source-of-truth deny-list for the App Launcher UI.
 *
 * Rule: items in this list are still **fully accessible** through Setup
 * (`/setup/...`). They are simply hidden from the *application launcher*
 * surface (the grid popover and the slide-in panel) so the launcher
 * shows real "apps" rather than admin / setup utilities.
 *
 * This is **frontend cosmetic only**:
 *   - tenant access control is unchanged
 *   - permission gates are unchanged
 *   - backend routes are unchanged
 *   - the apps still render in Setup at their existing paths
 *
 * Both keys (canonical `app_code` and the SalesConsolePageNew `id`)
 * are matched, so we hit the launcher payload regardless of source.
 *
 * To re-add an item to the launcher, delete its entry here.
 */

// Match against canonical app_code (from /api/runtime/shell launcherItems)
// AND legacy ids used in SalesConsolePageNew availableApps[].
export const LAUNCHER_HIDDEN_APP_CODES = new Set([
  // Setup utilities — admin/config, not user-facing apps
  'schema_builder',     'schema-builder',
  'import_builder',     'import-builder',
  'export_builder',     'export-builder',
  'email_templates',    'email-templates',
  // Builders — surfaced through Setup, not as launcher apps
  'form_builder',       'form-builder',
  'survey_builder',     'survey-builder',
  'flow_builder',       'flow-builder',
  // File operations — managed inside Setup
  'file_manager',       'file-manager',
]);

/** Helper: filter an array of launcher items by app_code or id. */
export const filterLauncherItems = (items = []) =>
  items.filter((it) => {
    const key = it?.app_code ?? it?.id;
    return key && !LAUNCHER_HIDDEN_APP_CODES.has(key);
  });
