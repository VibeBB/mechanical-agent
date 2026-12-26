"""Expose the mech deterministic entry points over a stdio MCP transport.

Every tool returns a JSON text payload mirroring the CLI verdicts. The
transport never judges the design itself: observations carry no pass
authority beyond what the wrapped function returns. Import failures of the
CAD stack degrade to a fail-closed error result, not a crash.
"""

from __future__ import annotations

import asyncio
import base64
import dataclasses
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, cast

from jsonschema import ValidationError, validate
from mcp import types
from mcp.server import Server, ServerRequestContext
from mcp.server.lowlevel import NotificationOptions
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server

from . import __version__, _vrp
from .doctor import run_doctor
from .records import (
    DecisionInput,
    InsightStatusInput,
    ReadInput,
    ReconcileInput,
    SongReceiptInput,
    StageImpressionInput,
    VisionReviewInput,
    record_decision,
    record_impression,
    record_insight,
    record_read,
    record_reconcile,
    record_song_receipt,
    record_vision_review,
    records_digest,
    records_search,
    records_summary,
)
from .standards import (
    BEARING_SEATS,
    ISO_METRIC_THREADS,
    MATERIALS,
    PROCESS_LIMITS,
)
from .workspace import (
    reject_symlinks,
    selected_workspace,
    workspace_path,
    workspace_schema,
)

_SCHEMAS: dict[str, dict[str, Any]] = {
    "mech_doctor": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "mech_standards": {
        "type": "object",
        "properties": {
            "kind": {
                "type": "string",
                "enum": ["materials", "processes", "threads", "bearings"],
            }
        },
        "required": ["kind"],
        "additionalProperties": False,
    },
    "mech_validate_brief": {
        "type": "object",
        "properties": {"brief": {"type": "object"}},
        "required": ["brief"],
        "additionalProperties": False,
    },
    "mech_intake": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "intake": {"type": "object"},
        },
        "required": ["brief", "intake"],
        "additionalProperties": False,
    },
    "mech_fit_lookup": {
        "type": "object",
        "properties": {
            "nominal_mm": {"type": "number", "exclusiveMinimum": 0},
            "hole_class": {"type": "string"},
            "shaft_class": {"type": "string"},
            "intent": {
                "type": "string",
                "enum": ["clearance", "transition", "interference"],
            },
        },
        "required": ["nominal_mm", "hole_class", "shaft_class", "intent"],
        "additionalProperties": False,
    },
    "mech_author": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_dir": {"type": "string"},
            "render": {
                "type": "boolean",
                "default": True,
                "description": (
                    "also render every DXF and a views sheet per STEP (advisory "
                    "images for the vision lane); a render failure is reported "
                    "but never changes the gate verdict"
                ),
            },
        },
        "required": ["brief", "out_dir"],
        "additionalProperties": False,
    },
    "mech_gates": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_dir": {"type": "string"},
        },
        "required": ["brief", "out_dir"],
        "additionalProperties": False,
    },
    "mech_sim_request": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_dir": {"type": "string"},
        },
        "required": ["brief", "out_dir"],
        "additionalProperties": False,
    },
    "mech_appearance": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_dir": {"type": "string"},
        },
        "required": ["brief", "out_dir"],
        "additionalProperties": False,
    },
    "mech_board_envelope": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_dir": {"type": "string"},
        },
        "required": ["brief", "out_dir"],
        "additionalProperties": False,
    },
    "mech_export_envelope": {
        "type": "object",
        "properties": {
            "brief": {"type": "object"},
            "out_path": {"type": "string"},
        },
        "required": ["brief", "out_path"],
        "additionalProperties": False,
    },
    "mech_board_import": {
        "type": "object",
        "properties": {
            "geometry_path": {"type": "string"},
            "source_path": {"type": "string"},
        },
        "required": ["geometry_path"],
        "additionalProperties": False,
    },
    "mech_dxf_lint": {
        "type": "object",
        "properties": {
            "drawing_path": {"type": "string"},
            "output_path": {"type": "string"},
        },
        "required": ["drawing_path"],
        "additionalProperties": False,
    },
    "mech_render": {
        "type": "object",
        "properties": {
            "dxf_path": {"type": "string"},
            "out_path": {"type": "string"},
            "dpi": {"type": "integer", "exclusiveMinimum": 0},
            "baseline_path": {"type": "string"},
        },
        "required": ["dxf_path"],
        "additionalProperties": False,
    },
    "mech_render_section": {
        "type": "object",
        "properties": {
            "step": {"type": "string"},
            "axis": {"type": "string", "enum": ["x", "y", "z"]},
            "offset_mm": {"type": "number"},
            "baseline_path": {"type": "string"},
        },
        "required": ["step", "axis"],
        "additionalProperties": False,
    },
    "mech_render_views": {
        "type": "object",
        "properties": {
            "step": {"type": "string"},
            "envelope": {"type": "string"},
            "baseline_path": {"type": "string"},
        },
        "required": ["step"],
        "additionalProperties": False,
    },
    "mech_record_decision": DecisionInput.model_json_schema(),
    "mech_record_impression": StageImpressionInput.model_json_schema(),
    "mech_record_vision_review": VisionReviewInput.model_json_schema(),
    "mech_records_status": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "mech_record_reconcile": ReconcileInput.model_json_schema(),
    "mech_record_insight": InsightStatusInput.model_json_schema(),
    "mech_record_song_receipt": SongReceiptInput.model_json_schema(),
    "mech_record_read": ReadInput.model_json_schema(),
    "mech_records_digest": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "mech_records_search": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "system": {"type": "string"},
            "kind": {"type": "string", "enum": ["stage_impression", "vision_review"]},
            "stage": {"type": "string"},
            "artifact": {"type": "string"},
            "severity": {"type": "string", "enum": ["info", "warning", "error"]},
            "open_only": {"type": "boolean"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
        },
        "additionalProperties": False,
    },
    "mech_ux_inbox": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "mech_ux_respond": {
        "type": "object",
        "properties": {
            "request": {"type": "string"},
            "status": {
                "type": "string",
                "enum": [
                    "accepted",
                    "in_progress",
                    "done",
                    "rejected",
                    "deferred",
                    "needs_info",
                ],
            },
            "reason": {"type": "string"},
            "artifacts": {"type": "array", "items": {"type": "string"}},
            "gate_verdicts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gate": {"type": "string"},
                        "verdict": {"type": "string", "enum": ["pass", "fail", "unknown"]},
                    },
                    "required": ["gate", "verdict"],
                    "additionalProperties": False,
                },
            },
            "design_reports": {"type": "array", "items": {"type": "string"}},
            "decision_refs": {"type": "array", "items": {"type": "string"}},
            "impression_refs": {"type": "array", "items": {"type": "string"}},
            "questions_for_user": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["request", "status"],
        "additionalProperties": False,
    },
}

