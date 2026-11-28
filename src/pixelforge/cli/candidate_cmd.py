"""CLI `candidate` workflow for multi-variant divergence, comparison, and promotion."""

from __future__ import annotations

import ast
import json
import shutil
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pixelforge.cli.new_cmd import (
    AssetKind,
    find_style_path_for_id,
    normalize_entity_id,
    render_asset_skeleton,
)
from pixelforge.cli.output import OutputFn, OutputFormat, emit_check_report
from pixelforge.cli.settings import PixelforgeSettings, resolve_project_style_id
from pixelforge.core.palette_stub import palette_stub_class_name
from pixelforge.core.types import StylePack
from pixelforge.export.bundle import LoadedAsset, RenderedFrame, render_asset_frames
from pixelforge.export.candidate_sheet import (
    CandidateMetrics,
    CandidateSheetEntry,
    CandidateSheetOptions,
    compute_candidate_metrics,
    generate_candidate_sheet,
)
from pixelforge.export.png import frames_to_gif, surface_to_rgba
from pixelforge.guard.ast_rules import check_ast_file
from pixelforge.guard.critic import CriticVerdict
from pixelforge.guard.eval_harness import score_asset_deterministic
from pixelforge.guard.runner import (
    CANDIDATES_DIR_NAME,
    CheckReport,
    discover_asset_files,
    discover_candidate_files,
    discover_candidate_groups,
    load_all_styles,
    load_asset_module,
    run_checks,
    sync_palette_stubs,
)
from pixelforge.guard.runtime_rules import check_asset_runtime
from pixelforge.guard.types import GuardViolation

_MAX_CANDIDATE_COUNT: Final[int] = 32


@dataclass(frozen=True)
class CandidateNewResult:
    """Structured outcome of `pixelforge candidate new`."""

    group: str
    group_dir: Path
    style_id: str
    kind: AssetKind
    files: tuple[tuple[str, Path, int], ...]
    synced_stubs: tuple[Path, ...]
    next_commands: tuple[str, ...]


@dataclass(frozen=True)
class CandidateListEntry:
    """Summary metadata for a single candidate file in `pixelforge candidate list`."""

    group: str
    variant_name: str
    path: Path
    asset_id: str | None
    style_id: str | None
    width: int | None
    height: int | None
    states: tuple[str, ...]
    frames: int | None
    seed: int | None
    load_error: str | None = None


@dataclass(frozen=True)
class EvaluatedCandidate:
    """Loaded, guard-checked, rendered, and deterministically scored candidate asset."""

    variant_name: str
    path: Path
    loaded: LoadedAsset
    style: StylePack
    frames: tuple[RenderedFrame, ...]
    verdict: CriticVerdict
    violations: tuple[GuardViolation, ...]
    metrics: CandidateMetrics


@dataclass(frozen=True)
class PromotedCandidateItem:
    """Single promoted candidate mapping and destination path."""

    candidate: str
    source_path: Path
    final_id: str
    target_path: Path


@dataclass(frozen=True)
class PromoteResult:
    """Structured outcome of `pixelforge candidate promote`."""

    group: str
    dest_dir: Path
    promoted: tuple[PromotedCandidateItem, ...]
    kept_drafts: bool
    removed_group_dir: bool
    check_report: CheckReport


class PromoteCheckError(RuntimeError):
    """Raised when `pixelforge check` fails on promoted candidate assets."""

    def __init__(self, report: CheckReport) -> None:
        self.report = report
        errors = "; ".join(v.format_line() for v in report.violations if v.severity == "error")
        super().__init__(errors or "Guard checks failed on promoted assets")


def validate_group_name(raw_group: str) -> str:
    """Validate a candidate group name against path traversal and unsafe characters."""
    cleaned = raw_group.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or cleaned in {".", ".."}:
        msg = f"Invalid candidate group name {raw_group!r}"
        raise ValueError(msg)
    if cleaned.startswith(".") or cleaned == "__pycache__":
        msg = f"Invalid candidate group name {raw_group!r}"
        raise ValueError(msg)
    return cleaned


