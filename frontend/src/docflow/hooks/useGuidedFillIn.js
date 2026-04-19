import { useMemo, useState, useCallback, useEffect } from 'react';

/**
 * useGuidedFillIn — DocuSign-style guided fill-in navigation.
 *
 * Computes the ordered list of required fields the current signer must
 * complete and tracks which one is currently active.
 *
 * Props:
 *   fields:             all field placements (from the template)
 *   fieldValues:        { fieldId | groupName: value }
 *   hiddenFieldIds:     Set<string>  — from the viewer's conditional-logic engine
 *   recipientIds:       string[]     — current signer's identity ids
 *                                      (active_recipient.id, .template_recipient_id, email, ...)
 *   assignedFieldIds:   string[]     — if provided, ONLY these fields are treated
 *                                      as assigned to the current signer. This is
 *                                      the backend's source of truth for packages
 *                                      and multi-recipient templates.
 *
 * Returns:
 *   requiredFieldIds:    ordered string[]  — ALL required fields for this signer
 *                                            (sorted page → y → x; minus hidden)
 *   pendingFieldIds:     ordered string[]  — not-yet-filled required fields
 *   activeFieldId:       string | null     — the field the "Fill In" arrow should point at
 *   completedCount:      number            — count of filled required fields
 *   totalRequired:       number            — total required fields
 *   allComplete:         boolean
 *   hasAnyRequired:      boolean
 *   started:             boolean           — true once user clicked Start at least once
 *   start:               () => void        — set active = first pending
 *   goToNext:            () => void        — advance to the NEXT pending after current pos
 *   setActiveFieldId:    (id) => void
 *   syncFromClick:       (id) => void      — sync to a user-clicked field (used by viewer)
 */
const GROUP_KEY_FOR = (field) => field.groupName || field.group_name || null;

const getFieldType = (field) => (field?.type || field?.field_type || '').toLowerCase();

const isRequiredByDefault = (type) => ['signature', 'initials'].includes(type);

const isExplicitlyRequired = (field) => field?.required === true || field?.required === 'true';

const isExplicitlyOptional = (field) => field?.required === false || field?.required === 'false';

const isFilled = (field, values) => {
  if (!field) return false;
  const type = getFieldType(field);
  if (type === 'radio') {
    const group = GROUP_KEY_FOR(field);
    if (group) {
      const v = values[group];
      if (v !== undefined && v !== null && String(v) !== '') return true;
    }
    // Legacy radio (no groupName) stores value on the field id directly
    const raw = values[field.id];
    return raw !== undefined && raw !== null && String(raw) !== '';
  }
  if (type === 'checkbox') {
    // For REQUIRED checkboxes, DocuSign treats filled = checked (true).
    const raw = values[field.id];
    return raw === true || raw === 'true';
  }
  if (type === 'date') {
    // 'auto' mode: always filled (viewer auto-populates today's date).
    // 'manual' mode: needs an explicit value from the signer.
    const mode = field.dateMode || 'auto';
    if (mode === 'auto') return true;
    const raw = values[field.id];
    return raw !== undefined && raw !== null && String(raw).trim() !== '';
  }
  const raw = values[field.id];
  return raw !== undefined && raw !== null && String(raw).trim() !== '';
};

const shouldIncludeAsRequired = (field) => {
  const type = getFieldType(field);
  if (isExplicitlyOptional(field)) return false;
  if (isExplicitlyRequired(field)) return true;
  // Default: signature/initials are required; others need explicit required=true
  return isRequiredByDefault(type);
};

const sortByReadingOrder = (a, b) => {
  const pa = a.page || 1, pb = b.page || 1;
  if (pa !== pb) return pa - pb;
  const ya = a.y || 0, yb = b.y || 0;
  if (Math.abs(ya - yb) > 5) return ya - yb;
  return (a.x || 0) - (b.x || 0);
};

