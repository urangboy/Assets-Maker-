"""Output gallery storage with date-time filenames and JSON metadata sidecars."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import OUTPUT_DIR


def make_timestamp_slug(prefix: str) -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in prefix).strip("_")
    return f"{stamp}_{safe or 'character'}"


def save_output_record(
    kind: str,  # "2d" | "turnarounds" | "3d"
    slug: str,
    files: dict[str, str],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    sub = OUTPUT_DIR / kind
    sub.mkdir(parents=True, exist_ok=True)
    record = {
        "id": slug,
        "kind": kind,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "files": files,
        "metadata": metadata,
    }
    meta_path = sub / f"{slug}.json"
    meta_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def list_history(limit: int = 80) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for kind in ("2d", "turnarounds", "3d"):
        sub = OUTPUT_DIR / kind
        if not sub.exists():
            continue
        for jf in sub.glob("*.json"):
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
                records.append(data)
            except Exception:
                continue
    records.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return records[:limit]


def get_record(record_id: str) -> dict[str, Any] | None:
    for kind in ("2d", "turnarounds", "3d"):
        jf = OUTPUT_DIR / kind / f"{record_id}.json"
        if jf.exists():
            try:
                return json.loads(jf.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None