_DESCRIPTIONS = {
    "mech_doctor": "Probe the CAD environment (build123d/Open CASCADE, exporters); JSON verdict.",
    "mech_standards": "List built-in materials, process limits, ISO threads, bearing seats.",
    "mech_validate_brief": "Validate a design brief JSON; returns parsed summary or issues.",
    "mech_intake": "Check an intake document against a brief (R*/A*/Q* coverage).",
    "mech_fit_lookup": "Evaluate one ISO limits-and-fits pair (clearance window + class).",
    "mech_author": "Generate parts, export artifacts, run all gates, write the design report.",
    "mech_gates": "Regenerate the design and re-run all gates against out_dir artifacts.",
    "mech_sim_request": (
        "Emit a simulation-agent ruggedness brief and *.sim-request.json (drop, vibration, IP)."
    ),
    "mech_appearance": (
        "Emit cosmetic criteria and limit samples (*.mech-appearance.json) for prodeng."
    ),
    "mech_board_envelope": (
        "Emit board height limits and connector openings (*.mech-board-envelope.json) "
        "for circuit-agent."
    ),
    "mech_export_envelope": (
        "Emit the wire-agent EnvelopeSource contract (*.envelope.json) from brief harness_anchors."
    ),
    "mech_board_import": (
        "Derive the enclosure board block (size, keepout, mount holes, hash pin) and "
        "connector opening targets from a circuit *.board-geometry.json."
    ),
    "mech_dxf_lint": "Advisory readability lint for a DXF drawing (never a gate verdict).",
    "mech_render": (
        "Rasterize an exported DXF to PNG for the advisory vision lane; "
        "optional sha256 visual baseline compare."
    ),
    "mech_render_section": (
        "Cut a STEP file with a plane normal to x, y or z (through the bbox centre "
        "plus offset_mm), draw the hatched section view and return the PNG inline "
        "with the cut area; fails when the plane misses the part."
    ),
    "mech_render_views": (
        "Project a STEP file into a 2x2 views sheet (front/top/right/isometric, "
        "hidden lines dashed) and return the PNG inline for visual review; "
        "optional envelope-anchor overlay and sha256 baseline."
    ),
    "mech_record_decision": (
        "Record a design decision (VibeBB Record Protocol): first principles, at least two "
        "options with pros/cons, the chosen option, a rationale of 200+ chars, evidence "
        "paths (hashed) or references, assumptions, unknowns, risks, revisit trigger. "
        "Record one for every non-trivial choice without being asked."
    ),
    "mech_record_impression": (
        "Record the long-form impression that closes a stage (400+ chars, 3+ sentences): "
        "what you noticed, what works, what worries you, how a maker or user would read "
        "it, what to do next. Binds the stage artifacts by sha256; record it after the "
        "final regeneration."
    ),
    "mech_record_vision_review": (
        "Record what you thought after looking at an image (400+ char impression plus "
        "findings). Bind it to image_path (hashed) or to the source_event_id of an "
        "inspect_image_with_vision event. Required for every image you viewed."
    ),
    "mech_records_status": (
        "Counts of decision / impression / vision-review records and the last Stop-hook "
        "verdict listing records this session still owes."
    ),
    "mech_record_reconcile": (
        "Compare independent reviews of one image: [primary, blind] (round 1) or "
        "[primary, blind, tiebreak] (round 2, the last); a round-2 split stays unknown."
    ),
    "mech_record_insight": (
        "Move an impression insight through tried/adopted/rejected/deferred/superseded; "
        "a rejected insight returns only with revisits and new evidence."
    ),
    "mech_record_song_receipt": (
        "Receive a bard song addressed to mech; a receipt never feeds a gate and never "
        "asks bard for another song."
    ),
    "mech_record_read": (
        "Record that a sister artifact was taken in; resolves the impressions bound to it."
    ),
    "mech_records_digest": (
        "Family-wide impression digest: integrity per plugin, open concerns, disputes, "
        "unanswered reads, insights, split reviews and undelivered songs."
    ),
    "mech_records_search": (
        "Search every plugin's impressions by text, plugin, stage, artifact, severity or "
        "open concerns; logs with broken integrity are listed separately."
    ),
    "mech_ux_inbox": (
        "List UX-creator liaison requests targeting mech (SLP v2): per-request state "
        "new|answered|stale|blocked plus malformed request/response files."
    ),
    "mech_ux_respond": (
        "Write liaison/<id>.ux-response.json answering a UX-creator request (SLP v2). "
        "'done' needs all-pass gate verdicts, artifacts, and decision/impression refs "
        "into the VRP logs; use needs_info or rejected with a reason otherwise."
    ),
}