export default function useGuidedFillIn({
  fields = [],
  fieldValues = {},
  hiddenFieldIds = new Set(),
  recipientIds = [],
  assignedFieldIds = null,
}) {
  const [activeFieldId, setActiveFieldId] = useState(null);
  const [started, setStarted] = useState(false);

  const recipientIdSet = useMemo(() => {
    return new Set((recipientIds || []).filter(Boolean).map(x => String(x)));
  }, [recipientIds]);

  const assignedSet = useMemo(() => {
    if (!assignedFieldIds || !Array.isArray(assignedFieldIds) || assignedFieldIds.length === 0) return null;
    return new Set(assignedFieldIds.map(String));
  }, [assignedFieldIds]);

  /** Determine whether a field belongs to the current signer. */
  const isAssignedToCurrentSigner = useCallback((field) => {
    // 1. If backend provided an explicit list of assigned field IDs, use it as truth.
    if (assignedSet) return assignedSet.has(String(field.id));

    // 2. Otherwise, match via field.assigned_to / field.recipient_id vs any of the
    //    signer's known identity ids.
    const fieldAssigned = field.assigned_to || field.recipient_id;
    if (!fieldAssigned) return true; // unassigned fields are "public"
    if (recipientIdSet.size === 0) return true; // no signer identity known yet
    return recipientIdSet.has(String(fieldAssigned));
  }, [assignedSet, recipientIdSet]);

  // ─── Ordered list of required fields for this signer ───
  const requiredFields = useMemo(() => {
    const eligible = (fields || []).filter(f => {
      if (!f || !f.id) return false;
      if (hiddenFieldIds && hiddenFieldIds.has(f.id)) return false;
      if (f.field_disabled) return false;
      if (f.field_hidden) return false;
      if (f.readOnly) return false;
      if (!isAssignedToCurrentSigner(f)) return false;
      return shouldIncludeAsRequired(f);
    });

    // De-duplicate radio groups — only the first field in each group counts.
    const seenGroups = new Set();
    const deduped = [];
    eligible.forEach(f => {
      if (getFieldType(f) === 'radio') {
        const group = GROUP_KEY_FOR(f);
        if (group) {
          if (seenGroups.has(group)) return;
          seenGroups.add(group);
        }
      }
      deduped.push(f);
    });

    // Natural reading/signing order: page → y → x.
    deduped.sort(sortByReadingOrder);
    return deduped;
  }, [fields, hiddenFieldIds, isAssignedToCurrentSigner]);

  const requiredFieldIds = useMemo(() => requiredFields.map(f => f.id), [requiredFields]);

  const pendingFields = useMemo(() => {
    return requiredFields.filter(f => !isFilled(f, fieldValues));
  }, [requiredFields, fieldValues]);

  const pendingFieldIds = useMemo(() => pendingFields.map(f => f.id), [pendingFields]);

  const totalRequired = requiredFieldIds.length;
  const completedCount = totalRequired - pendingFieldIds.length;
  const hasAnyRequired = totalRequired > 0;
  const allComplete = totalRequired > 0 && pendingFieldIds.length === 0;

  // Auto-advance: if the current active field is filled, move to the next pending.
  // Uses the sorted order so we pick the next one AFTER the current position.
  useEffect(() => {
    if (!activeFieldId) return;

    // Check if the active field (or its radio group) is now filled.
    const activeField = requiredFields.find(f => f.id === activeFieldId);
    if (!activeField) {
      // Active no longer required (e.g., hidden by conditional) → jump to first pending.
      setActiveFieldId(pendingFieldIds[0] || null);
      return;
    }
    const stillPending = pendingFieldIds.includes(activeFieldId);
    if (!stillPending) {
      // Find the NEXT pending field after the current position in sorted order.
      const currentIdx = requiredFieldIds.indexOf(activeFieldId);
      const nextId = requiredFieldIds
        .slice(currentIdx + 1)
        .find(id => pendingFieldIds.includes(id))
        || pendingFieldIds[0]       // wrap around if any still pending
        || null;
      setActiveFieldId(nextId);
    }
  }, [pendingFieldIds, activeFieldId, requiredFieldIds, requiredFields]);

  const start = useCallback(() => {
    setStarted(true);
    const first = pendingFieldIds[0] || null;
    setActiveFieldId(first);
  }, [pendingFieldIds]);

  const goToNext = useCallback(() => {
    setStarted(true);
    if (!activeFieldId) {
      setActiveFieldId(pendingFieldIds[0] || null);
      return;
    }
    const currentIdx = requiredFieldIds.indexOf(activeFieldId);
    const nextId = requiredFieldIds
      .slice(currentIdx + 1)
      .find(id => pendingFieldIds.includes(id))
      || pendingFieldIds.find(id => id !== activeFieldId)
      || null;
    setActiveFieldId(nextId);
  }, [pendingFieldIds, requiredFieldIds, activeFieldId]);

  const syncFromClick = useCallback((fieldId) => {
    // Only sync if the clicked field is part of the required list — avoids hijacking
    // clicks on optional fields. For radio, map to the group's first field id.
    if (!fieldId) return;
    const clicked = (fields || []).find(f => f.id === fieldId);
    if (!clicked) return;
    let targetId = fieldId;
    if (getFieldType(clicked) === 'radio') {
      const group = GROUP_KEY_FOR(clicked);
      if (group) {
        const groupLead = requiredFields.find(f => GROUP_KEY_FOR(f) === group);
        if (groupLead) targetId = groupLead.id;
      }
    }
    if (requiredFieldIds.includes(targetId)) {
      setStarted(true);
      setActiveFieldId(targetId);
    }
  }, [fields, requiredFieldIds, requiredFields]);

  return {
    requiredFieldIds,
    pendingFieldIds,
    activeFieldId,
    completedCount,
    totalRequired,
    allComplete,
    hasAnyRequired,
    started,
    start,
    goToNext,
    setActiveFieldId,
    syncFromClick,
  };
}
