import { useMemo, useState, useCallback, useEffect } from 'react';

/**
 * useGuidedFillIn
 *
 * Computes and tracks the ordered list of REQUIRED fields the current
 * signer must complete. Handles:
 *  - Filtering by assigned recipient
 *  - Respecting hidden-by-conditional-logic fields (via hiddenFieldIds set)
 *  - Skipping already-filled fields
 *  - Sorting by page → Y → X (natural reading order)
 *
 * Props:
 *   fields:             array of field placements
 *   fieldValues:        { fieldId: value } (used to detect filled-ness)
 *   hiddenFieldIds:     Set<string> from the viewer's conditional-logic engine
 *   recipientId?:       current signer's template_recipient_id (for assignment filter)
 *
 * Returns:
 *   requiredFieldIds:    ordered string[]  — ALL required fields for this signer (excluding hidden)
 *   pendingFieldIds:     ordered string[]  — not-yet-filled required fields
 *   activeFieldId:       string | null     — the field the "Fill In" arrow should point at
 *   allComplete:         boolean
 *   hasAnyRequired:      boolean
 *   start:               () => void        — point at the first pending field
 *   goToNext:            () => void        — advance to next pending field
 *   setActiveFieldId:    (id) => void      — manual override (e.g., user clicked a field)
 */
const GROUP_KEY_FOR = (field) => field.groupName || field.group_name || null;

const isFilled = (field, values) => {
  if (!field) return false;
  // New-model radio: considered filled if any field in the group has a value
  const type = (field.type || field.field_type || '').toLowerCase();
  if (type === 'radio') {
    const group = GROUP_KEY_FOR(field);
    if (group) {
      const v = values[group];
      if (v !== undefined && v !== null && String(v) !== '') return true;
    }
  }
  if (type === 'checkbox') {
    // Checkbox is considered "filled" once visited; we treat false/true both as filled
    // (user explicitly chose a state) — consistent with DocuSign behavior for required checkboxes.
    // Require true only when the schema demands acknowledgement.
    const raw = values[field.id];
    return raw === true || raw === 'true';
  }
  if (type === 'date') {
    // Date is auto-filled by the viewer, so always considered filled.
    return true;
  }
  const raw = values[field.id];
  return raw !== undefined && raw !== null && String(raw).trim() !== '';
};

export default function useGuidedFillIn({
  fields = [],
  fieldValues = {},
  hiddenFieldIds = new Set(),
  recipientId = null,
}) {
  const [activeFieldId, setActiveFieldId] = useState(null);

  // Ordered required fields for this signer, minus hidden ones.
  const requiredFieldIds = useMemo(() => {
    const eligible = (fields || []).filter(f => {
      if (!f || !f.id) return false;
      if (hiddenFieldIds && hiddenFieldIds.has(f.id)) return false;
      if (f.field_disabled) return false;
      if (f.required === false) return false; // explicitly optional
      if (f.required !== true && f.required !== 'true') {
        // Only treat as required if explicitly marked. Signature/initials default to required.
        const type = (f.type || f.field_type || '').toLowerCase();
        const requiredByType = ['signature', 'initials'].includes(type);
        if (!requiredByType) return false;
      }
      // Filter by assigned recipient (if present)
      if (recipientId) {
        const assignedTo = f.assigned_to || f.recipient_id;
        if (assignedTo && assignedTo !== recipientId) return false;
      }
      return true;
    });

    // De-dupe radio groups — only keep first of each group
    const seenGroups = new Set();
    const deduped = [];
    eligible.forEach(f => {
      const type = (f.type || f.field_type || '').toLowerCase();
      if (type === 'radio') {
        const group = GROUP_KEY_FOR(f);
        if (group) {
          if (seenGroups.has(group)) return;
          seenGroups.add(group);
        }
      }
      deduped.push(f);
    });

    // Sort by page → Y → X
    deduped.sort((a, b) => {
      const pa = a.page || 1, pb = b.page || 1;
      if (pa !== pb) return pa - pb;
      const ya = a.y || 0, yb = b.y || 0;
      if (Math.abs(ya - yb) > 5) return ya - yb;
      return (a.x || 0) - (b.x || 0);
    });

    return deduped.map(f => f.id);
  }, [fields, hiddenFieldIds, recipientId]);

  const pendingFieldIds = useMemo(() => {
    const byId = new Map((fields || []).map(f => [f.id, f]));
    return requiredFieldIds.filter(id => !isFilled(byId.get(id), fieldValues));
  }, [requiredFieldIds, fields, fieldValues]);

  const allComplete = requiredFieldIds.length > 0 && pendingFieldIds.length === 0;
  const hasAnyRequired = requiredFieldIds.length > 0;

  // Keep activeFieldId pointing at something valid. If it got filled, advance.
  useEffect(() => {
    if (!activeFieldId) return;
    const stillPending = pendingFieldIds.includes(activeFieldId);
    if (!stillPending) {
      // Advance to the next pending field (if any) after the current position
      const nextId = pendingFieldIds[0] || null;
      setActiveFieldId(nextId);
    }
  }, [pendingFieldIds, activeFieldId]);

  const start = useCallback(() => {
    setActiveFieldId(pendingFieldIds[0] || null);
  }, [pendingFieldIds]);

  const goToNext = useCallback(() => {
    setActiveFieldId(pendingFieldIds[0] || null);
  }, [pendingFieldIds]);

  return {
    requiredFieldIds,
    pendingFieldIds,
    activeFieldId,
    allComplete,
    hasAnyRequired,
    start,
    goToNext,
    setActiveFieldId,
  };
}