def _resolve_candidates_dir(root: Path, group: str, out: str | None) -> Path:
    if out is None:
        return root / "assets" / CANDIDATES_DIR_NAME / group
    candidate = Path(out)
    resolved = (candidate if candidate.is_absolute() else root / candidate).resolve()
    assets_root = (root / "assets").resolve()
    if not resolved.is_relative_to(assets_root):
        msg = f"Candidate output directory {resolved} must remain inside {assets_root}"
        raise ValueError(msg)
    return resolved


def scaffold_candidate_group(
    root: Path,
    *,
    group: str,
    count: int = 3,
    kind: AssetKind = "iso-prop",
    style: str | None = None,
    out: str | None = None,
    force: bool = False,
    settings: PixelforgeSettings,
) -> CandidateNewResult:
    """Scaffold `N` starter candidate `.asset.py` files under `assets/_candidates/<group>/`."""
    group_id = normalize_entity_id(group, suffix="")
    if count < 1 or count > _MAX_CANDIDATE_COUNT:
        msg = f"Candidate count must be between 1 and {_MAX_CANDIDATE_COUNT}, got {count}"
        raise ValueError(msg)

    styles = load_all_styles(root / "styles")
    style_id = resolve_project_style_id(
        explicit_style=style,
        default_style=settings.default_style,
        styles=styles,
        styles_dir=root / "styles",
    )
    pack = styles[style_id]
    synced_stubs = tuple(sync_palette_stubs(root))

    style_path = find_style_path_for_id(root, style_id)
    stub_stem = (
        style_path.name.removesuffix(".style.py")
        if style_path is not None
        else style_id.replace("-", "_")
    )
    stub_module = f"styles.{stub_stem}_palette"
    stub_class = palette_stub_class_name(style_id)

    group_dir = _resolve_candidates_dir(root, group_id, out)
    base_seed = 100 + (zlib.crc32(group_id.encode("utf-8")) % 9000)

    planned: list[tuple[str, Path, int, str]] = []
    for idx in range(1, count + 1):
        variant_id = f"{group_id}_v{idx}"
        file_path = group_dir / f"v{idx}.asset.py"
        if file_path.exists() and not force:
            msg = (
                f"Refusing to overwrite existing candidate {file_path} (pass --force to overwrite)"
            )
            raise FileExistsError(msg)
        seed = base_seed + idx - 1
        source = render_asset_skeleton(
            asset_id=variant_id,
            kind=kind,
            pack=pack,
            stub_module=stub_module,
            stub_class=stub_class,
            seed=seed,
        )
        planned.append((variant_id, file_path, seed, source))

    group_dir.mkdir(parents=True, exist_ok=True)
    written: list[tuple[str, Path, int]] = []
    for variant_id, file_path, seed, source in planned:
        file_path.write_text(source, encoding="utf-8")
        written.append((variant_id, file_path, seed))

    return CandidateNewResult(
        group=group_id,
        group_dir=group_dir,
        style_id=style_id,
        kind=kind,
        files=tuple(written),
        synced_stubs=synced_stubs,
        next_commands=(
            f"pixelforge candidate sheet {group_id}",
            f"pixelforge candidate promote {group_id} v1={group_id}",
        ),
    )


