"""CLI `watch` incremental rebuild loop and studio server orchestration."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from pixelforge.cli.candidate_cmd import (
    PromoteCheckError,
    evaluate_candidate_file,
    promote_candidates,
)
from pixelforge.cli.new_cmd import normalize_entity_id
from pixelforge.cli.output import OutputFn, OutputFormat
from pixelforge.cli.watch_graph import (
    WatchGraph,
    diff_watch_graph,
    seed_watch_graph_metadata,
    snapshot_candidate_mtimes,
    snapshot_watch_mtimes,
)
from pixelforge.cli.watch_render import (
    render_watch_full,
    render_watch_incremental,
)
from pixelforge.core.types import StylePack
from pixelforge.export.atlas import AtlasFormat
from pixelforge.export.bundle import ExportBundleOptions, export_rendered_frames_bundle
from pixelforge.export.studio import (
    CandidateBundleEntry,
    PromoteHandler,
    StudioPromoteConflictError,
    StudioPromoteValidationError,
    StudioServer,
    StudioState,
)
from pixelforge.guard.runner import (
    CheckReport,
    discover_asset_files,
    discover_candidate_groups,
    load_all_styles,
    run_checks,
)


def _emit_watch_serve(url: str, output_format: OutputFormat, out: OutputFn) -> None:
    if output_format == "json":
        out(json.dumps({"event": "serve", "url": url}))
        return
    if output_format == "human":
        out(f"preview studio listening at {url}")
        return
    out(f"watch event=serve url={url}")


def _sync_studio(
    root: Path,
    graph: WatchGraph,
    studio_state: StudioState | None,
    *,
    variant: str | None = None,
    sync_candidates: bool = False,
    last_error: str | None = None,
) -> None:
    if studio_state is None:
        return
    cand_entries: dict[str, CandidateBundleEntry] | None = None
    merged_error = last_error
    if sync_candidates:
        cand_entries, cand_errors = _build_studio_candidates(
            root, graph.styles_by_id, variant=variant
        )
        if cand_errors and merged_error is None:
            merged_error = "; ".join(cand_errors)
    studio_state.sync(
        graph.styles_by_id,
        graph.bundles_by_id,
        scenes=graph.scenes_by_id,
        assets_by_id=graph.assets_by_id,
        candidates=cand_entries,
        last_error=merged_error,
    )


def _build_studio_candidates(
    root: Path,
    styles: Mapping[str, StylePack],
    *,
    variant: str | None,
) -> tuple[dict[str, CandidateBundleEntry], list[str]]:
    groups = discover_candidate_groups(root / "assets")
    entries: dict[str, CandidateBundleEntry] = {}
    errors: list[str] = []
    bundle_opts = ExportBundleOptions(variant=variant, emissive=True)
    for group_name, paths in groups.items():
        for idx, cand_path in enumerate(paths, start=1):
            evaluated, pre_violations = evaluate_candidate_file(
                cand_path,
                styles,
                strict_craft=False,
                variant=variant,
                index=idx,
            )
            if pre_violations:
                errors.extend(v.format_line() for v in pre_violations)
                continue
            if evaluated is None:
                continue
            bundle = export_rendered_frames_bundle(
                evaluated.loaded.SPEC,
                evaluated.frames,
                evaluated.style,
                bundle_opts,
            )
            item = CandidateBundleEntry(
                group=group_name,
                variant_name=evaluated.variant_name,
                source_path=evaluated.path,
                bundle=bundle,
                verdict=evaluated.verdict,
                metrics=evaluated.metrics,
            )
            entries[item.key] = item
    return entries, errors


def _sync_studio_candidates(
    root: Path,
    graph: WatchGraph,
    studio_state: StudioState | None,
    *,
    variant: str | None,
) -> None:
    if studio_state is None:
        return
    styles = graph.styles_by_id
    if not styles:
        try:
            styles = load_all_styles(root / "styles")
            graph.styles_by_id = dict(styles)
        except ValueError as exc:
            studio_state.set_error(str(exc))
            return
    entries, errors = _build_studio_candidates(root, styles, variant=variant)
    studio_state.sync_candidates(
        entries,
        styles=styles,
        last_error="; ".join(errors) if errors else None,
    )


def _make_studio_promote_handler(
    root: Path,
    graph: WatchGraph,
    studio_state: StudioState,
    watch_lock: threading.RLock,
    *,
    asset_id: str | None,
    out_dir: Path,
    sheets_dir: Path,
    sheet: bool,
    options: ExportBundleOptions,
    indexed_ts: bool,
    indexed_ts_lazy: bool,
    ui_css: bool,
    ui_svelte: bool,
    out: OutputFn,
    err: OutputFn,
) -> PromoteHandler:
    def _handle_promote(
        group: str,
        selections: Sequence[tuple[str, str]],
        dest: str | None,
        keep: bool,
        force: bool,
    ) -> dict[str, object]:
        normalized = [
            (cand, normalize_entity_id(final_id, suffix=".asset.py"))
            for cand, final_id in selections
        ]
        with watch_lock:
            try:
                result = promote_candidates(
                    root,
                    group=group,
                    selections=normalized,
                    dest=dest,
                    keep=keep,
                    force=force,
                )
            except PromoteCheckError as exc:
                violations = [
                    {
                        "file": v.file,
                        "line": v.line,
                        "col": v.col,
                        "rule": v.rule,
                        "severity": v.severity,
                        "detail": v.detail,
                    }
                    for v in exc.report.violations
                ]
                raise StudioPromoteValidationError(str(exc), violations=violations) from exc
            except FileExistsError as exc:
                raise StudioPromoteConflictError(str(exc)) from exc

            cur_styles, cur_assets, cur_scenes = snapshot_watch_mtimes(root)
            graph.candidate_mtimes = snapshot_candidate_mtimes(root)
            _process_watch_change(
                root,
                graph,
                cur_styles,
                cur_assets,
                cur_scenes,
                asset_id=asset_id,
                out_dir=out_dir,
                sheets_dir=sheets_dir,
                sheet=sheet,
                options=options,
                indexed_ts=indexed_ts,
                indexed_ts_lazy=indexed_ts_lazy,
                ui_css=ui_css,
                ui_svelte=ui_svelte,
                studio_state=studio_state,
                sync_candidates=True,
                out=out,
                err=err,
            )
            return {
                "ok": True,
                "group": result.group,
                "revision": studio_state.revision,
                "keptDrafts": result.kept_drafts,
                "removedGroupDir": result.removed_group_dir,
                "promoted": [
                    {
                        "candidate": item.candidate,
                        "final_id": item.final_id,
                        "target_path": str(item.target_path),
                    }
                    for item in result.promoted
                ],
            }

    return _handle_promote


def _format_check_errors(report: CheckReport) -> str:
    return "; ".join(v.format_line() for v in report.violations if v.severity == "error")


def _emit_watch_stop(output_format: OutputFormat, out: OutputFn) -> None:
    if output_format == "json":
        out(json.dumps({"event": "stop"}))
        return
    if output_format == "human":
        out("watch stopped")
        return
    out("watch event=stop")


def _emit_check_violations(violations: Sequence[object], out: OutputFn, err: OutputFn) -> None:
    from pixelforge.guard.types import GuardViolation

    for v in violations:
        if isinstance(v, GuardViolation):
            (err if v.severity == "error" else out)(v.format_line())


def _filter_watch_targets_for_asset(
    asset_id: str,
    affected_paths: set[Path],
    affected_scene_paths: set[Path],
    cur_assets: dict[Path, int],
    cur_scenes: dict[Path, int],
    deleted_ids: set[str],
    graph: WatchGraph,
) -> tuple[set[Path], set[Path]] | None:
    target_paths = {
        p
        for p in affected_paths
        if graph.asset_meta_by_path.get(p, (None, None))[0] == asset_id
        or (p in cur_assets and graph.asset_meta_by_path.get(p) is None)
    }
    target_scenes = {
        p
        for p in affected_scene_paths
        if graph.scene_meta_by_path.get(p, (None, None, ()))[0] == asset_id
        or (p in cur_scenes and graph.scene_meta_by_path.get(p) is None)
    }
    if not target_paths and not target_scenes and asset_id not in deleted_ids:
        return None
    return (target_paths, target_scenes)


def _process_watch_change(
    root: Path,
    graph: WatchGraph,
    cur_styles: dict[Path, int],
    cur_assets: dict[Path, int],
    cur_scenes: dict[Path, int],
    *,
    asset_id: str | None,
    out_dir: Path,
    sheets_dir: Path,
    sheet: bool,
    options: ExportBundleOptions,
    indexed_ts: bool,
    indexed_ts_lazy: bool,
    ui_css: bool = False,
    ui_svelte: bool = False,
    studio_state: StudioState | None = None,
    sync_candidates: bool = False,
    out: OutputFn,
    err: OutputFn,
) -> None:
    affected_paths, affected_scene_paths, affected_styles, deleted_ids = diff_watch_graph(
        graph, cur_styles, cur_assets, cur_scenes
    )
    if not graph.initial_render_done:
        report = run_checks(root, asset_id=asset_id)
        _emit_check_violations(report.violations, out, err)
        if report.passed:
            ok = render_watch_full(
                root,
                graph,
                asset_id=asset_id,
                out_dir=out_dir,
                sheets_dir=sheets_dir,
                sheet=sheet,
                options=options,
                indexed_ts=indexed_ts,
                indexed_ts_lazy=indexed_ts_lazy,
                ui_css=ui_css,
                ui_svelte=ui_svelte,
                out=out,
                err=err,
            )
            if ok:
                _sync_studio(
                    root,
                    graph,
                    studio_state,
                    variant=options.variant,
                    sync_candidates=sync_candidates,
                    last_error=None,
                )
        elif studio_state is not None:
            studio_state.set_error(_format_check_errors(report))
        return

    if asset_id is not None:
        filtered = _filter_watch_targets_for_asset(
            asset_id,
            affected_paths,
            affected_scene_paths,
            cur_assets,
            cur_scenes,
            deleted_ids,
            graph,
        )
        if filtered is None:
            return
        affected_paths, affected_scene_paths = filtered

    check_paths = affected_paths | affected_scene_paths
    if check_paths:
        report = run_checks(root, asset_id=asset_id, asset_paths=check_paths)
        _emit_check_violations(report.violations, out, err)
        if not report.passed:
            if studio_state is not None:
                studio_state.set_error(_format_check_errors(report))
            return

    ok = render_watch_incremental(
        root,
        graph,
        affected_asset_paths=affected_paths,
        affected_scene_paths=affected_scene_paths,
        affected_style_ids=affected_styles,
        deleted_asset_ids=deleted_ids,
        asset_id=asset_id,
        out_dir=out_dir,
        sheets_dir=sheets_dir,
        sheet=sheet,
        options=options,
        indexed_ts=indexed_ts,
        indexed_ts_lazy=indexed_ts_lazy,
        ui_css=ui_css,
        ui_svelte=ui_svelte,
        out=out,
        err=err,
    )
    if ok:
        _sync_studio(
            root,
            graph,
            studio_state,
            variant=options.variant,
            sync_candidates=sync_candidates,
            last_error=None,
        )


def _init_watch_session(
    root: Path,
    *,
    asset_id: str | None,
    out_dir: Path,
    sheets_dir: Path,
    sheet: bool,
    options: ExportBundleOptions,
    indexed_ts: bool,
    indexed_ts_lazy: bool,
    ui_css: bool = False,
    ui_svelte: bool = False,
    output_format: OutputFormat,
    studio_state: StudioState | None = None,
    out: OutputFn,
    err: OutputFn,
) -> WatchGraph:
    style_mtimes, asset_mtimes, scene_mtimes = snapshot_watch_mtimes(root)
    candidate_mtimes = snapshot_candidate_mtimes(root) if studio_state is not None else {}
    graph = WatchGraph(
        style_mtimes=style_mtimes,
        asset_mtimes=asset_mtimes,
        scene_mtimes=scene_mtimes,
        candidate_mtimes=candidate_mtimes,
        output_format=output_format,
    )
    seed_watch_graph_metadata(graph)
    if studio_state is not None and not discover_asset_files(root / "assets") and candidate_mtimes:
        _sync_studio_candidates(root, graph, studio_state, variant=options.variant)
        return graph

    report = run_checks(root, asset_id=asset_id)
    if report.passed:
        ok = render_watch_full(
            root,
            graph,
            asset_id=asset_id,
            out_dir=out_dir,
            sheets_dir=sheets_dir,
            sheet=sheet,
            options=options,
            indexed_ts=indexed_ts,
            indexed_ts_lazy=indexed_ts_lazy,
            ui_css=ui_css,
            ui_svelte=ui_svelte,
            out=out,
            err=err,
        )
        if ok:
            _sync_studio(
                root,
                graph,
                studio_state,
                variant=options.variant,
                sync_candidates=bool(candidate_mtimes),
                last_error=None,
            )
    else:
        _emit_check_violations(report.violations, out, err)
        if studio_state is not None:
            studio_state.set_error(_format_check_errors(report))
            if candidate_mtimes:
                _sync_studio_candidates(root, graph, studio_state, variant=options.variant)
    return graph


def watch_loop(
    root: Path,
    *,
    asset_id: str | None,
    out_dir: Path,
    sheets_dir: Path,
    previews_dir: Path,
    sheet: bool,
    emissive: bool | None,
    lut: bool,
    normals: bool = False,
    height: bool = False,
    indexed_ts: bool,
    indexed_ts_lazy: bool = False,
    ui_css: bool = False,
    ui_svelte: bool = False,
    atlas: AtlasFormat | None = None,
    scale: int,
    variant: str | None,
    output_format: OutputFormat = "llm",
    out: OutputFn,
    err: OutputFn,
    interval: float = 0.5,
    max_cycles: int | None = None,
    serve: bool = False,
    serve_host: str = "127.0.0.1",
    serve_port: int = 4173,
) -> int:
    """Poll `.asset.py` and `.style.py` mtimes and incrementally rebuild affected assets."""
    _ = previews_dir
    options = ExportBundleOptions(
        variant=variant,
        scale=scale,
        emissive=emissive,
        lut=lut,
        normals=normals,
        height=height,
        animate=False,
        atlas=atlas,
    )
    watch_lock = threading.RLock()
    studio_state = StudioState() if serve else None
    studio_server = (
        StudioServer(studio_state, host=serve_host, port=serve_port)
        if studio_state is not None
        else None
    )
    graph = _init_watch_session(
        root,
        asset_id=asset_id,
        out_dir=out_dir,
        sheets_dir=sheets_dir,
        sheet=sheet,
        options=options,
        indexed_ts=indexed_ts,
        indexed_ts_lazy=indexed_ts_lazy,
        ui_css=ui_css,
        ui_svelte=ui_svelte,
        output_format=output_format,
        studio_state=studio_state,
        out=out,
        err=err,
    )
    if studio_state is not None:
        studio_state.promote_handler = _make_studio_promote_handler(
            root,
            graph,
            studio_state,
            watch_lock,
            asset_id=asset_id,
            out_dir=out_dir,
            sheets_dir=sheets_dir,
            sheet=sheet,
            options=options,
            indexed_ts=indexed_ts,
            indexed_ts_lazy=indexed_ts_lazy,
            ui_css=ui_css,
            ui_svelte=ui_svelte,
            out=out,
            err=err,
        )

    cycles = 0
    try:
        if studio_server is not None:
            url = studio_server.start()
            _emit_watch_serve(url, output_format, out)
        while max_cycles is None or cycles < max_cycles:
            time.sleep(interval)
            cycles += 1
            with watch_lock:
                cur_styles, cur_assets, cur_scenes = snapshot_watch_mtimes(root)
                cur_candidates = snapshot_candidate_mtimes(root) if studio_state is not None else {}
                watch_changed = (
                    cur_styles != graph.style_mtimes
                    or cur_assets != graph.asset_mtimes
                    or cur_scenes != graph.scene_mtimes
                )
                cand_changed = studio_state is not None and cur_candidates != graph.candidate_mtimes
                styles_changed = cur_styles != graph.style_mtimes
                if not watch_changed and not cand_changed:
                    continue
                if watch_changed:
                    if cand_changed or styles_changed:
                        graph.candidate_mtimes = cur_candidates
                    _process_watch_change(
                        root,
                        graph,
                        cur_styles,
                        cur_assets,
                        cur_scenes,
                        asset_id=asset_id,
                        out_dir=out_dir,
                        sheets_dir=sheets_dir,
                        sheet=sheet,
                        options=options,
                        indexed_ts=indexed_ts,
                        indexed_ts_lazy=indexed_ts_lazy,
                        ui_css=ui_css,
                        ui_svelte=ui_svelte,
                        studio_state=studio_state,
                        sync_candidates=(cand_changed or styles_changed),
                        out=out,
                        err=err,
                    )
                elif studio_state is not None and (cand_changed or styles_changed):
                    graph.candidate_mtimes = cur_candidates
                    _sync_studio_candidates(root, graph, studio_state, variant=variant)
    except KeyboardInterrupt:
        _emit_watch_stop(output_format, out)
    finally:
        if studio_server is not None:
            studio_server.stop()
    return 0


__all__ = ["watch_loop"]
