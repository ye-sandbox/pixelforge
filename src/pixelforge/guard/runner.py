"""Module discovery, git-ref asset loading, and unified guard runner."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Final, cast

from pixelforge.core.builder import Asset
from pixelforge.core.palette_stub import (
    generate_palette_stub,
    palette_stub_path,
    write_palette_stub,
)
from pixelforge.core.types import AssetSpec, StylePack
from pixelforge.export.bundle import LoadedAsset
from pixelforge.export.scene import (
    LoadedScene,
    SceneSpec,
)
from pixelforge.export.ui_hud_models import (
    LoadedUiScreen,
    UiScreenSpec,
)
from pixelforge.guard.ast_rules import check_ast_file
from pixelforge.guard.runtime_rules import check_asset_runtime
from pixelforge.guard.scene_rules import check_scene_graph, check_scene_runtime
from pixelforge.guard.types import GuardViolation


@dataclass(frozen=True)
class CheckReport:
    """Aggregated AST + runtime guard result."""

    violations: tuple[GuardViolation, ...]
    assets_checked: int
    styles_checked: int
    errors: int
    warnings: int

    @property
    def passed(self) -> bool:
        """Return `True` when zero error-severity violations occurred."""
        return self.errors == 0


CANDIDATES_DIR_NAME: Final[str] = "_candidates"


def is_candidate_path(path: Path, assets_dir: Path | None = None) -> bool:
    """Return `True` when `path` lies inside an `assets/_candidates/` subtree."""
    if assets_dir is not None:
        try:
            rel_parts = path.resolve().relative_to(assets_dir.resolve()).parts
        except ValueError:
            rel_parts = path.parts
        return CANDIDATES_DIR_NAME in rel_parts
    return CANDIDATES_DIR_NAME in path.parts


def discover_style_files(styles_dir: Path) -> list[Path]:
    """Return sorted `*.style.py` files under `styles_dir`."""
    if not styles_dir.is_dir():
        return []
    return sorted(styles_dir.rglob("*.style.py"))


def discover_asset_files(assets_dir: Path, *, include_candidates: bool = False) -> list[Path]:
    """Return sorted `*.asset.py` files under `assets_dir` (excluding `_candidates/` by default)."""
    if not assets_dir.is_dir():
        return []
    files = sorted(assets_dir.rglob("*.asset.py"))
    if include_candidates:
        return files
    return [p for p in files if not is_candidate_path(p, assets_dir)]


def discover_scene_files(assets_dir: Path, *, include_candidates: bool = False) -> list[Path]:
    """Return sorted `*.scene.py` files under `assets_dir` (excluding `_candidates/` by default)."""
    if not assets_dir.is_dir():
        return []
    files = sorted(assets_dir.rglob("*.scene.py"))
    if include_candidates:
        return files
    return [p for p in files if not is_candidate_path(p, assets_dir)]


def discover_ui_files(assets_dir: Path, *, include_candidates: bool = False) -> list[Path]:
    """Return sorted `*.ui.py` files under `assets_dir` (excluding `_candidates/` by default)."""
    if not assets_dir.is_dir():
        return []
    files = sorted(assets_dir.rglob("*.ui.py"))
    if include_candidates:
        return files
    return [p for p in files if not is_candidate_path(p, assets_dir)]


def discover_candidate_groups(assets_dir: Path) -> dict[str, list[Path]]:
    """Return `{group_name: sorted_asset_paths}` under `assets_dir/_candidates/`."""
    cand_root = assets_dir / CANDIDATES_DIR_NAME
    if not cand_root.is_dir():
        return {}
    groups: dict[str, list[Path]] = {}
    for entry in sorted(cand_root.iterdir()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name == "__pycache__":
            continue
        files = sorted(entry.rglob("*.asset.py"))
        if files:
            groups[entry.name] = files
    return groups


def discover_candidate_files(assets_dir: Path, group: str | None = None) -> list[Path]:
    """Return sorted candidate `*.asset.py` files under `assets_dir/_candidates/[group]`."""
    if group is not None:
        group_dir = assets_dir / CANDIDATES_DIR_NAME / group
        if not group_dir.is_dir():
            return []
        return sorted(group_dir.rglob("*.asset.py"))
    files: list[Path] = []
    for group_files in discover_candidate_groups(assets_dir).values():
        files.extend(group_files)
    return files


def _exec_module_from_path(path: Path) -> ModuleType:
    module_name = f"_pixelforge_dyn_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        msg = f"Cannot create module spec for {path}"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exec_module_from_source(source: str, filename: str) -> ModuleType:
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / Path(filename).name
        tmp_path.write_text(source, encoding="utf-8")
        return _exec_module_from_path(tmp_path)


def _extract_style(module: ModuleType, origin: str) -> StylePack:
    style = getattr(module, "STYLE", None)
    if not isinstance(style, StylePack):
        msg = f"Style module {origin} must export `STYLE: StylePack`"
        raise TypeError(msg)
    return style


def _extract_asset(module: ModuleType, origin: str) -> LoadedAsset:
    spec = getattr(module, "SPEC", None)
    render_fn = getattr(module, "render", None)
    if not isinstance(spec, AssetSpec):
        msg = f"Asset module {origin} must export `SPEC: AssetSpec`"
        raise TypeError(msg)
    if not callable(render_fn):
        msg = f"Asset module {origin} must export callable `render(a: Asset) -> None`"
        raise TypeError(msg)
    typed_render = cast(Callable[[Asset], None], render_fn)
    return LoadedAsset(SPEC=spec, render=typed_render)


def _extract_scene(module: ModuleType, origin: str) -> LoadedScene:
    scene = getattr(module, "SCENE", None)
    if not isinstance(scene, SceneSpec):
        msg = f"Scene module {origin} must export `SCENE: SceneSpec`"
        raise TypeError(msg)
    return LoadedScene(SCENE=scene)


def _extract_ui(module: ModuleType, origin: str) -> LoadedUiScreen:
    ui = getattr(module, "UI", None)
    if not isinstance(ui, UiScreenSpec):
        msg = f"UI module {origin} must export `UI: UiScreenSpec`"
        raise TypeError(msg)
    return LoadedUiScreen(UI=ui)


def load_style_module(path: Path) -> StylePack:
    """Load a `StylePack` from a `*.style.py` file."""
    return _extract_style(_exec_module_from_path(path), str(path))


def load_asset_module(path: Path) -> LoadedAsset:
    """Load a `LoadedAsset` (`SPEC` + `render`) from a `*.asset.py` file."""
    return _extract_asset(_exec_module_from_path(path), str(path))


def load_scene_module(path: Path) -> LoadedScene:
    """Load a `LoadedScene` (`SCENE: SceneSpec`) from a `*.scene.py` file."""
    return _extract_scene(_exec_module_from_path(path), str(path))


def load_ui_module(path: Path) -> LoadedUiScreen:
    """Load a `LoadedUiScreen` (`UI: UiScreenSpec`) from a `*.ui.py` file."""
    return _extract_ui(_exec_module_from_path(path), str(path))


def read_git_file(repo_root: Path, file_path: Path, ref: str = "HEAD") -> str | None:
    """Read file contents at `ref` via `git show`, returning `None` if absent at `ref`."""
    if not ref or ref.startswith("-"):
        msg = f"Invalid git ref {ref!r}"
        raise ValueError(msg)

    git_bin = shutil.which("git")
    if git_bin is None:
        msg = "git executable not found on PATH"
        raise RuntimeError(msg)

    try:
        rel_path = file_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        rel_path = file_path.as_posix()

    proc = subprocess.run(
        [git_bin, "-C", str(repo_root), "show", f"{ref}:{rel_path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout


def load_asset_from_git(
    repo_root: Path,
    asset_path: Path,
    ref: str = "HEAD",
) -> LoadedAsset | None:
    """Load an `.asset.py` module from a historical git revision."""
    source = read_git_file(repo_root, asset_path, ref=ref)
    if source is None:
        return None
    module = _exec_module_from_source(source, f"{ref}:{asset_path.as_posix()}")
    return _extract_asset(module, f"{ref}:{asset_path.as_posix()}")


def load_style_from_git(
    repo_root: Path,
    style_path: Path,
    ref: str = "HEAD",
) -> StylePack | None:
    """Load a `.style.py` module from a historical git revision."""
    source = read_git_file(repo_root, style_path, ref=ref)
    if source is None:
        return None
    module = _exec_module_from_source(source, f"{ref}:{style_path.as_posix()}")
    return _extract_style(module, f"{ref}:{style_path.as_posix()}")


def load_scene_from_git(
    repo_root: Path,
    scene_path: Path,
    ref: str = "HEAD",
) -> LoadedScene | None:
    """Load a `.scene.py` module from a historical git revision."""
    source = read_git_file(repo_root, scene_path, ref=ref)
    if source is None:
        return None
    module = _exec_module_from_source(source, f"{ref}:{scene_path.as_posix()}")
    return _extract_scene(module, f"{ref}:{scene_path.as_posix()}")


def load_ui_from_git(
    repo_root: Path,
    ui_path: Path,
    ref: str = "HEAD",
) -> LoadedUiScreen | None:
    """Load a `.ui.py` module from a historical git revision."""
    source = read_git_file(repo_root, ui_path, ref=ref)
    if source is None:
        return None
    module = _exec_module_from_source(source, f"{ref}:{ui_path.as_posix()}")
    return _extract_ui(module, f"{ref}:{ui_path.as_posix()}")


def load_all_styles(styles_dir: Path) -> dict[str, StylePack]:
    """Discover and load all `*.style.py` packs indexed by `StylePack.id`."""
    styles: dict[str, StylePack] = {}
    seen_paths: dict[str, Path] = {}
    for style_path in discover_style_files(styles_dir):
        pack = load_style_module(style_path)
        if pack.id in seen_paths:
            msg = (
                f"Duplicate style ID {pack.id!r} in {style_path} "
                f"(already declared in {seen_paths[pack.id]})"
            )
            raise ValueError(msg)
        seen_paths[pack.id] = style_path
        styles[pack.id] = pack
    return styles


def load_all_assets(assets_dir: Path) -> dict[str, LoadedAsset]:
    """Discover and load all `*.asset.py` modules indexed by `AssetSpec.id`."""
    assets: dict[str, LoadedAsset] = {}
    seen_paths: dict[str, Path] = {}
    for asset_path in discover_asset_files(assets_dir):
        loaded = load_asset_module(asset_path)
        if loaded.SPEC.id in seen_paths:
            msg = (
                f"Duplicate asset ID {loaded.SPEC.id!r} in {asset_path} "
                f"(already declared in {seen_paths[loaded.SPEC.id]})"
            )
            raise ValueError(msg)
        seen_paths[loaded.SPEC.id] = asset_path
        assets[loaded.SPEC.id] = loaded
    return assets


def _check_core_ast(core_dir: Path) -> list[GuardViolation]:
    if not core_dir.is_dir():
        return []
    violations: list[GuardViolation] = []
    for core_file in sorted(core_dir.rglob("*.py")):
        violations.extend(check_ast_file(core_file, scope="core"))
    return violations


def _load_and_check_styles(
    styles_dir: Path,
) -> tuple[dict[str, StylePack], int, list[GuardViolation]]:
    style_files = discover_style_files(styles_dir)
    styles: dict[str, StylePack] = {}
    style_origins: dict[str, Path] = {}
    violations: list[GuardViolation] = []

    for style_path in style_files:
        ast_issues = check_ast_file(style_path, scope="style")
        violations.extend(ast_issues)
        if ast_issues:
            continue
        try:
            pack = load_style_module(style_path)
        except Exception as exc:
            violations.append(
                GuardViolation(
                    file=str(style_path),
                    line=1,
                    col=0,
                    rule="load-error",
                    detail=str(exc),
                )
            )
            continue

        if pack.id in style_origins:
            violations.append(
                GuardViolation(
                    file=str(style_path),
                    line=1,
                    col=0,
                    rule="duplicate-id",
                    detail=(
                        f"Duplicate style ID {pack.id!r} "
                        f"(already declared in {style_origins[pack.id]})"
                    ),
                )
            )
            continue
        style_origins[pack.id] = style_path
        styles[pack.id] = pack

        stub_path = palette_stub_path(style_path)
        expected_stub = generate_palette_stub(pack)
        if not stub_path.is_file():
            violations.append(
                GuardViolation(
                    file=str(style_path),
                    line=1,
                    col=0,
                    rule="palette-stub-missing",
                    detail=f"Missing typed palette stub {stub_path.name} for style {pack.id!r}",
                    severity="warning",
                )
            )
        elif stub_path.read_text(encoding="utf-8") != expected_stub:
            violations.append(
                GuardViolation(
                    file=str(stub_path),
                    line=1,
                    col=0,
                    rule="palette-stub-stale",
                    detail=(
                        f"Typed palette stub {stub_path.name} is out of date for style {pack.id!r}"
                    ),
                    severity="error",
                )
            )

    return styles, len(style_files), violations


def sync_palette_stubs(root: Path) -> list[Path]:
    """Generate or refresh `*_palette.py` stubs for all valid `*.style.py` files."""
    written: list[Path] = []
    for style_path in discover_style_files(root / "styles"):
        if check_ast_file(style_path, scope="style"):
            continue
        pack = load_style_module(style_path)
        stub_path = palette_stub_path(style_path)
        expected = generate_palette_stub(pack)
        if not stub_path.is_file() or stub_path.read_text(encoding="utf-8") != expected:
            written.append(write_palette_stub(style_path, pack))
    return written


def _should_report_path(
    path: Path,
    suffix: str,
    target_paths: set[Path] | None,
    asset_id: str | None,
) -> bool:
    in_target_paths = target_paths is None or path.resolve() in target_paths
    return in_target_paths and (asset_id is None or path.stem.removesuffix(suffix) == asset_id)


def _load_guarded_module[T](
    path: Path,
    suffix: str,
    loader: Callable[[Path], T],
    target_paths: set[Path] | None,
    asset_id: str | None,
) -> tuple[T | None, int, list[GuardViolation]]:
    ast_issues = check_ast_file(path, scope="asset")
    if ast_issues:
        if _should_report_path(path, suffix, target_paths, asset_id):
            return None, 1, ast_issues
        return None, 0, []

    try:
        loaded = loader(path)
    except Exception as exc:
        if _should_report_path(path, suffix, target_paths, asset_id):
            return (
                None,
                1,
                [
                    GuardViolation(
                        file=str(path),
                        line=1,
                        col=0,
                        rule="load-error",
                        detail=str(exc),
                    )
                ],
            )
        return None, 0, []

    return loaded, 0, []


def _file_violation(path: Path, rule: str, detail: str) -> list[GuardViolation]:
    return [GuardViolation(file=str(path), line=1, col=0, rule=rule, detail=detail)]


def _check_duplicate_id(
    path: Path,
    spec_id: str,
    asset_origins: dict[str, Path],
    in_target_paths: bool,
    asset_id: str | None,
) -> tuple[bool, int, list[GuardViolation]]:
    if spec_id not in asset_origins:
        return False, 0, []
    if in_target_paths and (asset_id is None or spec_id == asset_id):
        detail = f"Duplicate asset ID {spec_id!r} (already declared in {asset_origins[spec_id]})"
        return True, 1, _file_violation(path, "duplicate-id", detail)
    return True, 0, []


def _check_single_asset(
    asset_path: Path,
    styles: Mapping[str, StylePack],
    target_paths: set[Path] | None,
    asset_id: str | None,
    strict_orphans: bool,
    strict_craft: bool,
    asset_origins: dict[str, Path],
    loaded_assets_by_id: dict[str, LoadedAsset],
) -> tuple[int, list[GuardViolation]]:
    in_target_paths = target_paths is None or asset_path.resolve() in target_paths
    loaded, checked_delta, pre_violations = _load_guarded_module(
        asset_path, ".asset", load_asset_module, target_paths, asset_id
    )
    if loaded is None:
        return checked_delta, pre_violations

    is_dup, dup_checked, dup_violations = _check_duplicate_id(
        asset_path, loaded.SPEC.id, asset_origins, in_target_paths, asset_id
    )
    if is_dup:
        return dup_checked, dup_violations

    asset_origins[loaded.SPEC.id] = asset_path
    loaded_assets_by_id[loaded.SPEC.id] = loaded

    if not in_target_paths or (asset_id is not None and loaded.SPEC.id != asset_id):
        return 0, []

    style = styles.get(loaded.SPEC.style_id)
    if style is None:
        return 1, _file_violation(
            asset_path,
            "missing-style",
            f"Referenced style {loaded.SPEC.style_id!r} not found in styles/",
        )

    return 1, check_asset_runtime(
        loaded,
        style,
        file_path=str(asset_path),
        strict_orphans=strict_orphans,
        strict_craft=strict_craft,
    )


def _check_single_scene(
    scene_path: Path,
    styles: Mapping[str, StylePack],
    target_paths: set[Path] | None,
    asset_id: str | None,
    asset_origins: dict[str, Path],
    loaded_assets_by_id: Mapping[str, LoadedAsset],
    loaded_scenes_by_id: dict[str, tuple[SceneSpec, str]],
    reported_scene_ids: set[str],
) -> tuple[int, list[GuardViolation]]:
    in_target_paths = target_paths is None or scene_path.resolve() in target_paths
    loaded_scene, checked_delta, pre_violations = _load_guarded_module(
        scene_path, ".scene", load_scene_module, target_paths, asset_id
    )
    if loaded_scene is None:
        return checked_delta, pre_violations

    scene_spec = loaded_scene.SCENE
    is_dup, dup_checked, dup_violations = _check_duplicate_id(
        scene_path, scene_spec.id, asset_origins, in_target_paths, asset_id
    )
    if is_dup:
        return dup_checked, dup_violations

    asset_origins[scene_spec.id] = scene_path
    loaded_scenes_by_id[scene_spec.id] = (scene_spec, str(scene_path))
    if not in_target_paths or (asset_id is not None and scene_spec.id != asset_id):
        return 0, []

    reported_scene_ids.add(scene_spec.id)
    parent = loaded_assets_by_id.get(scene_spec.parent_id)
    if parent is None:
        return 1, _file_violation(
            scene_path,
            "missing-parent",
            f"Parent asset {scene_spec.parent_id!r} not found under assets/",
        )

    missing_style = scene_spec.style_id or parent.SPEC.style_id
    style = styles.get(missing_style)
    if style is None:
        return 1, _file_violation(
            scene_path,
            "missing-style",
            f"Referenced style {missing_style!r} not found in styles/",
        )

    return 1, check_scene_runtime(
        scene_spec,
        parent,
        loaded_assets_by_id,
        style,
        file_path=str(scene_path),
    )


def _check_single_ui(
    ui_path: Path,
    styles: Mapping[str, StylePack],
    target_paths: set[Path] | None,
    asset_id: str | None,
    asset_origins: dict[str, Path],
    loaded_assets_by_id: Mapping[str, LoadedAsset],
    loaded_scenes_by_id: Mapping[str, tuple[SceneSpec, str]],
) -> tuple[int, list[GuardViolation]]:
    in_target_paths = target_paths is None or ui_path.resolve() in target_paths
    loaded_ui, checked_delta, pre_violations = _load_guarded_module(
        ui_path, ".ui", load_ui_module, target_paths, asset_id
    )
    if loaded_ui is None:
        return checked_delta, pre_violations

    ui_spec = loaded_ui.UI
    is_dup, dup_checked, dup_violations = _check_duplicate_id(
        ui_path, ui_spec.id, asset_origins, in_target_paths, asset_id
    )
    if is_dup:
        return dup_checked, dup_violations

    asset_origins[ui_spec.id] = ui_path
    if not in_target_paths or (asset_id is not None and ui_spec.id != asset_id):
        return 0, []

    violations: list[GuardViolation] = []
    if ui_spec.style_id is not None and ui_spec.style_id not in styles:
        violations.extend(
            _file_violation(
                ui_path,
                "missing-style",
                f"Referenced style {ui_spec.style_id!r} not found in styles/",
            )
        )
    if (
        ui_spec.backdrop_scene_id is not None
        and ui_spec.backdrop_scene_id not in loaded_scenes_by_id
        and ui_spec.backdrop_scene_id not in loaded_assets_by_id
    ):
        violations.extend(
            _file_violation(
                ui_path,
                "missing-backdrop",
                f"Backdrop scene or asset {ui_spec.backdrop_scene_id!r} not found under assets/",
            )
        )
    for elem in ui_spec.elements:
        if elem.asset_id is not None and elem.asset_id not in loaded_assets_by_id:
            violations.extend(
                _file_violation(
                    ui_path,
                    "missing-ui-asset",
                    f"UI element asset {elem.asset_id!r} not found under assets/",
                )
            )
    return 1, violations


def run_checks(
    root: Path,
    *,
    asset_id: str | None = None,
    asset_paths: Collection[Path] | None = None,
    strict_orphans: bool = False,
    strict_craft: bool = False,
) -> CheckReport:
    """Run AST static guards and runtime invariant checks across the project."""
    target_paths = {p.resolve() for p in asset_paths} if asset_paths is not None else None
    violations = _check_core_ast(root / "src" / "pixelforge" / "core")
    styles, styles_checked, style_violations = _load_and_check_styles(root / "styles")
    violations.extend(style_violations)

    asset_origins: dict[str, Path] = {}
    loaded_assets_by_id: dict[str, LoadedAsset] = {}
    assets_checked = 0

    for asset_path in discover_asset_files(root / "assets"):
        checked_delta, asset_violations = _check_single_asset(
            asset_path,
            styles,
            target_paths,
            asset_id,
            strict_orphans,
            strict_craft,
            asset_origins,
            loaded_assets_by_id,
        )
        assets_checked += checked_delta
        violations.extend(asset_violations)

    loaded_scenes_by_id: dict[str, tuple[SceneSpec, str]] = {}
    reported_scene_ids: set[str] = set()
    for scene_path in discover_scene_files(root / "assets"):
        checked_delta, scene_violations = _check_single_scene(
            scene_path,
            styles,
            target_paths,
            asset_id,
            asset_origins,
            loaded_assets_by_id,
            loaded_scenes_by_id,
            reported_scene_ids,
        )
        assets_checked += checked_delta
        violations.extend(scene_violations)

    if reported_scene_ids:
        violations.extend(
            check_scene_graph(loaded_scenes_by_id, report_scene_ids=reported_scene_ids)
        )

    for ui_path in discover_ui_files(root / "assets"):
        checked_delta, ui_violations = _check_single_ui(
            ui_path,
            styles,
            target_paths,
            asset_id,
            asset_origins,
            loaded_assets_by_id,
            loaded_scenes_by_id,
        )
        assets_checked += checked_delta
        violations.extend(ui_violations)

    if asset_id is not None and assets_checked == 0:
        violations.append(
            GuardViolation(
                file=str(root / "assets"),
                line=1,
                col=0,
                rule="asset-not-found",
                detail=f"Asset {asset_id!r} not found under assets/",
            )
        )

    errors = sum(1 for v in violations if v.severity == "error")
    warnings = sum(1 for v in violations if v.severity == "warning")
    return CheckReport(
        violations=tuple(violations),
        assets_checked=assets_checked,
        styles_checked=styles_checked,
        errors=errors,
        warnings=warnings,
    )