def emit_candidate_new_result(
    result: CandidateNewResult,
    *,
    output_format: OutputFormat,
    out: OutputFn,
) -> None:
    """Emit `pixelforge candidate new` result in `llm`, `json`, or `human` format."""
    if output_format == "json":
        payload = {
            "command": "candidate new",
            "group": result.group,
            "dir": str(result.group_dir),
            "style_id": result.style_id,
            "kind": result.kind,
            "files": [
                {"id": aid, "path": str(path), "seed": seed} for aid, path, seed in result.files
            ],
            "synced_stubs": [str(p) for p in result.synced_stubs],
            "next": list(result.next_commands),
        }
        out(json.dumps(payload, indent=2))
        return

    if output_format == "human":
        out(
            f"Created {len(result.files)} candidate(s) in {result.group_dir} "
            f"(kind: {result.kind}, style: {result.style_id})"
        )
        for aid, path, seed in result.files:
            out(f"  - {aid} (seed={seed}): {path}")
        out(f"Next: {' | '.join(result.next_commands)}")
        return

    out(
        f"CANDIDATE_NEW group={result.group} count={len(result.files)} "
        f"kind={result.kind} style={result.style_id} dir={result.group_dir}"
    )
    for aid, path, seed in result.files:
        out(f"CANDIDATE id={aid} seed={seed} path={path}")
    for stub in result.synced_stubs:
        out(f"STUB_SYNCED {stub}")
    out(f"NEXT {' | '.join(result.next_commands)}")


def collect_candidate_entries(
    root: Path,
    *,
    group: str | None = None,
) -> dict[str, list[CandidateListEntry]]:
    """Discover and summarize candidate variants grouped by directory name."""
    assets_dir = root / "assets"
    if group is not None:
        validated = validate_group_name(group)
        files = discover_candidate_files(assets_dir, group=validated)
        if not files:
            cand_root = assets_dir / CANDIDATES_DIR_NAME
            msg = f"Candidate group {validated!r} not found under {cand_root}"
            raise FileNotFoundError(msg)
        raw_groups = {validated: files}
    else:
        raw_groups = discover_candidate_groups(assets_dir)

    result: dict[str, list[CandidateListEntry]] = {}
    for group_name, paths in raw_groups.items():
        entries: list[CandidateListEntry] = []
        for path in paths:
            variant_name = path.name.removesuffix(".asset.py")
            try:
                loaded = load_asset_module(path)
                spec = loaded.SPEC
                entries.append(
                    CandidateListEntry(
                        group=group_name,
                        variant_name=variant_name,
                        path=path,
                        asset_id=spec.id,
                        style_id=spec.style_id,
                        width=spec.width,
                        height=spec.height,
                        states=spec.states,
                        frames=spec.frames,
                        seed=spec.seed,
                    )
                )
            except Exception as exc:
                entries.append(
                    CandidateListEntry(
                        group=group_name,
                        variant_name=variant_name,
                        path=path,
                        asset_id=None,
                        style_id=None,
                        width=None,
                        height=None,
                        states=(),
                        frames=None,
                        seed=None,
                        load_error=str(exc),
                    )
                )
        result[group_name] = entries
    return result


def list_candidates_workflow(
    root: Path,
    *,
    group: str | None = None,
    output_format: OutputFormat = "llm",
    out: OutputFn,
    err: OutputFn,
) -> int:
    """List candidate groups and variants in `llm`, `json`, or `human` format."""
    try:
        groups = collect_candidate_entries(root, group=group)
    except (ValueError, FileNotFoundError) as exc:
        err(str(exc))
        return 1

    if output_format == "json":
        payload = {
            "command": "candidate list",
            "groups": {
                g: [
                    {
                        "variant": e.variant_name,
                        "id": e.asset_id,
                        "style_id": e.style_id,
                        "size": f"{e.width}x{e.height}" if e.width and e.height else None,
                        "states": list(e.states),
                        "frames": e.frames,
                        "seed": e.seed,
                        "path": str(e.path),
                        "error": e.load_error,
                    }
                    for e in items
                ]
                for g, items in groups.items()
            },
        }
        out(json.dumps(payload, indent=2))
        return 0

    if output_format == "human":
        if not groups:
            out("No candidate groups found under assets/_candidates/.")
            return 0
        for g, items in groups.items():
            out(f"Group '{g}' ({len(items)} variant(s)):")
            for idx, e in enumerate(items, start=1):
                if e.load_error is not None:
                    out(f"  [{idx}] {e.variant_name} — LOAD ERROR: {e.load_error}")
                else:
                    out(
                        f"  [{idx}] {e.variant_name} (id={e.asset_id}, "
                        f"{e.width}x{e.height}, style={e.style_id}, "
                        f"states={','.join(e.states)}, frames={e.frames}, seed={e.seed})"
                    )
        return 0

    total = sum(len(items) for items in groups.values())
    out(f"CANDIDATES groups={len(groups)} total={total}")
    for g, items in groups.items():
        for idx, e in enumerate(items, start=1):
            if e.load_error is not None:
                out(
                    f"GROUP={g} [{idx}] variant={e.variant_name} error={e.load_error} path={e.path}"
                )
            else:
                out(
                    f"GROUP={g} [{idx}] variant={e.variant_name} id={e.asset_id} "
                    f"size={e.width}x{e.height} style={e.style_id} "
                    f"states={','.join(e.states)} frames={e.frames} seed={e.seed} path={e.path}"
                )
    return 0