def _ok(payload: dict[str, Any]) -> types.CallToolResult:
    return types.CallToolResult(
        content=_with_image_metadata(
            [
                types.TextContent(
                    type="text",
                    text=json.dumps(payload, ensure_ascii=False, sort_keys=True),
                )
            ]
        )
    )


def _error(reason: str) -> types.CallToolResult:
    return types.CallToolResult(
        content=_with_image_metadata(
            [
                types.TextContent(
                    type="text",
                    text=json.dumps(
                        {"ok": False, "fail_closed": True, "failure_reason": reason},
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                )
            ]
        ),
        is_error=True,
    )


_IMAGE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def _image_content(path: Path) -> types.ImageContent | None:
    mime = _IMAGE_MIME.get(path.suffix.lower())
    if mime is None or not path.is_file():
        return None
    try:
        data = base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError:
        return None
    return types.ImageContent(
        type="image",
        data=data,
        mime_type=mime,
        _meta=_vrp.rendered_image_metadata(path, base64.b64decode(data), "mech"),
    )


def _path_arg(arguments: dict[str, Any], key: str, root: Path | None) -> Path:
    return workspace_path(arguments[key], root)


def _optional_path_arg(arguments: dict[str, Any], key: str, root: Path | None) -> Path | None:
    value = arguments.get(key)
    return workspace_path(value, root) if value else None


def _standards_payload(kind: str) -> dict[str, Any]:
    if kind == "materials":
        return {
            "verdict": "pass",
            "materials": {
                key: {
                    "name": m.name,
                    "allowable_strain": m.allowable_strain,
                    "living_hinge_max_mm": m.living_hinge_max_mm,
                    "min_bend_radius_factor": m.min_bend_radius_factor,
                }
                for key, m in MATERIALS.items()
            },
        }
    if kind == "processes":
        return {
            "verdict": "pass",
            "processes": {key: vars(p) for key, p in PROCESS_LIMITS.items()},
        }
    if kind == "threads":
        return {
            "verdict": "pass",
            "threads": {key: vars(t) for key, t in ISO_METRIC_THREADS.items()},
        }
    return {
        "verdict": "pass",
        "bearings": dict(BEARING_SEATS),
    }


def _run_pipeline(name: str, arguments: dict[str, Any], root: Path) -> types.CallToolResult:
    """Heavy commands: brief-authoring path (may import the CAD kernel)."""
    from .brief import DesignBrief
    from .export import export_design
    from .gates import run_gates
    from .generators import generate
    from .report import write_report

    brief = DesignBrief.model_validate(arguments["brief"])
    out_dir = workspace_path(arguments["out_dir"], root)
    reject_symlinks(out_dir)
    design = generate(brief)
    if name == "mech_author":
        export_design(brief, design, out_dir)
    from .board_geometry import resolve_source
    from .sim_response import resolve_response
    from .ux_cmf import resolve_cmf

    report = run_gates(
        brief,
        design,
        out_dir,
        board_geometry_path=resolve_source(brief, root, confine=True),
        sim_response_path=resolve_response(brief, root, confine=True),
        workspace=root,
        cmf_path=resolve_cmf(brief, root, confine=True),
    )
    renders: list[dict[str, Any]] | dict[str, Any] | None = None
    if name == "mech_author" and bool(arguments.get("render", True)):
        from .render import RenderError
        from .views import render_author_outputs

        try:
            renders = render_author_outputs(brief.name, [p.part_id for p in design.parts], out_dir)
        except (RenderError, ValueError, OSError) as exc:
            renders = {"status": "error", "detail": str(exc)}
    report_path = write_report(brief, design, report, out_dir, renders=renders)
    payload = report.to_dict(brief)
    payload["report_path"] = str(report_path)
    assembly_views: str | None = None
    if isinstance(renders, list):
        payload["renders"] = renders
        for entry in renders:
            if entry["kind"] == "views" and entry["source"].endswith(f"/{brief.name}.step"):
                assembly_views = str(entry["png_path"])
                break
    elif renders is not None:
        payload["renders"] = renders
    result = _ok(payload)
    if assembly_views is not None:
        image = _image_content(Path(assembly_views))
        if image is not None:
            result.content.append(image)
            result.content = _with_image_metadata(result.content)
    return result


_VRP_TOOLS: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]] = {
    "mech_record_decision": record_decision,
    "mech_record_impression": record_impression,
    "mech_record_vision_review": record_vision_review,
    "mech_records_status": lambda _arguments, root: records_summary(root),
    "mech_record_reconcile": record_reconcile,
    "mech_record_insight": record_insight,
    "mech_record_song_receipt": record_song_receipt,
    "mech_record_read": record_read,
    "mech_records_digest": lambda _arguments, root: records_digest(root),
    "mech_records_search": records_search,
}
_LIAISON_TOOLS = {"mech_ux_inbox", "mech_ux_respond"}


