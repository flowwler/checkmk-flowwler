"""Tests for the MKP manifest, mirroring what checkmk 2.3 validates on `mkp add`."""

import re
from pathlib import Path

import pytest

import build_mkp

build_mkp_dir = Path(build_mkp.__file__).parent

REQUIRED_STRINGS = [
    "title",
    "name",
    "description",
    "version",
    "version.packaged",
    "version.min_required",
    "author",
    "download_url",
]


@pytest.mark.parametrize("field", REQUIRED_STRINGS)
def test_manifest_field_is_a_string(field):
    assert isinstance(build_mkp.PACKAGE_INFO[field], str)


def test_version_is_semantic_calver():
    """YY.M.X: the checkmk Exchange wants semantic versions, so no leading zeros."""
    assert re.fullmatch(r"[1-9]\d\.([1-9]|1[0-2])\.(0|[1-9]\d?)", build_mkp.PACKAGE_INFO["version"])


@pytest.mark.parametrize("field", ["version.min_required", "version.packaged"])
def test_manifest_names_the_tested_checkmk_version(field):
    image = (build_mkp_dir / "tests" / "e2e" / "cmk_site.py").read_text()
    tested = re.search(r"check-mk-raw:([0-9a-z.]+)", image).group(1)
    assert build_mkp.PACKAGE_INFO[field] == tested


def test_package_ships_the_icon():
    assert build_mkp.PACKAGE_INFO["files"]["web"] == [
        "htdocs/images/icons/flowwler.png",
        "plugins/icons/flowwler.py",
    ]
    icon = build_mkp_dir / "web" / "htdocs" / "images" / "icons" / "flowwler.png"
    assert icon.read_bytes().startswith(b"\x89PNG")