def evaluate_candidate_file(
    path: Path,
    styles: Mapping[str, StylePack],
    *,
    strict_craft: bool = False,
    variant: str | None = None,
    index: int = 1,
) -> tuple[EvaluatedCandidate | None, list[GuardViolation]]:
    """Evaluate AST, runtime, craft checks, rendered frames, and score for one candidate."""
    variant_name = path.name.removesuffix(".asset.py")
    ast_violations = check_ast_file(path, scope="asset")
    if ast_violations:
        return None, ast_violations

    try:
        loaded = load_asset_module(path)
    except Exception as exc:
        return None, [
            GuardViolation(
                file=str(path),
                line=1,
                col=0,
                rule="load-error",
                detail=str(exc),
            )
        ]

    style = styles.get(loaded.SPEC.style_id)
    if style is None:
        return None, [
            GuardViolation(
                file=str(path),
                line=1,
                col=0,
                rule="missing-style",
                detail=f"Referenced style {loaded.SPEC.style_id!r} not found in styles/",
            )
        ]

    runtime_violations = check_asset_runtime(
        loaded,
        style,
        file_path=str(path),
        strict_craft=strict_craft,
    )
    all_violations = (*ast_violations, *runtime_violations)
    frames = render_asset_frames(loaded, style, variant=variant)
    verdict = score_asset_deterministic(loaded, frames, style, all_violations)

    entry = CandidateSheetEntry(
        variant_name=variant_name,
        spec=loaded.SPEC,
        style=style,
        frames=frames,
        verdict=verdict,
        violations=all_violations,
        source_path=path,
    )
    metrics = compute_candidate_metrics(entry, index=index)
    return (
        EvaluatedCandidate(
            variant_name=variant_name,
            path=path,
            loaded=loaded,
            style=style,
            frames=frames,
            verdict=verdict,
            violations=all_violations,
            metrics=metrics,
        ),
        [],
    )


def _write_candidate_gifs(
    group: str,
    evaluated: Sequence[EvaluatedCandidate],
    previews_dir: Path,
    *,
    variant: str | None,
) -> list[Path]:
    written: list[Path] = []
    group_preview_dir = previews_dir / "candidates" / group
    for cand in evaluated:
        spec = cand.loaded.SPEC
        if spec.frames <= 1:
            continue
        group_preview_dir.mkdir(parents=True, exist_ok=True)
        for state in spec.states:
            state_frames = [
                surface_to_rgba(rf.surface, cand.style, variant=variant, scale=1)
                for rf in cand.frames
                if rf.state == state
            ]
            if not state_frames:
                continue
            gif_path = group_preview_dir / f"{cand.variant_name}_{state}.gif"
            gif_path.write_bytes(frames_to_gif(state_frames, fps=spec.fps))
            written.append(gif_path)
    return written


