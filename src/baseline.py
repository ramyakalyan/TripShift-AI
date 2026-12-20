"""Verify the frozen public snapshot and, when present, its private archive."""
from hashlib import sha256
import json
from pathlib import Path

ARCHIVE = "b4d4209088ce2283ead57d498cf2c616bc4382db78d1c06e10bb326f607cbed2"
MANIFEST = "24e5bfc3c391ae489a7645193ca1c660966d0b4c9a555ff7b443256ce72a6130"


def verify(root=Path(__file__).resolve().parents[1]):
    def check(path, expected):
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Phase 8 checksum mismatch for {path.name}")

    if (root / "baseline_phase8.sha256").read_text().strip().lower() != ARCHIVE:
        raise ValueError("Phase 8 archive checksum changed")
    manifest = root / "evaluation/phase8_manifest.json"
    check(manifest, MANIFEST)
    records = json.loads(manifest.read_bytes())
    for name, digest in records.items():
        check(root / name, digest)
    archive = root / "baseline_phase8.zip"
    if archive.exists():
        check(archive, ARCHIVE)
    return len(records)
