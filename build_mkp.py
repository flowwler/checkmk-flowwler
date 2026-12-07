#!/usr/bin/env python3
"""Build script: produces flowwler-<version>.mkp.

A checkmk MKP is a gzipped tar archive with this internal layout:

  info                        Python pprint dict describing the package
  info.json                   JSON version of the same metadata (required by Exchange)
  agents.tar                  files for local/agents/
  cmk_addons_plugins.tar      files for local/lib/python3/cmk/plugins/
  web.tar                     files for local/share/check_mk/web/

Run from the repo root:
  python3 build_mkp.py
"""

import io
import json
import pprint
import sys
import tarfile
from pathlib import Path

# -- Package metadata --------------------------------------------------------

BASE_DIR = Path(__file__).parent


def _collect(category: str) -> list:
    """Return all source files below <repo>/<category>, relative to it (sorted)."""
    root = BASE_DIR / category
    return sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    )


PACKAGE_INFO: dict = {
    "author": "level66.network UG (haftungsbeschränkt)",
    "description": (
        "Monitors flowwler, the controller for DDoS mitigation: daemon status, "
        "flow exporters, BGP peers, notification targets, prefix sources and "
        "active mitigations. Needs a flowwler daemon (https://flowwler.net)."
    ),
    "download_url": "https://github.com/flowwler/checkmk-flowwler",
    "files": {
        "agents": _collect("agents"),
        "cmk_addons_plugins": _collect("cmk_addons_plugins"),
        "web": _collect("web"),
    },
    "name": "flowwler",
    "title": "flowwler",
    "version": "26.12.01",
    "version.min_required": "2.3.0p52",
    "version.packaged": "2.3.0p52",
    "version.usable_until": None,
}

# -- Build logic -------------------------------------------------------------

def _make_category_tar(base_dir: Path, category: str, rel_paths: list) -> bytes:
    """Return the raw bytes of a category sub-tarball."""
    buf = io.BytesIO()
    source_root = base_dir / category
    with tarfile.open(fileobj=buf, mode="w") as cat:
        for rel in rel_paths:
            abs_path = source_root / rel
            if not abs_path.exists():
                raise FileNotFoundError(f"Missing file for package: {abs_path}")
            cat.add(abs_path, arcname=rel)
    return buf.getvalue()


def build(base_dir: Path) -> Path:
    name = PACKAGE_INFO["name"]
    version = PACKAGE_INFO["version"]
    output = base_dir / f"{name}-{version}.mkp"

    with tarfile.open(output, "w:gz") as mkp:
        info_bytes = pprint.pformat(PACKAGE_INFO).encode("utf-8")
        ti = tarfile.TarInfo(name="info")
        ti.size = len(info_bytes)
        mkp.addfile(ti, io.BytesIO(info_bytes))

        info_json_bytes = json.dumps(PACKAGE_INFO, ensure_ascii=False).encode("utf-8")
        ti = tarfile.TarInfo(name="info.json")
        ti.size = len(info_json_bytes)
        mkp.addfile(ti, io.BytesIO(info_json_bytes))

        for category, rel_paths in PACKAGE_INFO["files"].items():
            cat_bytes = _make_category_tar(base_dir, category, rel_paths)
            ti = tarfile.TarInfo(name=f"{category}.tar")
            ti.size = len(cat_bytes)
            mkp.addfile(ti, io.BytesIO(cat_bytes))

    return output


if __name__ == "__main__":
    base = Path(__file__).parent
    try:
        out = build(base)
        print(f"Built: {out}")
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
