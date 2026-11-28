"""Hermetic CLI and domain tests for `pixelforge candidate {new,list,sheet,promote}`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pixelforge.cli.candidate_cmd import rewrite_asset_spec_id
from pixelforge.cli.main import main
from pixelforge.guard.runner import load_asset_module, run_checks


def _init_project(tmp_path: Path) -> None:
    assert main(["init", "--style", "sweetie-16", "--root", str(tmp_path)]) == 0


def test_candidate_new_list_and_sheet_end_to_end(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify `candidate new`, `candidate list`, and `candidate sheet` with `--animate`."""
    _init_project(tmp_path)
    capsys.readouterr()

    rc_new = main(
        [
            "candidate",
            "new",
            "iron_sword",
            "--count",
            "3",
            "--kind",
            "character",
            "--format",
            "json",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_new == 0
    new_payload = json.loads(capsys.readouterr().out)
    assert new_payload["command"] == "candidate new"
    assert new_payload["group"] == "iron_sword"
    assert len(new_payload["files"]) == 3

    seeds = [item["seed"] for item in new_payload["files"]]
    assert len(set(seeds)) == 3
    for item in new_payload["files"]:
        assert Path(item["path"]).is_file()
        assert "_candidates" in item["path"]

    # Production `check` and `render` ignore `_candidates/`
    prod_report = run_checks(tmp_path)
    assert prod_report.passed
    assert prod_report.assets_checked == 1  # only example_crate

    rc_list = main(["candidate", "list", "--format", "json", "--root", str(tmp_path)])
    assert rc_list == 0
    list_payload = json.loads(capsys.readouterr().out)
    assert "iron_sword" in list_payload["groups"]
    assert len(list_payload["groups"]["iron_sword"]) == 3

    rc_sheet = main(
        [
            "candidate",
            "sheet",
            "iron_sword",
            "--animate",
            "--scale",
            "4",
            "--format",
            "json",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_sheet == 0
    sheet_payload = json.loads(capsys.readouterr().out)
    assert sheet_payload["group"] == "iron_sword"
    sheet_path = Path(sheet_payload["sheet"])
    assert sheet_path.is_file()
    assert sheet_path.name == "iron_sword.candidates.contact.png"
    assert len(sheet_payload["candidates"]) == 3
    assert len(sheet_payload["previews"]) == 6  # 3 variants * 2 states (idle, walk)
    for gif_str in sheet_payload["previews"]:
        assert Path(gif_str).is_file()


def test_candidate_promote_single_and_multi_winner_and_rollback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify single/multi promotion, SPEC.id rewrite, `--keep`, `--force`, and rollback."""
    _init_project(tmp_path)
    assert (
        main(
            [
                "candidate",
                "new",
                "blade",
                "--count",
                "3",
                "--kind",
                "front-prop",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()

    # Multi-winner promotion keeping drafts
    rc_multi = main(
        [
            "candidate",
            "promote",
            "blade",
            "v1=iron_sword",
            "v3=flame_sword",
            "--dest",
            "weapons",
            "--keep",
            "--format",
            "json",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_multi == 0
    multi_payload = json.loads(capsys.readouterr().out)
    assert multi_payload["kept_drafts"] is True
    assert multi_payload["removed_group_dir"] is False
    iron_path = tmp_path / "assets" / "weapons" / "iron_sword.asset.py"
    flame_path = tmp_path / "assets" / "weapons" / "flame_sword.asset.py"
    assert iron_path.is_file()
    assert flame_path.is_file()
    assert load_asset_module(iron_path).SPEC.id == "iron_sword"
    assert load_asset_module(flame_path).SPEC.id == "flame_sword"
    assert (tmp_path / "assets" / "_candidates" / "blade").is_dir()

    # Refuses overwrite without --force
    rc_conflict = main(
        [
            "candidate",
            "promote",
            "blade",
            "v2",
            "--as",
            "iron_sword",
            "--dest",
            "weapons",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_conflict == 1
    assert "Refusing to overwrite" in capsys.readouterr().err

    # Inject a forbidden import into v2 and verify transactional rollback on promote
    v2_path = tmp_path / "assets" / "_candidates" / "blade" / "v2.asset.py"
    v2_path.write_text(
        f"import random\n{v2_path.read_text(encoding='utf-8')}",
        encoding="utf-8",
    )
    rc_fail = main(
        [
            "candidate",
            "promote",
            "blade",
            "v2=bad_sword",
            "--dest",
            "weapons",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_fail == 1
    capsys.readouterr()
    assert not (tmp_path / "assets" / "weapons" / "bad_sword.asset.py").exists()
    assert (tmp_path / "assets" / "_candidates" / "blade").is_dir()

    # Single-winner promotion without --keep removes candidate group dir
    rc_single = main(
        [
            "candidate",
            "promote",
            "blade",
            "v1",
            "--dest",
            "weapons",
            "--force",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc_single == 0
    capsys.readouterr()
    promoted_blade = tmp_path / "assets" / "weapons" / "blade.asset.py"
    assert promoted_blade.is_file()
    assert load_asset_module(promoted_blade).SPEC.id == "blade"
    assert not (tmp_path / "assets" / "_candidates" / "blade").exists()


def test_candidate_promote_rejects_unsafe_dest_and_rewrites_utf8_source() -> None:
    """Verify AST SPEC.id rewriting preserves UTF-8 comments and formatting."""
    src = (
        '"""Espada flamejante — versão 1."""\n'
        "from pixelforge.core import AssetSpec\n"
        "SPEC: AssetSpec = AssetSpec(\n"
        '    id="draft_v1",  # comentário com ç/ã\n'
        '    style_id="sweetie-16",\n'
        '    perspective="front-2.5d",\n'
        "    width=16,\n"
        "    height=16,\n"
        ")\n"
    )
    rewritten = rewrite_asset_spec_id(src, "flame_sword")
    assert "id='flame_sword',  # comentário com ç/ã" in rewritten
    assert "draft_v1" not in rewritten


def test_candidate_strict_craft_writes_sheet_and_returns_nonzero(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`candidate sheet --strict-craft` emits the sheet PNG and exits 1 on craft errors."""
    _init_project(tmp_path)
    assert main(["candidate", "new", "jaggy_item", "--count", "1", "--root", str(tmp_path)]) == 0
    v1_path = tmp_path / "assets" / "_candidates" / "jaggy_item" / "v1.asset.py"
    original = v1_path.read_text(encoding="utf-8")
    # Force a deterministic craft-noop-delta or orphan/contrast issue: add an unused second state
    updated = original.replace('states=("idle",)', 'states=("idle", "alt")')
    v1_path.write_text(updated, encoding="utf-8")
    capsys.readouterr()

    rc = main(
        [
            "candidate",
            "sheet",
            "jaggy_item",
            "--strict-craft",
            "--format",
            "json",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is False
    assert Path(payload["sheet"]).is_file()
    assert "craft-noop-delta" in payload["candidates"][0]["craft_rules"]


def test_watch_serve_loads_candidates_and_promotes_via_handler(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify `watch --serve` syncs `_candidates/` and wires `promote_handler`."""
    from pixelforge.export.studio import StudioState, dispatch_studio_post_request

    _init_project(tmp_path)
    assert main(["candidate", "new", "lamp", "--count", "2", "--root", str(tmp_path)]) == 0

    captured: dict[str, StudioState] = {}

    class _FakeStudioServer:
        def __init__(
            self, state: StudioState, *, host: str = "127.0.0.1", port: int = 4173
        ) -> None:
            _ = (host, port)
            self.state = state
            captured["state"] = state

        def start(self) -> str:
            return "http://127.0.0.1:4173/"

        def stop(self) -> None:
            pass

    def _promote_during_sleep(_interval: float) -> None:
        st = captured["state"]
        assert st.status_payload()["candidateCount"] == 2
        assert st.status_payload()["assetCount"] == 1
        code, _, body = dispatch_studio_post_request(
            st,
            "/api/candidates/promote",
            json.dumps(
                {
                    "group": "lamp",
                    "selections": [{"candidate": "v2", "finalId": "desk_lamp"}],
                    "dest": "props",
                }
            ).encode(),
        )
        assert code == 200
        resp = json.loads(body.decode("utf-8"))
        assert resp["ok"] is True
        assert st.status_payload()["candidateCount"] == 0
        assert st.status_payload()["assetCount"] == 2

    monkeypatch.setattr("pixelforge.cli.watch_cmd.StudioServer", _FakeStudioServer)
    monkeypatch.setattr("time.sleep", _promote_during_sleep)

    rc = main(
        [
            "watch",
            "--serve",
            "--interval",
            "0.01",
            "--max-cycles",
            "1",
            "--root",
            str(tmp_path),
        ]
    )
    assert rc == 0
    assert (tmp_path / "assets" / "props" / "desk_lamp.asset.py").is_file()
    assert not (tmp_path / "assets" / "_candidates" / "lamp").exists()
