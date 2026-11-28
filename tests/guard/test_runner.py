"""Hermetic tests for module discovery, git-ref loading, and unified guard runner."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from pixelforge.cli.main import main
from pixelforge.guard.runner import (
    discover_asset_files,
    discover_candidate_files,
    discover_candidate_groups,
    discover_scene_files,
    discover_ui_files,
    load_all_assets,
    load_all_styles,
    load_asset_from_git,
    run_checks,
    sync_palette_stubs,
)


def _git(repo: Path, *args: str) -> None:
    git_bin = shutil.which("git")
    assert git_bin is not None
    subprocess.run([git_bin, "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_run_checks_on_initialized_project(tmp_path: Path) -> None:
    """Verify `run_checks` passes on a freshly initialized project."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    report = run_checks(tmp_path)
    assert report.passed
    assert report.assets_checked == 1
    assert report.styles_checked == 1
    assert report.errors == 0


def test_load_asset_from_git(tmp_path: Path) -> None:
    """Load a historical `.asset.py` revision from git HEAD."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")

    asset_path = tmp_path / "assets" / "example_crate.asset.py"
    baseline = load_asset_from_git(tmp_path, asset_path, ref="HEAD")
    assert baseline is not None
    assert baseline.SPEC.id == "example_crate"

    missing = load_asset_from_git(tmp_path, tmp_path / "assets" / "missing.asset.py", ref="HEAD")
    assert missing is None


def test_run_checks_and_loaders_fail_on_duplicate_ids(tmp_path: Path) -> None:
    """Emit `duplicate-id` in `run_checks` and raise `ValueError` in loaders."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    style_copy = tmp_path / "styles" / "sweetie_dup.style.py"
    style_copy.write_text(
        (tmp_path / "styles" / "sweetie_16.style.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    asset_copy = tmp_path / "assets" / "example_crate_dup.asset.py"
    asset_copy.write_text(
        (tmp_path / "assets" / "example_crate.asset.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    report = run_checks(tmp_path)
    assert not report.passed
    dup_violations = [v for v in report.violations if v.rule == "duplicate-id"]
    assert len(dup_violations) == 2

    with pytest.raises(ValueError, match="Duplicate style ID"):
        load_all_styles(tmp_path / "styles")
    with pytest.raises(ValueError, match="Duplicate asset ID"):
        load_all_assets(tmp_path / "assets")


def test_run_checks_missing_asset_id_returns_error(tmp_path: Path) -> None:
    """Emit `asset-not-found` and exit 1 when `check <asset_id>` matches zero assets."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    report = run_checks(tmp_path, asset_id="nonexistent")
    assert not report.passed
    assert any(v.rule == "asset-not-found" for v in report.violations)
    assert main(["check", "nonexistent", "--root", str(tmp_path)]) == 1


def test_run_checks_detects_stale_and_missing_palette_stubs(tmp_path: Path) -> None:
    """Detect missing/stale `*_palette.py` stubs and refresh them via `--sync-stubs`."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    stub_path = tmp_path / "styles" / "sweetie_16_palette.py"
    assert stub_path.is_file()

    # Stale stub triggers an error
    stub_path.write_text("# stale\n", encoding="utf-8")
    stale_report = run_checks(tmp_path)
    assert not stale_report.passed
    assert any(
        v.rule == "palette-stub-stale" and v.severity == "error" for v in stale_report.violations
    )

    # `--sync-stubs` regenerates and passes
    assert main(["check", "--sync-stubs", "--root", str(tmp_path)]) == 0
    assert run_checks(tmp_path).passed

    # Missing stub triggers an advisory warning (exit 0) and `sync_palette_stubs` restores it
    stub_path.unlink()
    missing_report = run_checks(tmp_path)
    assert missing_report.passed
    assert any(
        v.rule == "palette-stub-missing" and v.severity == "warning"
        for v in missing_report.violations
    )
    restored = sync_palette_stubs(tmp_path)
    assert restored == [stub_path]
    assert run_checks(tmp_path).passed


def test_candidates_are_isolated_from_production_discovery_and_builds(tmp_path: Path) -> None:
    """`assets/_candidates/**` must be excluded from default discovery, checks, and renders."""
    assert main(["init", "--root", str(tmp_path)]) == 0
    cand_dir = tmp_path / "assets" / "_candidates" / "crate_ideas"
    cand_dir.mkdir(parents=True)
    prod_crate = (tmp_path / "assets" / "example_crate.asset.py").read_text(encoding="utf-8")
    # Intentional duplicate SPEC.id and banned random import inside _candidates/
    (cand_dir / "v1.asset.py").write_text(prod_crate, encoding="utf-8")
    (cand_dir / "v2.asset.py").write_text(f"import random\n{prod_crate}", encoding="utf-8")
    (cand_dir / "draft.scene.py").write_text("SCENE = None\n", encoding="utf-8")
    (cand_dir / "draft.ui.py").write_text("UI = None\n", encoding="utf-8")

    assert discover_asset_files(tmp_path / "assets") == [
        tmp_path / "assets" / "example_crate.asset.py"
    ]
    assert len(discover_asset_files(tmp_path / "assets", include_candidates=True)) == 3
    assert discover_scene_files(tmp_path / "assets") == []
    assert discover_ui_files(tmp_path / "assets") == []

    groups = discover_candidate_groups(tmp_path / "assets")
    assert list(groups.keys()) == ["crate_ideas"]
    assert discover_candidate_files(tmp_path / "assets", group="crate_ideas") == [
        cand_dir / "v1.asset.py",
        cand_dir / "v2.asset.py",
    ]

    report = run_checks(tmp_path)
    assert report.passed
    assert report.assets_checked == 1

    assert main(["render", "--indexed-ts", "--root", str(tmp_path)]) == 0
    manifest = (tmp_path / "dist" / "manifest.json").read_text(encoding="utf-8")
    manifest_dts = (tmp_path / "dist" / "manifest.d.ts").read_text(encoding="utf-8")
    assert "crate_ideas" not in manifest
    assert "crate_ideas" not in manifest_dts