def render_candidate_sheet_workflow(
    root: Path,
    *,
    group: str,
    sheets_dir: Path,
    previews_dir: Path,
    animate: bool = False,
    strict_craft: bool = False,
    scale: int | None = None,
    variant: str | None = None,
    columns: int | None = None,
    output_format: OutputFormat = "llm",
    out: OutputFn,
    err: OutputFn,
) -> int:
    """Evaluate all candidates in `group` and render `.candidates.contact.png` (+ optional GIFs)."""
    try:
        validated_group = validate_group_name(group)
    except ValueError as exc:
        err(str(exc))
        return 1

    files = discover_candidate_files(root / "assets", group=validated_group)
    if not files:
        err(
            f"Candidate group {validated_group!r} not found or empty under "
            f"{root / 'assets' / CANDIDATES_DIR_NAME}"
        )
        return 1

    try:
        styles = load_all_styles(root / "styles")
    except ValueError as exc:
        err(str(exc))
        return 1

    evaluated: list[EvaluatedCandidate] = []
    blocking_violations: list[GuardViolation] = []
    for idx, cand_path in enumerate(files, start=1):
        cand, pre_violations = evaluate_candidate_file(
            cand_path,
            styles,
            strict_craft=strict_craft,
            variant=variant,
            index=idx,
        )
        if pre_violations:
            blocking_violations.extend(pre_violations)
        elif cand is not None:
            evaluated.append(cand)

    if blocking_violations or not evaluated:
        blocking_report = CheckReport(
            violations=tuple(blocking_violations),
            assets_checked=len(files),
            styles_checked=len(styles),
            errors=sum(1 for v in blocking_violations if v.severity == "error"),
            warnings=sum(1 for v in blocking_violations if v.severity == "warning"),
        )
        emit_check_report(blocking_report, output_format=output_format, out=out, err=err)
        return 1

    sheet_entries = [
        CandidateSheetEntry(
            variant_name=cand.variant_name,
            spec=cand.loaded.SPEC,
            style=cand.style,
            frames=cand.frames,
            verdict=cand.verdict,
            violations=cand.violations,
            source_path=cand.path,
        )
        for cand in evaluated
    ]
    sheet_res = generate_candidate_sheet(
        sheet_entries,
        CandidateSheetOptions(
            group=validated_group,
            variant=variant,
            scale=scale,
            columns=columns,
        ),
    )
    sheets_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = sheets_dir / f"{validated_group}.candidates.contact.png"
    sheet_path.write_bytes(sheet_res.png)

    gif_paths = (
        _write_candidate_gifs(validated_group, evaluated, previews_dir, variant=variant)
        if animate
        else []
    )
    has_errors = any(c.metrics.error_count > 0 for c in evaluated)

    if output_format == "json":
        payload = {
            "command": "candidate sheet",
            "group": validated_group,
            "sheet": str(sheet_path),
            "width": sheet_res.width,
            "height": sheet_res.height,
            "previews": [str(p) for p in gif_paths],
            "passed": not has_errors,
            "candidates": [
                {
                    "index": c.metrics.index,
                    "variant": c.variant_name,
                    "id": c.metrics.id,
                    "score": c.metrics.score,
                    "passed": c.metrics.passed,
                    "coverage_pct": c.metrics.coverage_pct,
                    "color_count": c.metrics.color_count,
                    "orphan_pixels": c.metrics.orphan_pixels,
                    "craft_rules": list(c.metrics.craft_rules),
                    "errors": c.metrics.error_count,
                    "warnings": c.metrics.warning_count,
                }
                for c in evaluated
            ],
        }
        out(json.dumps(payload, indent=2))
        return 1 if has_errors else 0

    if output_format == "human":
        out(f"Candidate contact sheet written: {sheet_path} ({sheet_res.width}x{sheet_res.height})")
        for c in evaluated:
            m = c.metrics
            rules = ", ".join(m.craft_rules) if m.craft_rules else "clean"
            out(
                f"  [{m.index}] {c.variant_name} ({m.id}): score={m.score}/100 "
                f"cov={m.coverage_pct:.1f}% colors={m.color_count} "
                f"orphans={m.orphan_pixels} rules={rules}"
            )
        for gif_path in gif_paths:
            out(f"Animated preview: {gif_path}")
        return 1 if has_errors else 0

    out(
        f"CANDIDATE_SHEET group={validated_group} count={len(evaluated)} "
        f"sheet={sheet_path} size={sheet_res.width}x{sheet_res.height} "
        f"status={'fail' if has_errors else 'pass'}"
    )
    for c in evaluated:
        m = c.metrics
        rules_csv = ",".join(m.craft_rules) if m.craft_rules else "none"
        out(
            f"[{m.index}] variant={c.variant_name} id={m.id} score={m.score}/100 "
            f"cov={m.coverage_pct:.1f}% colors={m.color_count} orphans={m.orphan_pixels} "
            f"errors={m.error_count} warnings={m.warning_count} rules={rules_csv}"
        )
    for gif_path in gif_paths:
        out(f"PREVIEW_GIF {gif_path}")
    return 1 if has_errors else 0


