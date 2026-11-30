"""CLI: python -m solidcraft_text_to_cad plan|plan-room|build|verify|export|doctor"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .builder import build as build_spec
from .history import next_run_dir, save_run
from .interior import InteriorSpec, build_interior, plan_interior_from_prompt
from .planner import plan_from_prompt, plan_room_from_prompt
from .room import RoomSpec
from .spec import DesignSpec
from .verify import (
    EXIT_FAIL,
    EXIT_NOT_CHECKED,
    EXIT_PASS,
    gated_export,
    verify_room_spec_only,
    verify_room_with_measurements,
    verify_spec_only,
)


def _load_spec(path: str):
    """Load a spec.json as an InteriorSpec, RoomSpec, or DesignSpec."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("kind") == "interior":
        return InteriorSpec(**data)
    if data.get("kind") == "room" or (
        "openings" in data and "wall_thickness" in data
    ):
        return RoomSpec(**data)
    return DesignSpec(**data)


def _plan_result(spec, prompt: str, outdir: str) -> int:
    run_dir = next_run_dir(prompt, base=Path(outdir))
    save_run(run_dir, prompt, spec=spec)
    print(json.dumps(spec.model_dump(), indent=2))
    print(f"Saved run to {run_dir}")
    if spec.missing:
        print(f"Missing dimensions (ask user or record ASSUMPTION): {spec.missing}")
    if spec.unsupported:
        print(f"Unsupported features (NOT built, NOT dropped silently): {spec.unsupported}")
    if spec.missing or spec.unsupported:
        return EXIT_NOT_CHECKED
    return EXIT_PASS


def cmd_plan(args) -> int:
    spec = plan_from_prompt(args.prompt, name=args.name)
    return _plan_result(spec, args.prompt, args.outdir)


def cmd_plan_room(args) -> int:
    spec = plan_room_from_prompt(args.prompt, name=args.name)
    return _plan_result(spec, args.prompt, args.outdir)


def cmd_plan_interior(args) -> int:
    try:
        spec = plan_interior_from_prompt(
            args.prompt, name=args.name, style=args.style, mood=args.mood
        )
    except ValueError as exc:
        print(f"plan-interior failed: {exc}", file=sys.stderr)
        return EXIT_FAIL
    print(f"Palette style: {spec.palette_style}")
    for role, hexv in spec.resolved_palette.items():
        print(f"  {role}: {hexv}")
    print(f"Furniture bodies: {len(spec.furniture_bodies())} "
          f"(+ {len(spec.room.expected_bodies() or {})} shell bodies)")
    run_dir = next_run_dir(args.prompt, base=Path(args.outdir))
    save_run(run_dir, args.prompt, spec=spec)
    print(json.dumps(spec.to_dict(), indent=2))
    print(f"Saved run to {run_dir}")
    if spec.missing:
        print(f"Missing dimensions (ask user or record ASSUMPTION): {spec.missing}")
    if spec.unsupported:
        print(f"Unsupported features (NOT built, NOT dropped silently): {spec.unsupported}")
    if spec.assumptions:
        print("Assumptions:")
        for a in spec.assumptions:
            print(f"  - {a}")
    return EXIT_PASS


def _live_interior_outputs(client, spec, export_dir: Path) -> dict:
    """One-session interior build: shell, furniture, colour, measure,
    appearance check, then gated export + screenshots + report."""
    report = build_interior(spec, client=client, export_dir=export_dir)
    print(json.dumps(
        {k: report[k] for k in ("passed", "style", "verify", "colour_check", "exported")
         if k in report},
        indent=2))
    if "glb_check" in report:
        print(json.dumps({"glb_check": report["glb_check"]}, indent=2))
    return report


def cmd_build_interior(args) -> int:
    try:
        spec = _load_spec(args.spec)
    except (ValueError, KeyError) as exc:
        print(f"build-interior failed: {exc}", file=sys.stderr)
        return EXIT_FAIL
    if not isinstance(spec, InteriorSpec):
        print("build-interior needs an InteriorSpec (kind 'interior'). "
              "Run plan-interior first.", file=sys.stderr)
        return EXIT_FAIL
    if args.dry_run:
        result = build_interior(spec, dry_run=True)
        print(json.dumps(result["commands"], indent=2))
        print(f"shell steps: {result['shell_steps']}, furniture bodies: "
              f"{result['furniture_bodies']}, colour groups: {result['colour_groups']}")
        return EXIT_PASS
    from .solidcraft_client import MCPError, SolidCraftClient

    allow = list(args.allow_path or [str(Path.cwd())])
    export_dir = Path(args.export_dir) if args.export_dir else None
    if export_dir is not None:
        export_dir.mkdir(parents=True, exist_ok=True)
        if str(export_dir) not in allow:
            allow.append(str(export_dir))
    try:
        with SolidCraftClient(allow_paths=allow) as client:
            report = _live_interior_outputs(client, spec, export_dir) \
                if export_dir is not None else build_interior(spec, client=client)
            if not report["passed"]:
                print("Live interior verification FAILED: exports refused.",
                      file=sys.stderr)
                return EXIT_FAIL
    except (MCPError, ValueError) as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return EXIT_FAIL
    return EXIT_PASS


