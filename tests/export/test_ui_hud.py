"""Hermetic tests for `.ui.py` HUD composition, contact sheets, guards, CLI, and critic."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from PIL import Image

from pixelforge.cli.main import main
from pixelforge.cli.scaffold import scaffold_project
from pixelforge.core.builder import Asset
from pixelforge.core.prefabs.ui import UiPalette, ui_panel, ui_panel_margins
from pixelforge.core.surface import IndexedSurface
from pixelforge.core.types import AssetSpec, NineSliceMargins, StylePack
from pixelforge.export.bundle import LoadedAsset
from pixelforge.export.scene import LoadedScene, SceneMountSpec, SceneSpec
from pixelforge.export.ui_hud import blit_nine_slice, compose_hud
from pixelforge.export.ui_hud_models import (
    UiElementSpec,
    UiHudCompositionError,
    UiScreenSpec,
)
from pixelforge.export.ui_hud_sheet import generate_hud_sheet
from pixelforge.guard.critic import (
    CriticAssetInput,
    build_critic_payload,
    build_system_prompt,
)
from pixelforge.guard.runner import load_all_styles, run_checks


def _setup_hud_project(tmp_path: Path) -> tuple[Path, dict[str, StylePack]]:
    scaffold_project(tmp_path, style_id="homelab-16bit")
    styles = load_all_styles(tmp_path / "styles")

    # Add a 9-slice panel asset and a scene backdrop for HUD testing.
    panel_code = '''"""9-slice HUD panel."""
from __future__ import annotations
from pixelforge.core import Asset, AssetSpec
from pixelforge.core.prefabs.ui import UiPalette, ui_panel, ui_panel_margins

SPEC = AssetSpec(
    id="hud_panel",
    style_id="homelab-16bit",
    perspective="top-down",
    width=24,
    height=24,
    states=("default",),
    nine_slice=ui_panel_margins(0, 0, 24, 24, beveled=True, corner_cut=1),
)

def render(a: Asset[object]) -> None:
    pal = UiPalette.from_style(a)
    ui_panel(a, 0, 0, 24, 24, pal, beveled=True, corner_cut=1)
'''
    (tmp_path / "assets" / "hud_panel.asset.py").write_text(panel_code, encoding="utf-8")

    backdrop_code = '''"""Simple room backdrop asset."""
from __future__ import annotations
from pixelforge.core import Asset, AssetSpec
from pixelforge.core.prefabs.ui import UiPalette

SPEC = AssetSpec(
    id="room_bg",
    style_id="homelab-16bit",
    perspective="top-down",
    width=160,
    height=100,
    states=("idle",),
)

def render(a: Asset[object]) -> None:
    pal = UiPalette.from_style(a)
    a.rect(0, 0, 160, 100, color=pal.bg_dark)
    a.rect(16, 16, 128, 68, color=pal.bg_light)
'''
    (tmp_path / "assets" / "room_bg.asset.py").write_text(backdrop_code, encoding="utf-8")

    scene_code = '''"""Room backdrop scene."""
from __future__ import annotations
from pixelforge import SceneSpec

SCENE = SceneSpec(
    id="room_scene",
    parent_id="room_bg",
    style_id="homelab-16bit",
)
'''
    (tmp_path / "assets" / "room_scene.scene.py").write_text(scene_code, encoding="utf-8")

    ui_code = '''"""Main HUD screen."""
from __future__ import annotations
from pixelforge import UiElementSpec, UiScreenSpec

UI = UiScreenSpec(
    id="main_hud",
    style_id="homelab-16bit",
    viewport_width=320,
    viewport_height=200,
    backdrop_scene_id="room_scene",
    elements=(
        UiElementSpec(
            id="top_bar",
            asset_id="hud_panel",
            anchor="top_center",
            x=0,
            y=4,
            width=180,
            height=20,
            text="CPU 42%  MEM 68%",
            font="4x6",
            text_align="center",
            role="hud",
        ),
        UiElementSpec(
            id="action_hint",
            anchor="bottom_left",
            x=8,
            y=-6,
            text="AÇÃO: INSPECIONAR",
            font="4x6",
            text_outline=True,
            role="hud",
        ),
    ),
)
'''
    (tmp_path / "assets" / "main_hud.ui.py").write_text(ui_code, encoding="utf-8")
    return tmp_path, styles


def test_ui_element_spec_requires_asset_or_text() -> None:
    with pytest.raises(ValueError, match="at least one of `asset_id` or `text`"):
        UiElementSpec(id="empty")


def test_blit_nine_slice_preserves_corners_and_validates_min_size() -> None:
    src = IndexedSurface(12, 12)
    src.clear(1)
    src.put(0, 0, 10)
    src.put(11, 0, 11)
    src.put(0, 11, 12)
    src.put(11, 11, 13)
    margins = NineSliceMargins(left=3, right=3, top=3, bottom=3)

    stretched = blit_nine_slice(src, margins, 28, 20)
    assert stretched.width == 28
    assert stretched.height == 20
    assert stretched.get(0, 0) == 10
    assert stretched.get(27, 0) == 11
    assert stretched.get(0, 19) == 12
    assert stretched.get(27, 19) == 13

    with pytest.raises(UiHudCompositionError, match="smaller than minimum margin box"):
        blit_nine_slice(src, margins, 4, 10)


def test_compose_hud_with_scene_backdrop_and_sheet(tmp_path: Path) -> None:
    root, styles = _setup_hud_project(tmp_path)
    style = styles["homelab-16bit"]

    # Build in-memory modules to test pure export composition directly.
    panel_spec = AssetSpec(
        id="hud_panel",
        style_id="homelab-16bit",
        perspective="top-down",
        width=24,
        height=24,
        states=("default",),
        nine_slice=ui_panel_margins(0, 0, 24, 24, beveled=True, corner_cut=1),
    )

    def _render_panel(a: Asset[Any]) -> None:
        pal = UiPalette.from_style(a)
        ui_panel(a, 0, 0, 24, 24, pal, beveled=True, corner_cut=1)

    bg_spec = AssetSpec(
        id="room_bg",
        style_id="homelab-16bit",
        perspective="top-down",
        width=160,
        height=100,
        states=("idle",),
    )

    def _render_bg(a: Asset[Any]) -> None:
        pal = UiPalette.from_style(a)
        a.rect(0, 0, 160, 100, color=pal.bg_dark)

    assets_by_id = {
        "hud_panel": LoadedAsset(SPEC=panel_spec, render=_render_panel),
        "room_bg": LoadedAsset(SPEC=bg_spec, render=_render_bg),
    }
    scenes_by_id = {
        "room_scene": LoadedScene(
            SCENE=SceneSpec(
                id="room_scene",
                parent_id="room_bg",
                style_id="homelab-16bit",
                mounts=tuple[SceneMountSpec, ...](),
            )
        )
    }
    ui_spec = UiScreenSpec(
        id="test_hud",
        style_id="homelab-16bit",
        viewport_width=320,
        viewport_height=200,
        backdrop_scene_id="room_scene",
        elements=(
            UiElementSpec(
                id="top_bar",
                asset_id="hud_panel",
                anchor="top_center",
                y=4,
                width=160,
                height=20,
                text="CPU 42%",
                text_align="center",
            ),
            UiElementSpec(
                id="oob_label",
                anchor="top_left",
                x=-4,
                y=2,
                text="CLIP",
            ),
        ),
    )

    result = compose_hud(ui_spec, assets_by_id, scenes_by_id, styles)
    assert result.viewport_width == 320
    assert result.viewport_height == 200
    assert result.out_of_bounds_count == 1
    assert 0.0 < result.hud_coverage_ratio < 0.25
    assert result.placements[0].dest_x == (320 - 160) // 2
    assert result.placements[0].dest_y == 4

    sheet = generate_hud_sheet(result, style)
    assert sheet.width > 320
    assert sheet.height > 200
    with Image.open(io.BytesIO(sheet.png)) as img:
        assert img.size == (sheet.width, sheet.height)

    with pytest.raises(UiHudCompositionError, match="clips viewport"):
        compose_hud(ui_spec, assets_by_id, scenes_by_id, styles, strict_bounds=True)
    assert (root / "assets" / "main_hud.ui.py").is_file()


def test_run_checks_validates_ui_files(tmp_path: Path) -> None:
    root, _ = _setup_hud_project(tmp_path)
    report = run_checks(root)
    assert report.passed, f"Unexpected violations: {report.violations}"

    bad_ui = root / "assets" / "bad_hud.ui.py"
    bad_ui.write_text(
        'import random\nfrom pixelforge import UiScreenSpec\nUI = UiScreenSpec(id="bad")\n',
        encoding="utf-8",
    )
    bad_report = run_checks(root)
    assert not bad_report.passed
    assert any(v.rule == "no-stdlib-random" for v in bad_report.violations)


def test_cli_compose_hud_and_critic_ui_hud(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = _setup_hud_project(tmp_path)

    exit_code = main(
        [
            "compose",
            "main_hud",
            "--hud",
            "--sheet",
            "--viewport",
            "320x200",
            "--json",
            "--root",
            str(root),
        ]
    )
    assert exit_code == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["ui_id"] == "main_hud"
    assert payload["viewport_width"] == 320
    assert payload["viewport_height"] == 200
    assert payload["elements_count"] == 2
    assert payload["out_of_bounds_count"] == 0
    assert Path(payload["png"]).is_file()
    assert Path(payload["sheet"]).is_file()

    # Verify ui_hud critic prompt & CLI integration using MockTransport.
    ui_prompt = build_system_prompt("ui_hud")
    assert "Category focus (ui_hud)" in ui_prompt
    assert "HUD-to-gameplay ratio" in ui_prompt

    captured_requests: list[dict[str, Any]] = []

    def _handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_requests.append(body)
        return httpx2.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "score": 88,
                                    "criteria": {
                                        "silhouette_1x": 18,
                                        "lighting_consistency": 17,
                                        "cluster_cleanliness": 18,
                                        "state_frame_legibility": 18,
                                        "anchors_and_palette": 17,
                                    },
                                    "summary": (
                                        "Crisp 1x HUD with strong contrast and low coverage."
                                    ),
                                    "strengths": ["Clear 4x6 typography on beveled panel"],
                                    "findings": [],
                                    "fixes": [],
                                }
                            )
                        }
                    }
                ]
            },
        )

    transport = httpx2.MockTransport(_handler)
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:3000/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-test")

    orig_client = httpx2.Client

    def _mock_client(
        *,
        base_url: str = "",
        timeout: float = 120.0,
        transport: httpx2.BaseTransport | None = None,
    ) -> httpx2.Client:
        _ = transport
        return orig_client(base_url=base_url, timeout=timeout, transport=mock_transport)

    mock_transport = transport
    monkeypatch.setattr(httpx2, "Client", _mock_client)

    critic_code = main(
        [
            "critic",
            "main_hud",
            "--json",
            "--root",
            str(root),
        ]
    )
    assert critic_code == 0
    critic_out = json.loads(capsys.readouterr().out)
    assert critic_out["passed"] is True
    assert critic_out["verdicts"][0]["asset_id"] == "main_hud"
    assert critic_out["verdicts"][0]["kind"] == "ui_hud"
    assert critic_out["verdicts"][0]["category"] == "ui_hud"
    assert len(captured_requests) == 1
    user_text = captured_requests[0]["messages"][1]["content"][0]["text"]
    assert "Viewport: 320x200" in user_text
    assert "HUD coverage ratio:" in user_text


def test_build_critic_payload_supports_ui_hud() -> None:
    spec = AssetSpec(
        id="demo_hud",
        style_id="homelab-16bit",
        perspective="top-down",
        width=320,
        height=200,
        states=("default",),
    )
    payload = build_critic_payload(
        CriticAssetInput(
            spec=spec,
            kind="ui_hud",
            category="ui_hud",
            contact_sheet_png=b"png",
            scene_context=("Viewport: 320x200", "HUD coverage ratio: 12.0%"),
        )
    )
    assert "Category focus (ui_hud)" in payload["messages"][0]["content"]
    assert "HUD coverage ratio: 12.0%" in payload["messages"][1]["content"][0]["text"]
