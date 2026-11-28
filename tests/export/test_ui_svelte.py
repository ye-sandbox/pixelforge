"""Hermetic unit and CLI tests for `--ui-svelte` Svelte 5 + TS UI primitives kit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pixelforge.cli.main import main
from pixelforge.export.ui_svelte import generate_ui_svelte, write_ui_svelte

_EXPECTED_FILES = (
    "types.ts",
    "bridge.ts",
    "PixelViewport.svelte",
    "PixelPanel.svelte",
    "PixelButton.svelte",
    "PixelText.svelte",
    "PixelBar.svelte",
    "PixelSlot.svelte",
    "PixelModal.svelte",
    "index.ts",
)


def test_generate_ui_svelte_emits_all_primitives_and_bridge_contracts(tmp_path: Path) -> None:
    """`generate_ui_svelte` emits all 7 Svelte 5 primitives, types, bridge, and barrel."""
    result = generate_ui_svelte()
    assert tuple(result.files.keys()) == _EXPECTED_FILES

    written = write_ui_svelte(result, tmp_path)
    assert len(written) == len(_EXPECTED_FILES)
    for rel in _EXPECTED_FILES:
        assert (tmp_path / "ui-svelte" / rel).is_file()

    types_ts = result.files["types.ts"]
    assert 'from "../manifest"' in types_ts
    assert "PixelForgeAssetId" in types_ts
    assert "PixelForgeAssetState" in types_ts
    assert "IndexedBufferSource" in types_ts

    bridge_ts = result.files["bridge.ts"]
    assert "normalizeIntegerScale" in bridge_ts
    assert "blitIndexedToCanvas" in bridge_ts
    assert "nineSliceClass" in bridge_ts
    assert "bitmapFontClass" in bridge_ts
    assert "cursorClass" in bridge_ts
    assert "resolveSpriteUrl" in bridge_ts

    for component in (
        "PixelViewport.svelte",
        "PixelPanel.svelte",
        "PixelButton.svelte",
        "PixelText.svelte",
        "PixelBar.svelte",
        "PixelSlot.svelte",
        "PixelModal.svelte",
    ):
        src = result.files[component]
        assert "$props()" in src
        assert '<script lang="ts"' in src

    assert 'role="progressbar"' in result.files["PixelBar.svelte"]
    assert 'role="dialog"' in result.files["PixelModal.svelte"]
    assert "aria-pressed={selected}" in result.files["PixelSlot.svelte"]


def test_cli_render_watch_and_profiles_emit_ui_svelte(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`render --ui-svelte`, `pixelforge.toml`, and `watch --ui-svelte` emit `ui-svelte/`."""
    assert main(["init", "--root", str(tmp_path), "--style", "sweetie-16"]) == 0
    assert (
        main(
            [
                "new",
                "ui-kit",
                "hud",
                "--theme",
                "pixel_chamfer",
                "--no-sheet",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()

    # 1. Explicit --ui-svelte on render
    assert (
        main(
            [
                "render",
                "--ui-css",
                "--ui-svelte",
                "--format",
                "json",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["ui_css"] is True
    assert payload["ui_svelte"] is True
    for rel in _EXPECTED_FILES:
        assert (tmp_path / "dist" / "ui-svelte" / rel).is_file()

    # 2. pixelforge.toml `targets = ["png", "ui-css", "ui-svelte"]` enables ui_svelte
    (tmp_path / "pixelforge.toml").write_text(
        'out = "svelte_dist"\ntargets = ["png", "ui-css", "ui-svelte"]\n',
        encoding="utf-8",
    )
    assert main(["render", "--root", str(tmp_path)]) == 0
    assert (tmp_path / "svelte_dist" / "ui-svelte" / "PixelButton.svelte").is_file()

    # 3. Explicit --no-ui-svelte overrides pixelforge.toml
    assert (
        main(
            [
                "render",
                "--no-ui-svelte",
                "--out",
                "no_svelte",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert not (tmp_path / "no_svelte" / "ui-svelte").exists()

    # 4. `pixelforge watch --ui-svelte --max-cycles 1` emits ui-svelte/
    assert (
        main(
            [
                "watch",
                "--ui-svelte",
                "--out",
                "watch_svelte",
                "--interval",
                "0.01",
                "--max-cycles",
                "1",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert (tmp_path / "watch_svelte" / "ui-svelte" / "index.ts").is_file()