def _live_room_outputs(client, room, export_dir: Path) -> dict:
    """Measure, screenshot and export a just-built room, same session.

    Returns a verification report dict. Export is gated: nothing is
    written when any measured check FAILs.
    """
    from .solidcraft_client import parse_tool_json

    measured_raw = parse_tool_json(client.measure(summary=True))
    measured = {
        b["name"]: b for b in measured_raw.get("bodies", [])
        if isinstance(b, dict) and "name" in b
    }
    report = verify_room_with_measurements(room, measured)
    print(json.dumps(report.to_dict(), indent=2))
    if not report.passed:
        print("Live verification FAILED: exports refused.", file=sys.stderr)
        return {"report": report.to_dict(), "exported": []}
    export_dir.mkdir(parents=True, exist_ok=True)
    exported = []
    for fmt, fname in (("step", "room.step"), ("stl", "room.stl"), ("glb", "room.glb")):
        client.export(str(export_dir / fname), format=fmt)
        exported.append(fname)
    client.save(str(export_dir / "room.sc"), overwrite=True)
    for view, fname in (("iso", "room_iso.png"), ("top", "room_top.png")):
        client.call_tool("screenshot", {"path": str(export_dir / fname), "view": view})
        exported.append(fname)
    exported.append("room.sc")
    return {"report": report.to_dict(), "exported": exported}


def cmd_build(args) -> int:
    spec = _load_spec(args.spec)
    if getattr(spec, "kind", "part") == "part" and spec.unsupported:
        print(
            "Build refused: this part asks for features no schema can "
            f"represent: {spec.unsupported}. The planner listed them "
            "instead of dropping them silently; fix the request or wait "
            "for a schema that covers them.",
            file=sys.stderr,
        )
        return EXIT_FAIL
    if args.dry_run:
        if getattr(spec, "kind", "part") == "interior":
            result = build_interior(spec, dry_run=True)
            print(json.dumps(result["commands"], indent=2))
            print(f"shell steps: {result['shell_steps']}, furniture bodies: "
                  f"{result['furniture_bodies']}, colour groups: {result['colour_groups']}")
            return EXIT_PASS
        result = build_spec(spec, dry_run=True)
        print(json.dumps(result["commands"], indent=2))
        return EXIT_PASS
    from .solidcraft_client import MCPError, SolidCraftClient

    allow = list(args.allow_path or [str(Path.cwd())])
    export_dir = Path(args.export_dir) if args.export_dir else None
    if export_dir is not None:
        export_dir.mkdir(parents=True, exist_ok=True)
        if str(export_dir) not in allow:
            allow.append(str(export_dir))
    try:
        with SolidCraftClient(allow_paths=allow) as client:
            if getattr(spec, "kind", "part") == "interior":
                report = _live_interior_outputs(client, spec, export_dir) \
                    if export_dir is not None else build_interior(spec, client=client)
                return EXIT_PASS if report["passed"] else EXIT_FAIL
            result = build_spec(spec, client=client)
            if export_dir is not None and getattr(spec, "kind", "part") == "room":
                out = _live_room_outputs(client, spec, export_dir)
                print(json.dumps(out["exported"], indent=2))
                return EXIT_PASS if out["report"]["passed"] else EXIT_FAIL
    except (MCPError, ValueError) as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return EXIT_FAIL
    print(json.dumps(result.get("result", {}), indent=2))
    return EXIT_PASS


