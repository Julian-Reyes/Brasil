#!/usr/bin/env python3
"""Read and print active Unreal Engine rendering & scalability CVars from a running editor.

Usage:
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/cvars.py
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/cvars.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_client import UEClient

# Core rendering, scalability, and physics CVars tracked across D1-D5.
TRACKED_CVARS: list[tuple[str, str]] = [
    # (cvar_name, type: int|float|str)
    ("r.DynamicGlobalIlluminationMethod", "int"),
    ("r.ReflectionMethod", "int"),
    ("r.Shadow.Virtual.Enable", "int"),
    ("r.Shadow.CSM.MaxCascades", "int"),
    ("r.Shadow.DistanceScale", "float"),
    ("r.VolumetricCloud", "int"),
    ("r.VolumetricFog", "int"),
    ("r.AntiAliasingMethod", "int"),
    ("r.ScreenPercentage", "float"),
    ("r.Nanite", "int"),
    ("r.Nanite.ProjectEnabled", "int"),
    ("r.Substrate", "int"),
    ("r.RayTracing", "int"),
    ("r.Lumen.HardwareRayTracing", "int"),
    ("r.GenerateMeshDistanceFields", "int"),
    ("r.AmbientOcclusionLevels", "int"),
    ("r.SSR.Quality", "int"),
    ("r.Streaming.PoolSize", "float"),
    ("r.VSync", "int"),
    ("t.MaxFPS", "float"),
    # Scalability groups
    ("sg.ResolutionQuality", "float"),
    ("sg.ViewDistanceQuality", "int"),
    ("sg.AntiAliasingQuality", "int"),
    ("sg.ShadowQuality", "int"),
    ("sg.GlobalIlluminationQuality", "int"),
    ("sg.ReflectionQuality", "int"),
    ("sg.PostProcessQuality", "int"),
    ("sg.TextureQuality", "int"),
    ("sg.EffectsQuality", "int"),
    ("sg.FoliageQuality", "int"),
    ("sg.ShadingQuality", "int"),
    ("sg.LandscapeQuality", "int"),
]

_READ_CODE = """
sl = unreal.SystemLibrary
out = {}
for name, kind in ARGS["cvars"]:
    try:
        if kind == "int":
            out[name] = sl.get_console_variable_int_value(name)
        elif kind == "float":
            out[name] = round(float(sl.get_console_variable_float_value(name)), 4)
        else:
            out[name] = sl.get_console_variable_string_value(name)
    except Exception as exc:
        out[name] = f"ERR:{exc}"
RESULT = out
"""


def read_cvars(client: UEClient, extra_cvars: list[tuple[str, str]] | None = None) -> dict[str, object]:
    cvars = list(TRACKED_CVARS)
    if extra_cvars:
        seen = {k for k, _ in cvars}
        for item in extra_cvars:
            if item[0] not in seen:
                cvars.append(item)
    return client.run_json(_READ_CODE, {"cvars": cvars})


def apply_cvars(client: UEClient, overrides: dict[str, str], world_mode: str = "editor") -> None:
    """Apply console variable overrides in the editor or active PIE world."""
    code = """
ue = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
world = ue.get_game_world() if ARGS["world_mode"] == "game" else ue.get_editor_world()
for k, v in ARGS["overrides"].items():
    unreal.SystemLibrary.execute_console_command(world, f"{k} {v}")
RESULT = True
"""
    client.run_json(code, {"overrides": overrides, "world_mode": world_mode})


def main() -> None:
    ap = argparse.ArgumentParser(description="Dump active Unreal rendering/scalability CVars.")
    ap.add_argument("--json", action="store_true", help="Output raw JSON")
    ap.add_argument("--extra", nargs="*", default=[], help="Additional cvar names to read as float")
    args = ap.parse_args()

    extra = [(c, "float") for c in args.extra]
    with UEClient() as client:
        vals = read_cvars(client, extra)

    if args.json:
        print(json.dumps(vals, indent=2))
    else:
        for k, v in vals.items():
            print(f"{k:40s} = {v}")


if __name__ == "__main__":
    main()