def _find_spec_id_node(tree: ast.Module) -> ast.Constant:
    for stmt in tree.body:
        target_name: str | None = None
        value_node: ast.expr | None = None
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            if isinstance(stmt.targets[0], ast.Name):
                target_name = stmt.targets[0].id
                value_node = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            target_name = stmt.target.id
            value_node = stmt.value
        if target_name != "SPEC" or not isinstance(value_node, ast.Call):
            continue
        for kw in value_node.keywords:
            if kw.arg == "id":
                if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    return kw.value
                msg = "SPEC.id must be a static string literal for safe promotion"
                raise ValueError(msg)
        if value_node.args:
            first = value_node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                return first
            msg = "SPEC.id positional argument must be a static string literal for safe promotion"
            raise ValueError(msg)
    msg = "Candidate module does not define `SPEC = AssetSpec(id=...)` with a string literal id"
    raise ValueError(msg)


def rewrite_asset_spec_id(source: str, new_id: str) -> str:
    """Safely rewrite `SPEC.id` in an `.asset.py` source string using AST exact byte offsets."""
    normalized_id = normalize_entity_id(new_id, suffix=".asset.py")
    tree = ast.parse(source)
    id_node = _find_spec_id_node(tree)
    if id_node.end_lineno is None or id_node.end_col_offset is None:
        msg = "Unable to resolve AST source span for SPEC.id"
        raise ValueError(msg)

    lines = source.splitlines(keepends=True)
    start_idx = id_node.lineno - 1
    end_idx = id_node.end_lineno - 1
    start_line_bytes = lines[start_idx].encode("utf-8")
    end_line_bytes = lines[end_idx].encode("utf-8")
    prefix = start_line_bytes[: id_node.col_offset].decode("utf-8")
    suffix = end_line_bytes[id_node.end_col_offset :].decode("utf-8")
    replacement = f"{prefix}{normalized_id!r}{suffix}"
    return "".join([*lines[:start_idx], replacement, *lines[end_idx + 1 :]])


def parse_promote_selection(
    raw_selections: Sequence[str],
    *,
    group: str,
    as_id: str | None = None,
) -> list[tuple[str, str]]:
    """Parse `<cand>[=<final_id>]` promote arguments into `(candidate_ref, final_id)` pairs."""
    if not raw_selections:
        msg = "At least one candidate selection is required"
        raise ValueError(msg)

    validated_group = validate_group_name(group)
    default_final = normalize_entity_id(as_id if as_id is not None else validated_group, suffix="")

    if len(raw_selections) > 1 and as_id is not None:
        msg = "--as can only be used when promoting a single candidate"
        raise ValueError(msg)

    parsed: list[tuple[str, str]] = []
    seen_targets: set[str] = set()
    for raw in raw_selections:
        token = raw.strip()
        if not token:
            msg = "Empty candidate selection entry"
            raise ValueError(msg)
        if "=" in token:
            cand_ref, raw_final = token.split("=", 1)
            cand_ref = cand_ref.strip()
            if not cand_ref:
                msg = f"Missing candidate name in selection {raw!r}"
                raise ValueError(msg)
            if as_id is not None and len(raw_selections) == 1:
                msg = "Cannot combine '--as' with explicit 'candidate=final_id' mapping"
                raise ValueError(msg)
            final_id = normalize_entity_id(raw_final, suffix=".asset.py")
        else:
            if len(raw_selections) > 1:
                msg = (
                    f"Multiple selections require explicit '<candidate>=<final_id>' "
                    f"mappings (missing '=' in {raw!r})"
                )
                raise ValueError(msg)
            cand_ref = token
            final_id = default_final

        if final_id in seen_targets:
            msg = f"Duplicate destination asset ID {final_id!r} in promotion selection"
            raise ValueError(msg)
        seen_targets.add(final_id)
        parsed.append((cand_ref, final_id))
    return parsed