def call_tool(name: str, arguments: dict[str, Any]) -> types.CallToolResult:
    spec = next((tool for tool in tool_specs() if tool.name == name), None)
    if spec is not None:
        try:
            validate(arguments, spec.input_schema)
        except ValidationError as exc:
            return types.CallToolResult(
                content=_with_image_metadata(
                    [types.TextContent(type="text", text=f"Input validation error: {exc.message}")]
                ),
                is_error=True,
            )
    try:
        root = selected_workspace(arguments.get("workspace")) if name in _WORKSPACE_TOOLS else None
        if name == "mech_doctor":
            return _ok(run_doctor())
        if name in _VRP_TOOLS:
            scoped = dict(arguments)
            root = selected_workspace(scoped.pop("workspace", None))
            return _ok(_VRP_TOOLS[name](scoped, root))
        if name in _LIAISON_TOOLS:
            from .liaison import ux_inbox, ux_respond

            scoped = dict(arguments)
            root = selected_workspace(scoped.pop("workspace", None))
            return _ok(ux_inbox(root) if name == "mech_ux_inbox" else ux_respond(scoped, root))
        if name == "mech_standards":
            return _ok(_standards_payload(arguments["kind"]))
        if name == "mech_fit_lookup":
            from .fits import evaluate_fit

            result = evaluate_fit(
                arguments["nominal_mm"],
                arguments["hole_class"],
                arguments["shaft_class"],
                arguments["intent"],
            )
            return _ok({"verdict": "pass", "fit": dataclasses.asdict(result)})
        if name == "mech_validate_brief":
            from .brief import DesignBrief, brief_sha256

            brief = DesignBrief.model_validate(arguments["brief"])
            return _ok(
                {
                    "verdict": "pass",
                    "brief": {
                        "name": brief.name,
                        "design_type": brief.design_type,
                        "part_ids": brief.part_ids(),
                        "brief_sha256": brief_sha256(brief),
                    },
                }
            )
        if name == "mech_intake":
            from .brief import DesignBrief
            from .intake import Intake, check_intake

            brief = DesignBrief.model_validate(arguments["brief"])
            intake = Intake.model_validate(arguments["intake"])
            report = check_intake(brief, intake, Path("<inline>"), Path("<inline>"))
            return _ok(report.model_dump(mode="json"))
        if name == "mech_board_import":
            from .board_geometry import load_geometry, sha256_file, suggest_board

            geometry_path = _path_arg(arguments, "geometry_path", root)
            source = arguments.get("source_path") or str(arguments["geometry_path"])
            suggestion = suggest_board(
                load_geometry(geometry_path), str(source), sha256_file(geometry_path)
            )
            return _ok({"verdict": "pass", **suggestion})
        if name == "mech_sim_request":
            from .brief import DesignBrief
            from .sim_request import write_sim_request

            brief = DesignBrief.model_validate(arguments["brief"])
            out_dir = workspace_path(arguments["out_dir"], root)
            reject_symlinks(out_dir)
            return _ok(write_sim_request(brief, out_dir, root=root))
        if name == "mech_appearance":
            from .appearance import write_appearance
            from .brief import DesignBrief

            brief = DesignBrief.model_validate(arguments["brief"])
            out_dir = _path_arg(arguments, "out_dir", root)
            reject_symlinks(out_dir)
            return _ok(write_appearance(brief, out_dir, root=root))
        if name == "mech_board_envelope":
            from .board_envelope import write_board_envelope
            from .brief import DesignBrief

            brief = DesignBrief.model_validate(arguments["brief"])
            out_dir = _path_arg(arguments, "out_dir", root)
            reject_symlinks(out_dir)
            return _ok(write_board_envelope(brief, out_dir, root=root))
        if name == "mech_export_envelope":
            from .brief import DesignBrief
            from .envelope import write_envelope

            brief = DesignBrief.model_validate(arguments["brief"])
            out_path_arg = _path_arg(arguments, "out_path", root)
            reject_symlinks(out_path_arg)
            workspace_path(out_path_arg.with_suffix(".provenance.json"), root)
            out_path = write_envelope(brief, out_path_arg, root=root)
            return _ok(
                {
                    "verdict": "pass",
                    "design": brief.name,
                    "anchors": [anchor.name for anchor in brief.harness_anchors],
                    "out": str(out_path),
                }
            )
        if name in ("mech_author", "mech_gates"):
            return _run_pipeline(name, arguments, selected_workspace(arguments.get("workspace")))
        if name == "mech_dxf_lint":
            from .dxf_lint import lint_file

            drawing_path = _path_arg(arguments, "drawing_path", root)
            output_path = _optional_path_arg(arguments, "output_path", root)
            if output_path is not None:
                reject_symlinks(output_path)
            report = lint_file(
                drawing_path,
                output_path,
            )
            return _ok(report.model_dump(mode="json"))
        if name == "mech_render":
            from .render import render_dxf

            dxf_path = _path_arg(arguments, "dxf_path", root)
            out_path = _optional_path_arg(arguments, "out_path", root) or dxf_path.with_suffix(
                ".png"
            )
            workspace_path(out_path.with_suffix(".svg"), root)
            baseline_path = _optional_path_arg(arguments, "baseline_path", root)
            for path in (out_path, baseline_path):
                if path is not None:
                    reject_symlinks(path)
            render = render_dxf(
                dxf_path,
                out_path,
                dpi=int(arguments.get("dpi", 200)),
                baseline_path=baseline_path,
            )
            payload: dict[str, Any] = {
                "verdict": "pass",
                "dxf_path": render.dxf_path,
                "svg_path": render.svg_path,
                "png_path": render.png_path,
                "image_sha256": render.image_sha256,
            }
            if render.baseline is not None:
                payload["baseline"] = render.baseline
                payload["baseline_sha256"] = render.baseline_sha256
            content: list[types.ContentBlock] = [
                types.TextContent(
                    type="text",
                    text=json.dumps(payload, ensure_ascii=False, sort_keys=True),
                )
            ]
            image = _image_content(Path(render.png_path))
            if image is not None:
                content.append(image)
            return types.CallToolResult(content=_with_image_metadata(content))
        if name == "mech_render_section":
            from .cli import section_payload
            from .views import render_section

            step_path = _path_arg(arguments, "step", root)
            baseline_path = _optional_path_arg(arguments, "baseline_path", root)
            if baseline_path is not None:
                reject_symlinks(baseline_path)
            offset = arguments.get("offset_mm", 0.0)
            if isinstance(offset, bool) or not isinstance(offset, int | float):
                return _error("offset_mm must be a number")
            axis = str(arguments.get("axis", ""))
            if axis in {"x", "y", "z"}:
                for ext in ("svg", "png"):
                    workspace_path(step_path.with_suffix(f".section-{axis}.{ext}"), root)
            section = render_section(
                step_path,
                axis=axis,
                offset_mm=float(offset),
                baseline_path=baseline_path,
            )
            content = [
                types.TextContent(
                    type="text",
                    text=json.dumps(section_payload(section), ensure_ascii=False, sort_keys=True),
                )
            ]
            image = _image_content(Path(section.png_path))
            if image is not None:
                content.append(image)
            return types.CallToolResult(content=_with_image_metadata(content))
        if name == "mech_render_views":
            from .views import render_views

            step_path = _path_arg(arguments, "step", root)
            envelope_path = _optional_path_arg(arguments, "envelope", root)
            baseline_path = _optional_path_arg(arguments, "baseline_path", root)
            for extra in (envelope_path, baseline_path):
                if extra is not None:
                    reject_symlinks(extra)
            for ext in ("svg", "png"):
                workspace_path(step_path.with_suffix(f".views.{ext}"), root)
            views = render_views(
                step_path, envelope_path=envelope_path, baseline_path=baseline_path
            )
            payload = {
                "verdict": "pass",
                "step_path": views.step_path,
                "svg_path": views.svg_path,
                "png_path": views.png_path,
                "image_sha256": views.image_sha256,
                "views": list(views.views),
            }
            if views.baseline is not None:
                payload["baseline"] = views.baseline
                payload["baseline_sha256"] = views.baseline_sha256
            content = [
                types.TextContent(
                    type="text",
                    text=json.dumps(payload, ensure_ascii=False, sort_keys=True),
                )
            ]
            image = _image_content(Path(views.png_path))
            if image is not None:
                content.append(image)
            return types.CallToolResult(content=_with_image_metadata(content))
        return _error(f"unknown mech tool: {name}")
    except Exception as exc:  # fail-closed transport boundary
        return _error(str(exc))


