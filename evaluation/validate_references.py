"""Validate synthetic reference provenance without contacting providers."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent
DATA = ROOT.parent / "DATA" / "MD"
REFERENCE_PATH = ROOT / "references.jsonl"
CHUNK_ID_RE = re.compile(r"^[0-9a-f]{64}#\d+$")


def load_references() -> list[dict[str, Any]]:
    """Load and validate each independently prepared reference row."""
    references: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in REFERENCE_PATH.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        case_id = row["case_id"]
        if case_id in seen:
            raise ValueError(f"duplicate reference: {case_id}")
        seen.add(case_id)
        source = DATA / row["source_file"]
        if not source.is_file():
            raise ValueError(f"missing source: {source}")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != row["source_sha256"]:
            raise ValueError(f"source changed: {source.name}")
        frontmatter = source.read_text(encoding="utf-8").split("---", 2)[1]
        if "status: active" not in frontmatter:
            raise ValueError(f"source is not active: {source.name}")
        for chunk_id in row["relevant_sources"]:
            if not CHUNK_ID_RE.fullmatch(chunk_id):
                raise ValueError(f"invalid chunk ID: {chunk_id}")
            if not chunk_id.startswith(f"{digest}#"):
                raise ValueError(f"chunk/source mismatch: {chunk_id}")
        if not row["reference_answer"].strip():
            raise ValueError(f"empty reference answer: {case_id}")
        references.append(row)
    return references


def main() -> None:
    """Print the validated reference count."""
    references = load_references()
    print(json.dumps({"references": len(references)}))


if __name__ == "__main__":
    main()
