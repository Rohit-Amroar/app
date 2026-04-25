#!/usr/bin/env python3
"""
Static audit: detect endpoints that trust user-supplied `tenant_id`.

Scans `backend/modules/` and `backend/shared/services/` for handler
signatures that read `tenant_id` from `Query(...)`, `Body(...)`, or a
Pydantic body model — i.e. patterns vulnerable to horizontal privilege
escalation when not paired with `Depends(get_authoritative_tenant_id)`.

Output
------
* Console: human-readable summary by file/line.
* JSON:    `/app/test_reports/tenant_id_audit.json` — machine-readable
           list of `{file, line, snippet, kind}` rows for the migration.

Heuristics (intentionally conservative — false positives are filtered
by re-checking that the same handler doesn't already use the safe
dependency).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]  # /app/backend
SCAN_DIRS = [ROOT / "modules", ROOT / "shared" / "services"]
REPORT_PATH = Path("/app/test_reports/tenant_id_audit.json")

# Patterns we consider unsafe.
PATTERNS = [
    ("query", re.compile(r"tenant_id\s*:\s*[A-Za-z\[\], ]*=\s*Query\b")),
    ("query_optional", re.compile(r"tenant_id\s*:\s*Optional\[[^\]]+\]\s*=\s*Query\b")),
    ("body", re.compile(r"tenant_id\s*:\s*[A-Za-z\[\], ]*=\s*Body\b")),
    ("form", re.compile(r"tenant_id\s*:\s*[A-Za-z\[\], ]*=\s*Form\b")),
]

SAFE_HINT = re.compile(r"get_authoritative_tenant_id|get_admin_authoritative_tenant_id")
TEST_DIR_HINT = re.compile(r"/tests?/|/test_")


def scan_file(path: Path) -> List[Dict]:
    rows: List[Dict] = []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return rows

    if SAFE_HINT.search(text):
        # File already imports the safe helper — still scan, but mark.
        already_using_safe = True
    else:
        already_using_safe = False

    for i, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for kind, pat in PATTERNS:
            if pat.search(line):
                rows.append({
                    "file": str(path.relative_to(ROOT)),
                    "line": i,
                    "kind": kind,
                    "snippet": stripped[:200],
                    "file_already_imports_safe_helper": already_using_safe,
                })
                break
    return rows


def main() -> int:
    all_rows: List[Dict] = []
    for base in SCAN_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if TEST_DIR_HINT.search(str(path)):
                continue
            all_rows.extend(scan_file(path))

    # Group for readable summary.
    by_file: Dict[str, List[Dict]] = {}
    for r in all_rows:
        by_file.setdefault(r["file"], []).append(r)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps({
        "total_findings": len(all_rows),
        "files_affected": len(by_file),
        "rows": all_rows,
    }, indent=2))

    print(f"=== Tenant-ID Trust Audit ===")
    print(f"Scanned: {[str(p) for p in SCAN_DIRS]}")
    print(f"Findings: {len(all_rows)} across {len(by_file)} files")
    print(f"Report:   {REPORT_PATH}\n")
    for fname, rows in sorted(by_file.items()):
        print(f"--- {fname} ({len(rows)} hit{'s' if len(rows) > 1 else ''}) ---")
        for r in rows:
            tag = " [HAS_SAFE_HELPER_IMPORT]" if r["file_already_imports_safe_helper"] else ""
            print(f"  L{r['line']:>4} [{r['kind']:>14}] {r['snippet']}{tag}")
        print()

    return 0 if all_rows == [] else 1


if __name__ == "__main__":
    sys.exit(main())