def _anno(title: str, *, write: bool) -> types.ToolAnnotations:
    return types.ToolAnnotations(
        title=title,
        read_only_hint=not write,
        destructive_hint=write,
        idempotent_hint=True,
        open_world_hint=False,
    )


_ANNOTATIONS: dict[str, types.ToolAnnotations] = {
    "mech_doctor": _anno("Mech doctor", write=False),
    "mech_standards": _anno("Mech standards", write=False),
    "mech_validate_brief": _anno("Validate design brief", write=False),
    "mech_intake": _anno("Intake gate", write=False),
    "mech_fit_lookup": _anno("ISO fit lookup", write=False),
    "mech_author": _anno("Author design", write=True),
    "mech_gates": _anno("Re-run gates", write=True),
    "mech_export_envelope": _anno("Export envelope contract", write=True),
    "mech_sim_request": _anno("Emit simulation ruggedness request", write=True),
    "mech_appearance": _anno("Emit appearance limit samples", write=True),
    "mech_board_envelope": _anno("Emit board envelope for circuit", write=True),
    "mech_board_import": _anno("Board geometry import", write=False),
    "mech_dxf_lint": _anno("DXF lint", write=False),
    "mech_render": _anno("Render DXF to PNG", write=True),
    "mech_render_views": _anno("Render STEP views sheet", write=True),
    "mech_render_section": _anno("Render STEP section view", write=True),
    "mech_record_decision": _anno("Record decision", write=True),
    "mech_record_impression": _anno("Record stage impression", write=True),
    "mech_record_vision_review": _anno("Record vision review", write=True),
    "mech_records_status": _anno("Records status", write=False),
    "mech_record_reconcile": _anno("Reconcile vision reviews", write=True),
    "mech_record_insight": _anno("Record insight status", write=True),
    "mech_record_song_receipt": _anno("Record bard song receipt", write=True),
    "mech_record_read": _anno("Record read receipt", write=True),
    "mech_records_digest": _anno("Records digest", write=False),
    "mech_records_search": _anno("Search records", write=False),
    "mech_ux_inbox": _anno("Liaison inbox", write=False),
    "mech_ux_respond": _anno("Answer liaison request", write=True),
}