def cmd_verify(args) -> int:
    spec = _load_spec(args.spec)
    if getattr(spec, "kind", "part") == "interior":
        from .verify import Check, VerificationReport

        report = verify_room_spec_only(spec.room)
        palette = spec.resolved_palette
        report.checks.append(Check(
            "interior_palette",
            "PASS" if len(palette) == 19 else "FAIL",
            f"style {spec.palette_style!r}, {len(palette)} roles",
        ))
        report.checks.append(Check(
            "interior_bodies",
            "PASS",
            f"{len(spec.furniture_bodies())} furniture bodies + "
            f"{len(spec.room.expected_bodies() or {})} shell bodies",
        ))
        print(json.dumps(report.to_dict(), indent=2))
        return report.exit_code
    if getattr(spec, "kind", "part") == "room":
        report = verify_room_spec_only(spec)
    else:
        report = verify_spec_only(spec)
    print(json.dumps(report.to_dict(), indent=2))
    return report.exit_code


def cmd_export(args) -> int:
    spec = _load_spec(args.spec)
    if getattr(spec, "kind", "part") == "room":
        print(
            "Room export needs a live SolidCraft session (there is no "
            "CadQuery fallback for rooms). Run: build <room-spec.json> "
            "--export-dir <dir>  which measures, verifies, then exports "
            "STEP/STL/GLB only on PASS.",
            file=sys.stderr,
        )
        return EXIT_FAIL
    report = verify_spec_only(spec)
    try:
        gated_export(report)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_FAIL
    # Gated export passed: use the fallback kernel when no live client.
    from .fallback_cadquery import build_fallback

    out = build_fallback(spec, args.output)
    print(f"Exported {out} (verification passed)")
    return EXIT_PASS


def cmd_doctor(args) -> int:
    from .doctor import main as doctor_main

    return doctor_main()


def cmd_serve(args) -> int:
    from .serve import run as serve_run

    serve_run(host=args.host, port=args.port)
    return EXIT_PASS


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="solidcraft_text_to_cad",
        description="Natural language to parametric CAD via SolidCraft MCP.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    pp = sub.add_parser("plan", help="NL prompt to DesignSpec or RoomSpec JSON")
    pp.add_argument("prompt")
    pp.add_argument("--name", default="part")
    pp.add_argument("--outdir", default="outputs")
    pp.set_defaults(func=cmd_plan)

    pr = sub.add_parser("plan-room", help="NL prompt to RoomSpec JSON")
    pr.add_argument("prompt")
    pr.add_argument("--name", default="room")
    pr.add_argument("--outdir", default="outputs")
    pr.set_defaults(func=cmd_plan_room)

    pi = sub.add_parser("plan-interior", help="NL prompt to InteriorSpec JSON (room + palette + furniture)")
    pi.add_argument("prompt")
    pi.add_argument("--name", default="living_room")
    pi.add_argument("--style", default=None,
                    help="Palette style: warm-terracotta, forest, coastal, desert, monochrome, jewel")
    pi.add_argument("--mood", default=None,
                    help="Mood word: calm, warm, bright, earthy, bold, minimal, ...")
    pi.add_argument("--outdir", default="outputs")
    pi.set_defaults(func=cmd_plan_interior)

    pb = sub.add_parser("build", help="Build a Spec via SolidCraft MCP")
    pb.add_argument("spec")
    pb.add_argument("--dry-run", action="store_true")
    pb.add_argument("--allow-path", action="append", default=None,
                    help="Directory the MCP server may read/write (repeatable)")
    pb.add_argument("--export-dir", default=None,
                    help="Room builds: measure, verify, then export STEP/STL/GLB + .sc + screenshots here (same live session)")
    pb.set_defaults(func=cmd_build)

    pbi = sub.add_parser("build-interior", help="One-command interior render: shell, furniture, colour, verify, export, screenshots")
    pbi.add_argument("spec")
    pbi.add_argument("--dry-run", action="store_true")
    pbi.add_argument("--allow-path", action="append", default=None,
                     help="Directory the MCP server may read/write (repeatable)")
    pbi.add_argument("--export-dir", default=None,
                     help="Measure, verify, then export STEP/STL/GLB + .sc + screenshots + report.json here (same live session)")
    pbi.set_defaults(func=cmd_build_interior)

    pv = sub.add_parser("verify", help="Gated verification of a Spec")
    pv.add_argument("spec")
    pv.set_defaults(func=cmd_verify)

    pe = sub.add_parser("export", help="Gated export (refused if verification fails)")
    pe.add_argument("spec")
    pe.add_argument("--output", default="outputs/part.step")
    pe.set_defaults(func=cmd_export)

    pd = sub.add_parser("doctor", help="Check SolidCraft, Python and MCP handshake")
    pd.set_defaults(func=cmd_doctor)

    ps = sub.add_parser("serve", help="Serve the Small viewer on 127.0.0.1:8123")
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--port", type=int, default=8123)
    ps.set_defaults(func=cmd_serve)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