def _resolve_dest_dir(root: Path, dest: str | None) -> Path:
    assets_root = (root / "assets").resolve()
    if dest is None or not dest.strip():
        return assets_root
    raw = dest.strip()
    candidate = Path(raw)
    if candidate.is_absolute():
        msg = f"Destination subdirectory {dest!r} must be relative to assets/"
        raise ValueError(msg)
    if ".." in candidate.parts:
        msg = f"Destination subdirectory {dest!r} must not contain '..'"
        raise ValueError(msg)
    resolved = (assets_root / candidate).resolve()
    if not resolved.is_relative_to(assets_root):
        msg = f"Destination subdirectory {dest!r} escapes assets/"
        raise ValueError(msg)
    rel_parts = resolved.relative_to(assets_root).parts
    if CANDIDATES_DIR_NAME in rel_parts:
        msg = f"Destination subdirectory {dest!r} must not target {CANDIDATES_DIR_NAME}/"
        raise ValueError(msg)
    return resolved


def _match_candidate_file(
    cand_ref: str,
    files: Sequence[Path],
    loaded_by_path: Mapping[Path, LoadedAsset | None],
) -> Path:
    normalized_ref = cand_ref.removesuffix(".asset.py")
    for path in files:
        if path.name.removesuffix(".asset.py") == normalized_ref:
            return path
    for path in files:
        loaded = loaded_by_path.get(path)
        if loaded is not None and loaded.SPEC.id == cand_ref:
            return path
    if cand_ref.isdigit():
        idx = int(cand_ref)
        if 1 <= idx <= len(files):
            return files[idx - 1]
    available = ", ".join(p.name.removesuffix(".asset.py") for p in files)
    msg = f"Unknown candidate {cand_ref!r} (available: {available})"
    raise ValueError(msg)


def _existing_production_ids(assets_dir: Path) -> dict[str, Path]:
    existing: dict[str, Path] = {}
    for path in discover_asset_files(assets_dir):
        try:
            loaded = load_asset_module(path)
        except ImportError, SyntaxError, TypeError, ValueError, OSError:
            continue
        existing[loaded.SPEC.id] = path.resolve()
    return existing