_WORKSPACE_TOOLS = (
    set(_VRP_TOOLS)
    | _LIAISON_TOOLS
    | {"mech_dxf_lint", "mech_board_import"}
    | {name for name, annotation in _ANNOTATIONS.items() if not annotation.read_only_hint}
)


def tool_specs() -> list[types.Tool]:
    return [
        types.Tool(
            name=name,
            description=_DESCRIPTIONS[name],
            input_schema=(
                workspace_schema(_SCHEMAS[name]) if name in _WORKSPACE_TOOLS else _SCHEMAS[name]
            ),
            annotations=_ANNOTATIONS[name],
        )
        for name in _SCHEMAS
    ]


async def list_tools(
    ctx: ServerRequestContext | None, params: types.PaginatedRequestParams | None
) -> types.ListToolsResult:
    return types.ListToolsResult(tools=tool_specs())


async def handle_call_tool(
    ctx: ServerRequestContext | None, params: types.CallToolRequestParams
) -> types.CallToolResult:
    return await asyncio.to_thread(call_tool, params.name, params.arguments or {})


server: Server = Server(
    f"mech-mcp/{__version__}", on_list_tools=list_tools, on_call_tool=handle_call_tool
)


async def _serve() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="mech",
                server_version=__version__,
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


def main() -> None:
    asyncio.run(_serve())


def _with_image_metadata(content: Sequence[types.ContentBlock]) -> list[types.ContentBlock]:
    """Keep producer identity in text because SDK image conversion can omit metadata."""
    inline_images: list[dict[str, object]] = []
    for block in content:
        if not isinstance(block, types.ImageContent):
            continue
        identity: object = (block.meta or {}).get("vibebb_image_identity")
        if not isinstance(identity, dict):
            continue
        claim = cast(dict[str, object], identity)
        inline_images.append(
            {
                "path": claim.get("path"),
                "sha256": claim.get("sha256"),
                "attached": True,
                "identity_status": "bound",
                "image_identity": claim,
            }
        )
    if not inline_images:
        return list(content)
    return [
        *content,
        types.TextContent(type="text", text=json.dumps({"inline_images": inline_images})),
    ]


if __name__ == "__main__":
    main()
