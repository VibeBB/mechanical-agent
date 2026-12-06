from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from mech.cli import main


def _write_brief(tmp_path: Path, brief_dict: dict[str, Any]) -> Path:
    path = tmp_path / "demo.brief.json"
    path.write_text(json.dumps(brief_dict), encoding="utf-8")
    return path


def test_cli_doctor(capsys: pytest.CaptureFixture[str]):
    assert main(["doctor"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] in {"pass", "fail"}


def test_cli_author(
    enclosure_brief_dict: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
):
    brief_path = _write_brief(tmp_path, enclosure_brief_dict)
    out_dir = tmp_path / "out"
    rc = main(["author", "--brief", str(brief_path), "--out", str(out_dir)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "pass"
    assert (out_dir / "design-report.json").exists()


def test_cli_author_bad_brief_exits(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    brief_path = tmp_path / "bad.json"
    brief_path.write_text("{broken", encoding="utf-8")
    rc = main(["author", "--brief", str(brief_path), "--out", str(tmp_path / "o")])
    assert rc != 0


def test_cli_gates(
    enclosure_brief_dict: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
):
    brief_path = _write_brief(tmp_path, enclosure_brief_dict)
    out_dir = tmp_path / "out"
    assert main(["export", "--brief", str(brief_path), "--out", str(out_dir)]) == 0
    capsys.readouterr()
    rc = main(["gates", "--brief", str(brief_path), "--out", str(out_dir)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "pass"


def test_cli_export(
    enclosure_brief_dict: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
):
    brief_path = _write_brief(tmp_path, enclosure_brief_dict)
    out_dir = tmp_path / "out"
    rc = main(["export", "--brief", str(brief_path), "--out", str(out_dir)])
    assert rc == 0
    assert any(out_dir.glob("*.step"))


def test_cli_intake(
    enclosure_brief_dict: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
):
    from mech.brief import DesignBrief, brief_sha256

    brief = DesignBrief.model_validate(enclosure_brief_dict)
    brief_path = _write_brief(tmp_path, enclosure_brief_dict)
    intake = {
        "brief_sha256": brief_sha256(brief),
        "requirements": [{"id": "R1", "text": "all", "source": "user", "speaker": "user"}],
        "assumptions": [],
        "open_questions": [],
        "part_sources": {p: ["R1"] for p in brief.part_ids()},
        "feature_sources": {f: ["R1"] for f in brief.feature_ids()},
    }
    intake_path = tmp_path / "i.json"
    intake_path.write_text(json.dumps(intake), encoding="utf-8")
    rc = main(["intake", "--brief", str(brief_path), "--intake", str(intake_path)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "ready"


def _tool_payload(result: Any) -> Any:
    text = result.content[0].text
    return json.loads(text)


def test_mcp_doctor():
    from mech.mcp_server import call_tool

    result = call_tool("mech_doctor", {})
    assert not result.is_error
    payload = _tool_payload(result)
    assert payload["verdict"] in {"pass", "fail"}


def test_mcp_standards_threads():
    from mech.mcp_server import call_tool

    result = call_tool("mech_standards", {"kind": "threads"})
    assert not result.is_error
    payload = _tool_payload(result)
    assert "M5" in json.dumps(payload)


def test_mcp_fit_lookup():
    from mech.mcp_server import call_tool

    result = call_tool(
        "mech_fit_lookup",
        {
            "nominal_mm": 20,
            "hole_class": "H7",
            "shaft_class": "g6",
            "intent": "clearance",
        },
    )
    assert not result.is_error
    payload = _tool_payload(result)
    assert payload["fit"]["classification"] == "clearance"


def test_mcp_validate_brief(enclosure_brief_dict: dict[str, Any]):
    from mech.mcp_server import call_tool

    result = call_tool("mech_validate_brief", {"brief": enclosure_brief_dict})
    assert not result.is_error
    payload = _tool_payload(result)
    assert payload["brief"]["design_type"] == "enclosure"


def test_mcp_unknown_tool_fail_closed():
    from mech.mcp_server import call_tool

    result = call_tool("mech_nonsense", {})
    assert result.is_error


def test_mcp_bad_arguments_fail_closed():
    from mech.mcp_server import call_tool

    result = call_tool("mech_validate_brief", {"brief": {"design_type": "x"}})
    assert result.is_error


def test_mcp_rejects_paths_outside_workspace(
    enclosure_brief_dict: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    from mech.mcp_server import call_tool

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(workspace))
    traversal = call_tool(
        "mech_render", {"workspace": str(workspace), "dxf_path": "../outside.dxf"}
    )
    absolute = call_tool(
        "mech_export_envelope",
        {
            "workspace": str(workspace),
            "brief": enclosure_brief_dict,
            "out_path": str(tmp_path / "outside.envelope.json"),
        },
    )

    assert traversal.is_error
    assert absolute.is_error
    assert "outside the workspace" in _tool_payload(traversal)["failure_reason"]
    assert "outside the workspace" in _tool_payload(absolute)["failure_reason"]


def test_mcp_export_envelope_accepts_relative_workspace_path(
    enclosure_brief_dict: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    from mech.mcp_server import call_tool

    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    selected = tmp_path / "selected"
    selected.mkdir()
    brief = {
        **enclosure_brief_dict,
        "harness_anchors": [
            {"name": "fixture", "kind": "clip", "position_mm": [0, 0, 0]},
        ],
    }
    result = call_tool(
        "mech_export_envelope",
        {"workspace": str(selected), "brief": brief, "out_path": "contracts/demo.envelope.json"},
    )

    assert not result.is_error
    assert (selected / "contracts" / "demo.envelope.json").is_file()


def test_mcp_gate_checks_use_selected_workspace(
    enclosure_brief_dict: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    from mech import gates
    from mech.mcp_server import call_tool

    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    selected = tmp_path / "selected"
    selected.mkdir()
    original = gates.run_gates

    def run_gates(*args: Any, **kwargs: Any):
        assert kwargs["workspace"] == selected
        return original(*args, **kwargs)

    monkeypatch.setattr(gates, "run_gates", run_gates)
    result = call_tool(
        "mech_author",
        {
            "workspace": str(selected),
            "brief": enclosure_brief_dict,
            "out_dir": "out",
            "render": False,
        },
    )
    assert not result.is_error


def test_mcp_board_import_uses_selected_workspace(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from mech import board_geometry
    from mech.mcp_server import call_tool

    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    selected = tmp_path / "selected"
    selected.mkdir()
    path = selected / "board.json"
    path.write_text("{}", encoding="utf-8")

    def load_geometry(geometry_path: Path):
        assert geometry_path == path
        return object()

    monkeypatch.setattr(board_geometry, "load_geometry", load_geometry)
    suggestion: dict[str, Any] = {"board": {}}

    def suggest_board(*_args: object) -> dict[str, Any]:
        return suggestion

    monkeypatch.setattr(board_geometry, "suggest_board", suggest_board)
    result = call_tool(
        "mech_board_import", {"workspace": str(selected), "geometry_path": path.name}
    )
    assert not result.is_error


def test_mcp_tool_annotations():
    from mech.mcp_server import tool_specs

    write_tools = {
        "mech_author",
        "mech_gates",
        "mech_export_envelope",
        "mech_sim_request",
        "mech_appearance",
        "mech_board_envelope",
        "mech_render",
        "mech_render_views",
        "mech_render_section",
        "mech_record_decision",
        "mech_record_impression",
        "mech_record_vision_review",
        "mech_record_reconcile",
        "mech_record_insight",
        "mech_record_song_receipt",
        "mech_record_read",
        "mech_ux_respond",
    }
    tools = tool_specs()
    assert {tool.name for tool in tools} == {
        "mech_doctor",
        "mech_standards",
        "mech_validate_brief",
        "mech_intake",
        "mech_fit_lookup",
        "mech_author",
        "mech_gates",
        "mech_export_envelope",
        "mech_board_import",
        "mech_sim_request",
        "mech_appearance",
        "mech_board_envelope",
        "mech_dxf_lint",
        "mech_render",
        "mech_render_views",
        "mech_render_section",
        "mech_record_decision",
        "mech_record_impression",
        "mech_record_vision_review",
        "mech_records_status",
        "mech_record_reconcile",
        "mech_record_insight",
        "mech_record_song_receipt",
        "mech_record_read",
        "mech_records_digest",
        "mech_records_search",
        "mech_ux_inbox",
        "mech_ux_respond",
    }
    for tool in tools:
        annotations = tool.annotations
        assert annotations is not None
        assert annotations.title
        assert annotations.read_only_hint is (tool.name not in write_tools)
        assert annotations.destructive_hint is (tool.name in write_tools)
        assert annotations.idempotent_hint is True
        assert annotations.open_world_hint is False


def test_cli_author_renders_and_gates_rerun(
    brief_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Author-time renders are L2: listed in JSON+report, never in the
    manifest, and a gates re-run on the rendered dir still passes."""
    import shutil

    if shutil.which("rsvg-convert") is None:
        pytest.skip("rsvg-convert not installed")
    import json

    out_dir = tmp_path / "out"
    rc = main(["author", "--brief", str(brief_path), "--out", str(out_dir)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "pass"
    renders = cast(list[dict[str, Any]], payload["renders"])
    assert isinstance(renders, list) and renders
    assert {r["kind"] for r in renders} == {"dxf", "views"}
    for entry in renders:
        assert Path(entry["png_path"]).is_file()
        assert len(entry["image_sha256"]) == 64
    report = json.loads((out_dir / "design-report.json").read_text(encoding="utf-8"))
    assert report["renders"]["status"] == "ok"
    points = cast(list[dict[str, Any]], report["vision_points"])
    assert [p["image_path"] for p in points] == [r["png_path"] for r in renders]
    checklists = {p["checklist"] for p in points}
    assert checklists <= {"dxf_outline", "assembly_render", "part_render"}
    assert "assembly_render" in checklists and "part_render" in checklists
    assert all(p["record_with"] == "mech_record_vision_review" for p in points)
    md = (out_dir / "design-report.md").read_text(encoding="utf-8")
    assert "Renders (advisory" in md
    # extra PNG/SVG files are not manifest entries: re-running gates passes
    rc = main(["gates", "--brief", str(brief_path), "--out", str(out_dir)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "pass"


def test_cli_author_no_render(
    brief_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import json

    out_dir = tmp_path / "out"
    rc = main(["author", "--brief", str(brief_path), "--out", str(out_dir), "--no-render"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert "renders" not in payload
    assert not list(out_dir.glob("*.views.png"))


def test_mcp_author_inline_views_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    import shutil

    if shutil.which("rsvg-convert") is None:
        pytest.skip("rsvg-convert not installed")
    from mcp import types

    from mech.mcp_server import call_tool

    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    brief_dict = json.loads(
        (Path(__file__).resolve().parent.parent / "examples" / "enclosure.brief.json").read_text()
    )
    result = call_tool(
        "mech_author", {"brief": brief_dict, "out_dir": "out", "workspace": str(tmp_path)}
    )
    assert not result.is_error
    images = [c for c in result.content if isinstance(c, types.ImageContent)]
    assert len(images) == 1 and images[0].mime_type == "image/png"
    text = result.content[0]
    assert isinstance(text, types.TextContent)
    payload = json.loads(text.text)
    assert payload["verdict"] == "pass"
    views = [r for r in payload["renders"] if r["kind"] == "views"]
    assert views and Path(views[0]["png_path"]).name.endswith(".views.png")
    assert images[0].meta is not None
    claim = images[0].meta["vibebb_image_identity"]
    assert claim["path"] == str(Path(views[0]["png_path"]).resolve())
    assert claim["owner_plugin"] == "mech"
    metadata = [json.loads(c.text) for c in result.content if isinstance(c, types.TextContent)]
    assert any(m.get("inline_images") for m in metadata)