def promote_candidates(
    root: Path,
    *,
    group: str,
    selections: Sequence[tuple[str, str]],
    dest: str | None = None,
    keep: bool = False,
    force: bool = False,
) -> PromoteResult:
    """Promote selected candidate(s) into `assets/`, rewrite `SPEC.id`, and verify with `check`."""
    validated_group = validate_group_name(group)
    group_dir = root / "assets" / CANDIDATES_DIR_NAME / validated_group
    files = discover_candidate_files(root / "assets", group=validated_group)
    if not files:
        msg = (
            f"Candidate group {validated_group!r} not found or empty under "
            f"{root / 'assets' / CANDIDATES_DIR_NAME}"
        )
        raise FileNotFoundError(msg)

    dest_dir = _resolve_dest_dir(root, dest)
    loaded_by_path: dict[Path, LoadedAsset | None] = {}
    for path in files:
        try:
            loaded_by_path[path] = load_asset_module(path)
        except Exception:
            loaded_by_path[path] = None

    existing_prod_ids = _existing_production_ids(root / "assets")
    planned: list[tuple[PromotedCandidateItem, str]] = []
    seen_sources: set[Path] = set()
    for cand_ref, final_id in selections:
        src_path = _match_candidate_file(cand_ref, files, loaded_by_path)
        if src_path in seen_sources:
            msg = f"Candidate {src_path.name} selected more than once"
            raise ValueError(msg)
        seen_sources.add(src_path)

        target_path = (dest_dir / f"{final_id}.asset.py").resolve()
        if target_path.exists() and not force:
            msg = f"Refusing to overwrite existing production asset {target_path} (use --force)"
            raise FileExistsError(msg)
        conflict_path = existing_prod_ids.get(final_id)
        if conflict_path is not None and conflict_path != target_path:
            msg = (
                f"Production asset ID {final_id!r} already declared in {conflict_path}; "
                "choose a distinct final ID"
            )
            raise FileExistsError(msg)

        rewritten = rewrite_asset_spec_id(src_path.read_text(encoding="utf-8"), final_id)
        planned.append(
            (
                PromotedCandidateItem(
                    candidate=src_path.name.removesuffix(".asset.py"),
                    source_path=src_path,
                    final_id=final_id,
                    target_path=target_path,
                ),
                rewritten,
            )
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    backups: dict[Path, str | None] = {}
    try:
        for item, rewritten in planned:
            backups[item.target_path] = (
                item.target_path.read_text(encoding="utf-8") if item.target_path.exists() else None
            )
            item.target_path.write_text(rewritten, encoding="utf-8")

        target_paths = [item.target_path for item, _ in planned]
        report = run_checks(root, asset_paths=target_paths)
        if not report.passed:
            raise PromoteCheckError(report)
    except Exception:
        for path, old_content in backups.items():
            if old_content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(old_content, encoding="utf-8")
        raise

    removed_group = False
    if not keep and group_dir.is_dir():
        shutil.rmtree(group_dir)
        removed_group = True
        cand_root = root / "assets" / CANDIDATES_DIR_NAME
        if cand_root.is_dir() and not any(cand_root.iterdir()):
            cand_root.rmdir()

    return PromoteResult(
        group=validated_group,
        dest_dir=dest_dir,
        promoted=tuple(item for item, _ in planned),
        kept_drafts=keep,
        removed_group_dir=removed_group,
        check_report=report,
    )


def promote_candidates_workflow(
    root: Path,
    *,
    group: str,
    selections: Sequence[str],
    dest: str | None = None,
    as_id: str | None = None,
    keep: bool = False,
    force: bool = False,
    output_format: OutputFormat = "llm",
    out: OutputFn,
    err: OutputFn,
) -> int:
    """CLI/MCP wrapper for `pixelforge candidate promote`."""
    try:
        parsed_selections = parse_promote_selection(selections, group=group, as_id=as_id)
        result = promote_candidates(
            root,
            group=group,
            selections=parsed_selections,
            dest=dest,
            keep=keep,
            force=force,
        )
    except PromoteCheckError as exc:
        emit_check_report(exc.report, output_format=output_format, out=out, err=err)
        return 1
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        err(str(exc))
        return 1

    if output_format == "json":
        payload = {
            "command": "candidate promote",
            "group": result.group,
            "dest_dir": str(result.dest_dir),
            "kept_drafts": result.kept_drafts,
            "removed_group_dir": result.removed_group_dir,
            "promoted": [
                {
                    "candidate": item.candidate,
                    "final_id": item.final_id,
                    "source_path": str(item.source_path),
                    "target_path": str(item.target_path),
                }
                for item in result.promoted
            ],
            "check_passed": result.check_report.passed,
        }
        out(json.dumps(payload, indent=2))
        return 0

    if output_format == "human":
        for item in result.promoted:
            out(f"Promoted {item.candidate} -> {item.final_id} ({item.target_path})")
        if result.removed_group_dir:
            out(f"Removed candidate drafts for '{result.group}'.")
        return 0

    out(
        f"CANDIDATE_PROMOTE group={result.group} count={len(result.promoted)} "
        f"kept={str(result.kept_drafts).lower()} check=pass"
    )
    for item in result.promoted:
        out(f"PROMOTED {item.candidate} -> id={item.final_id} path={item.target_path}")
    return 0
