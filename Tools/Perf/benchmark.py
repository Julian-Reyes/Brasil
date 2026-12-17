#!/usr/bin/env python3
"""One-command reproducible performance benchmark for Project Brasil.

Drives the running Unreal Editor over Python Remote Execution (PIE), visits fixed camera
viewpoints + a smooth beachfront drive defined in Tools/Perf/viewpoints.json, captures a
UE CSV profile + per-viewpoint visible triangle/section counts + active CVars + system
RAM/swap/disk state, and writes both JSON and Markdown reports under Docs/Performance/results/.

Usage:
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label baseline
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label d2_low --cvar r.Shadow.Virtual.Enable=0
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/benchmark.py --label quick_check --quick
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PERF_DIR = Path(__file__).resolve().parent
REPO_ROOT = PERF_DIR.parents[1]
RESULTS_DIR = REPO_ROOT / "Docs/Performance/results"
CSV_DIR = REPO_ROOT / "Saved/Profiling/CSV"

sys.path.insert(0, str(PERF_DIR))
from csv_summary import parse_csv_profile  # noqa: E402
from cvars import apply_cvars, read_cvars  # noqa: E402
from ue_client import UEClient  # noqa: E402


def _cmd_out(cmd: list[str]) -> str:
    try:
        return subprocess.check_output(cmd, cwd=REPO_ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return ""


def collect_machine_state() -> dict[str, Any]:
    """Capture git, OS, hardware, disk, swap, and UnrealEditor memory snapshot."""
    git_commit = _cmd_out(["git", "rev-parse", "--short", "HEAD"]) or "unknown"
    git_branch = _cmd_out(["git", "rev-parse", "--abbrev-ref", "HEAD"]) or "unknown"
    git_dirty = bool(_cmd_out(["git", "status", "--porcelain"]))

    disk = shutil.disk_usage(REPO_ROOT)
    disk_free_gb = round(disk.free / (1024**3), 1)
    disk_total_gb = round(disk.total / (1024**3), 1)

    state: dict[str, Any] = {
        "timestamp_iso": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_brand": _cmd_out(["sysctl", "-n", "machdep.cpu.brand_string"]) if sys.platform == "darwin" else platform.processor(),
        "git_commit": git_commit,
        "git_branch": git_branch,
        "git_dirty": git_dirty,
        "user_engine_ini_present": (REPO_ROOT / "Config/UserEngine.ini").exists(),
        "disk_free_gb": disk_free_gb,
        "disk_total_gb": disk_total_gb,
        "ram_total_gb": 0.0,
        "swap_used_mb": 0.0,
        "ue_rss_mb": 0.0,
        "heavy_background_apps": [],
    }

    if sys.platform == "darwin":
        mem_bytes = _cmd_out(["sysctl", "-n", "hw.memsize"])
        if mem_bytes.isdigit():
            state["ram_total_gb"] = round(int(mem_bytes) / (1024**3), 1)
        swap_raw = _cmd_out(["sysctl", "-n", "vm.swapusage"])
        # Example: total = 16384.00M  used = 15663.00M  free = 721.00M  (encrypted)
        for token in swap_raw.split("used ="):
            pass
        if "used =" in swap_raw:
            part = swap_raw.split("used =", 1)[1].strip().split()[0]
            if part.endswith("M"):
                try:
                    state["swap_used_mb"] = round(float(part[:-1]), 1)
                except ValueError:
                    pass
        ps_out = _cmd_out(["ps", "-eo", "rss,comm"])
        chrome_mb = 0.0
        ollama_mb = 0.0
        ue_mb = 0.0
        for line in ps_out.splitlines()[1:]:
            parts = line.strip().split(None, 1)
            if len(parts) != 2 or not parts[0].isdigit():
                continue
            mb = int(parts[0]) / 1024.0
            comm = parts[1]
            if "UnrealEditor" in comm:
                ue_mb += mb
            elif "Google Chrome" in comm:
                chrome_mb += mb
            elif "ollama" in comm.lower():
                ollama_mb += mb
        state["ue_rss_mb"] = round(ue_mb, 1)
        if chrome_mb > 200:
            state["heavy_background_apps"].append(f"Google Chrome ({chrome_mb:.0f} MB RSS)")
        if ollama_mb > 200:
            state["heavy_background_apps"].append(f"ollama ({ollama_mb:.0f} MB RSS)")

    return state


def collect_scene_inventory(client: UEClient) -> dict[str, Any]:
    """Query total loaded StaticMeshActors, sections, and triangles by folder."""
    code = """
import collections
ue = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
world = ue.get_editor_world()
actors = ea.get_all_level_actors()
by_folder = {}
total_tris = 0
total_nanite_tris = 0
total_sections = 0
nanite_actors = 0
sm_actors = 0
for a in actors:
    if a.get_class().get_name() != "StaticMeshActor":
        continue
    smc = a.static_mesh_component
    sm = smc.static_mesh if smc else None
    if not sm:
        continue
    sm_actors += 1
    folder = str(a.get_folder_path()) or "(root)"
    short = folder.rsplit("/", 1)[-1]
    tris = int(sm.get_num_triangles(0)) if hasattr(sm, "get_num_triangles") else 0
    ntris = int(sm.get_num_nanite_triangles()) if hasattr(sm, "get_num_nanite_triangles") else 0
    secs = int(sm.get_num_sections(0)) if hasattr(sm, "get_num_sections") else 0
    ns = sm_sub.get_nanite_settings(sm)
    if ns.enabled:
        nanite_actors += 1
    rec = by_folder.setdefault(short, {"actors": 0, "sections": 0, "triangles": 0, "nanite_triangles": 0})
    rec["actors"] += 1
    rec["sections"] += secs
    rec["triangles"] += tris
    rec["nanite_triangles"] += ntris
    total_tris += tris
    total_nanite_tris += ntris
    total_sections += secs

vp_size = ue.get_level_viewport_size() if hasattr(ue, "get_level_viewport_size") else (0, 0)
RESULT = {
    "engine_version": unreal.SystemLibrary.get_engine_version(),
    "world_path": world.get_path_name() if world else "",
    "world_name": world.get_name() if world else "",
    "total_actors": len(actors),
    "static_mesh_actors": sm_actors,
    "nanite_enabled_actors": nanite_actors,
    "total_sections": total_sections,
    "total_triangles": total_tris,
    "total_nanite_triangles": total_nanite_tris,
    "by_category": dict(sorted(by_folder.items(), key=lambda kv: kv[1]["triangles"], reverse=True)),
}
"""
    return client.run_json(code)


def parse_cvar_overrides(raw_list: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in raw_list:
        if "=" not in item:
            raise SystemExit(f"Invalid --cvar '{item}': expected KEY=VALUE")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def run_benchmark(
    label: str,
    level_name: str | None = None,
    vp_seconds: float = 5.0,
    warmup_s: float = 0.6,
    run_drive: bool = True,
    streaming_drive_only: bool = False,
    cvar_overrides: dict[str, str] | None = None,
    keep_csv: bool = False,
) -> tuple[dict[str, Any], Path, Path]:
    with (PERF_DIR / "viewpoints.json").open("r", encoding="utf-8") as f:
        vp_config = json.load(f)

    cvar_overrides = cvar_overrides or {}
    saved_cvars: dict[str, str] = {}
    orig_throttle: bool | None = None
    new_csv: Path | None = None
    vp_visibility: dict[str, dict[str, Any]] = {}
    pie_viewport_size: list[int] = [0, 0]

    with UEClient() as client:
        inventory = collect_scene_inventory(client)
        active_level = level_name or inventory["world_name"]
        if active_level not in vp_config["levels"]:
            available = ", ".join(vp_config["levels"].keys())
            raise RuntimeError(
                f"Active level '{active_level}' not found in viewpoints.json (available: {available}). "
                f"Open a supported level or add viewpoints to Tools/Perf/viewpoints.json."
            )
        level_spec = vp_config["levels"][active_level]

        # Save & apply optional CVar overrides
        if cvar_overrides:
            pre = read_cvars(client, [(k, "str") for k in cvar_overrides])
            for k in cvar_overrides:
                saved_cvars[k] = str(pre.get(k, ""))
            apply_cvars(client, cvar_overrides, world_mode="editor")

        active_cvars = read_cvars(client)

        try:
            # Disable background CPU throttling so PIE renders at full speed while invoked from CLI
            orig_throttle = client.run_json(
                """
cls = unreal.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")
orig = True
if cls:
    eps = unreal.get_default_object(cls)
    orig = bool(eps.get_editor_property("bThrottleCPUWhenNotForeground"))
    eps.set_editor_property("bThrottleCPUWhenNotForeground", False)
unreal.SystemLibrary.execute_console_command(None, "t.IdleWhenNotForeground 0")
RESULT = orig
"""
            )

            # Start PIE
            client.run(
                """
le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not le.is_in_play_in_editor():
    le.editor_request_begin_play()
"""
            )

            # Wait for PIE world + player controller + pawn
            ready = False
            for _ in range(60):
                time.sleep(0.25)
                info = client.run_json(
                    """
ue = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
gw = ue.get_game_world()
pc = unreal.GameplayStatics.get_player_controller(gw, 0) if gw else None
pawn = pc.get_controlled_pawn() if pc else None
vp = pc.get_viewport_size() if pc else (0, 0)
RESULT = {"ready": bool(gw and pc and pawn), "vp": [int(vp[0]), int(vp[1])] if vp else [0, 0]}
"""
                )
                if info["ready"]:
                    pie_viewport_size = info["vp"]
                    ready = True
                    break
            if not ready:
                raise RuntimeError("Timed out waiting for PIE world and player pawn.")

            # Apply overrides again inside PIE world (in case PIE reset any transient cvar)
            if cvar_overrides:
                apply_cvars(client, cvar_overrides, world_mode="game")

            # Prepare camera control (detach pawn camera cleanly in world space, hide pawn)
            client.run_json(
                """
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc = unreal.GameplayStatics.get_player_controller(gw, 0)
pawn = pc.get_controlled_pawn()
# Disable physics on vehicle mesh so pawn stays anchored wherever placed
for comp in pawn.get_components_by_class(unreal.PrimitiveComponent):
    try:
        comp.set_simulate_physics(False)
    except Exception:
        pass
pawn.set_actor_hidden_in_game(True)
# Disable spring arm collision & lag so camera moves to exact world coordinates
for arm in pawn.get_components_by_class(unreal.SpringArmComponent):
    try:
        arm.set_editor_property("do_collision_test", False)
        arm.set_editor_property("enable_camera_lag", False)
        arm.set_editor_property("enable_camera_rotation_lag", False)
    except Exception:
        pass
cams = pawn.get_components_by_class(unreal.CameraComponent)
for c in cams:
    try:
        c.set_absolute(True, True, True)
    except Exception:
        pass
for cmd in [
    "t.IdleWhenNotForeground 0",
    "t.MaxFPS 0",
    "r.GPUStatsEnabled 1",
    "r.GPUCsvStatsEnabled 1",
]:
    unreal.SystemLibrary.execute_console_command(gw, cmd)
RESULT = {"cams": [c.get_name() for c in cams]}
"""
            )
            # Re-read CVars inside PIE so recorded settings reflect actual runtime values
            active_cvars = read_cvars(client)

            before_csvs = set(glob.glob(str(CSV_DIR / "*.csv")))

            # Start CSV profiling
            client.run(
                """
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(gw, "csvprofile start")
"""
            )

            # Visit every fixed viewpoint (unless --streaming-drive)
            vps = [] if streaming_drive_only else level_spec["viewpoints"]
            for idx, vp in enumerate(vps, 1):
                vp_id = vp["id"]
                print(f"[{idx}/{len(vps)}] {vp_id} ({vp_seconds:.1f}s)...", flush=True)
                client.run_json(
                    """
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc = unreal.GameplayStatics.get_player_controller(gw, 0)
pawn = pc.get_controlled_pawn()
lx, ly, lz = ARGS["loc"]
rot_d = ARGS["rot"]
loc = unreal.Vector(lx, ly, lz)
rot = unreal.Rotator(pitch=rot_d["pitch"], yaw=rot_d["yaw"], roll=rot_d["roll"])
pawn.set_actor_location_and_rotation(loc, rot, False, True)
for c in pawn.get_components_by_class(unreal.CameraComponent):
    c.set_world_location_and_rotation(loc, rot, False, True)
pc.set_control_rotation(rot)
unreal.SystemLibrary.execute_console_command(gw, f"csvprofile event {ARGS['id']}")
RESULT = True
""",
                    {"id": vp_id, "loc": vp["location_cm"], "rot": vp["rotation_deg"]},
                )
                time.sleep(vp_seconds)

                # Snapshot actors rendered in the last 0.5 s at this viewpoint
                vis = client.run_json(
                    """
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors = unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.StaticMeshActor)
vis_actors = 0
vis_sections = 0
vis_tris = 0
by_cat = {}
for a in actors:
    if not a.was_recently_rendered(0.5):
        continue
    smc = a.static_mesh_component
    sm = smc.static_mesh if smc else None
    if not sm:
        continue
    vis_actors += 1
    secs = int(sm.get_num_sections(0)) if hasattr(sm, "get_num_sections") else 0
    tris = int(sm.get_num_triangles(0)) if hasattr(sm, "get_num_triangles") else 0
    vis_sections += secs
    vis_tris += tris
    folder = str(a.get_folder_path()) or "(root)"
    cat = folder.rsplit("/", 1)[-1]
    by_cat[cat] = by_cat.get(cat, 0) + tris
RESULT = {
    "rendered_actors": vis_actors,
    "rendered_sections": vis_sections,
    "rendered_triangles": vis_tris,
    "rendered_triangles_by_category": dict(sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)),
}
"""
                )
                vp_visibility[vp_id] = vis

            # Optional smooth beachfront drive segment (or 200 km/h streaming test)
            drive = level_spec.get("streaming_drive") if streaming_drive_only else level_spec.get("drive")
            if (run_drive or streaming_drive_only) and drive:
                drive_id = drive["id"]
                dur = float(drive["duration_s"])
                print(f"[DRIVE] {drive_id} ({dur:.1f}s)...", flush=True)
                client.run_json(
                    """
import math
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc = unreal.GameplayStatics.get_player_controller(gw, 0)
pawn = pc.get_controlled_pawn()
cams = pawn.get_components_by_class(unreal.CameraComponent)
pts = ARGS["waypoints"]
dur = float(ARGS["duration_s"])
pitch = float(ARGS["pitch_deg"])

# Precompute cumulative segment lengths for constant-speed traversal
cum = [0.0]
for i in range(1, len(pts)):
    dx = pts[i][0] - pts[i-1][0]
    dy = pts[i][1] - pts[i-1][1]
    dz = pts[i][2] - pts[i-1][2]
    cum.append(cum[-1] + math.sqrt(dx*dx + dy*dy + dz*dz))
total_len = max(cum[-1], 1.0)

def _sample(t_frac):
    d = max(0.0, min(1.0, t_frac)) * total_len
    for i in range(1, len(cum)):
        if d <= cum[i] or i == len(cum) - 1:
            seg = max(cum[i] - cum[i-1], 1e-3)
            u = max(0.0, min(1.0, (d - cum[i-1]) / seg))
            p0, p1 = pts[i-1], pts[i]
            x = p0[0] + (p1[0] - p0[0]) * u
            y = p0[1] + (p1[1] - p0[1]) * u
            z = p0[2] + (p1[2] - p0[2]) * u
            yaw = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
            return unreal.Vector(x, y, z), unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0)
    return unreal.Vector(*pts[-1]), unreal.Rotator(pitch=pitch, yaw=0.0, roll=0.0)

# Jump to start point before emitting event
loc0, rot0 = _sample(0.0)
pawn.set_actor_location_and_rotation(loc0, rot0, False, True)
for c in cams:
    c.set_world_location_and_rotation(loc0, rot0, False, True)
pc.set_control_rotation(rot0)
unreal.SystemLibrary.execute_console_command(gw, f"csvprofile event {ARGS['id']}")

state = {"elapsed": 0.0, "handle": None}
def _tick(dt_s):
    state["elapsed"] += float(dt_s)
    frac = min(1.0, state["elapsed"] / dur)
    try:
        loc, rot = _sample(frac)
        pawn.set_actor_location_and_rotation(loc, rot, False, True)
        for c in cams:
            c.set_world_location_and_rotation(loc, rot, False, True)
        pc.set_control_rotation(rot)
    except Exception:
        pass
    if state["elapsed"] >= dur and state["handle"] is not None:
        h = state["handle"]
        state["handle"] = None
        unreal.unregister_slate_post_tick_callback(h)

state["handle"] = unreal.register_slate_post_tick_callback(_tick)
unreal._perf_drive_state = state
RESULT = {"total_m": round(total_len / 100.0, 1)}
""",
                    {
                        "id": drive_id,
                        "waypoints": drive["waypoints_cm"],
                        "duration_s": dur,
                        "pitch_deg": drive.get("pitch_deg", -3.0),
                    },
                )
                time.sleep(dur + 0.5)
                # Ensure tick callback is unregistered even if frame drops delayed it
                client.run(
                    """
st = getattr(unreal, "_perf_drive_state", None)
if st and st.get("handle") is not None:
    try:
        unreal.unregister_slate_post_tick_callback(st["handle"])
    except Exception:
        pass
    st["handle"] = None
"""
                )

            # Stop CSV profiler
            client.run(
                """
gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(gw, "csvprofile event END")
unreal.SystemLibrary.execute_console_command(gw, "csvprofile stop")
"""
            )

            # Wait for UE to flush the CSV file to Saved/Profiling/CSV/
            deadline = time.time() + 12.0
            while time.time() < deadline:
                found = sorted(set(glob.glob(str(CSV_DIR / "*.csv"))) - before_csvs)
                if found and Path(found[-1]).stat().st_size > 1000:
                    time.sleep(0.5)
                    new_csv = Path(found[-1])
                    break
                time.sleep(0.25)

            # Snapshot RAM/swap while PIE is still up (peak memory!)
            machine = collect_machine_state()

        finally:
            # End PIE and restore background throttle + overridden CVars cleanly
            try:
                client.run(
                    """
st = getattr(unreal, "_perf_drive_state", None)
if st and st.get("handle") is not None:
    try:
        unreal.unregister_slate_post_tick_callback(st["handle"])
    except Exception:
        pass
    st["handle"] = None
le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if le.is_in_play_in_editor():
    le.editor_request_end_play()
"""
                )
                time.sleep(0.8)
                if orig_throttle is not None:
                    client.run(
                        """
cls = unreal.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")
if cls:
    unreal.get_default_object(cls).set_editor_property("bThrottleCPUWhenNotForeground", ARGS["orig"])
""",
                        {"orig": orig_throttle},
                    )
                if saved_cvars:
                    apply_cvars(client, saved_cvars, world_mode="editor")
            except Exception as exc:
                print(f"Warning during cleanup: {exc}", file=sys.stderr)

    if new_csv is None:
        raise RuntimeError("No new CSV profile appeared in Saved/Profiling/CSV/ after csvprofile stop.")

    csv_data = parse_csv_profile(new_csv, warmup_s=warmup_s)
    if not keep_csv:
        try:
            new_csv.unlink()
        except OSError:
            pass

    # Merge per-viewpoint visibility data into segments
    for seg_id, vis in vp_visibility.items():
        if seg_id in csv_data["segments"]:
            csv_data["segments"][seg_id]["visibility"] = vis

    # Compute average visible triangles/sections across static viewpoints
    vis_tris_list = [v["rendered_triangles"] for v in vp_visibility.values() if v.get("rendered_triangles")]
    vis_secs_list = [v["rendered_sections"] for v in vp_visibility.values() if v.get("rendered_sections")]
    vis_summary = {
        "avg_rendered_triangles": round(sum(vis_tris_list) / len(vis_tris_list)) if vis_tris_list else 0,
        "max_rendered_triangles": max(vis_tris_list) if vis_tris_list else 0,
        "avg_rendered_sections": round(sum(vis_secs_list) / len(vis_secs_list), 1) if vis_secs_list else 0.0,
        "max_rendered_sections": max(vis_secs_list) if vis_secs_list else 0,
    }

    report: dict[str, Any] = {
        "schema_version": 1,
        "label": label,
        "mode": "editor_pie",
        "level": active_level,
        "viewport_resolution": pie_viewport_size,
        "cvar_overrides": cvar_overrides,
        "machine": machine,
        "cvars": active_cvars,
        "scene_inventory": inventory,
        "visibility_summary": vis_summary,
        "overall": csv_data["overall"],
        "segments": csv_data["segments"],
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label).strip("_") or "run"
    stem = f"{stamp}_{machine['git_commit']}_{safe_label}"
    json_path = RESULTS_DIR / f"{stem}.json"
    md_path = RESULTS_DIR / f"{stem}.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return report, json_path, md_path


def render_markdown(r: dict[str, Any]) -> str:
    m = r["machine"]
    ov = r["overall"]
    inv = r["scene_inventory"]
    vis = r["visibility_summary"]
    cv = r["cvars"]
    vp_w, vp_h = r["viewport_resolution"]
    sp = float(cv.get("r.ScreenPercentage") or 100.0)
    eff_w, eff_h = round(vp_w * sp / 100.0), round(vp_h * sp / 100.0)

    lines: list[str] = [
        f"# Performance Benchmark: `{r['label']}`",
        "",
        f"* **Date:** {m['timestamp_iso']}",
        f"* **Level:** `{r['level']}` (`{r['mode']}`, viewport `{vp_w}x{vp_h}` @ `ScreenPercentage={sp:.0f}%` → `{eff_w}x{eff_h}` internal)",
        f"* **Git:** `{m['git_commit']}` on `{m['git_branch']}`{' (dirty)' if m['git_dirty'] else ''}",
        f"* **Engine:** `{inv['engine_version']}` | `Config/UserEngine.ini`: **{'present' if m['user_engine_ini_present'] else 'absent'}**",
        f"* **Machine:** {m['cpu_brand'] or m['machine']} ({m['ram_total_gb']} GB RAM) | Free disk: **{m['disk_free_gb']} GB** | UE RSS: **{m['ue_rss_mb']:.0f} MB** | Swap: **{m['swap_used_mb']:.0f} MB**",
    ]
    if m.get("heavy_background_apps"):
        lines.append(f"* **Background load note:** {', '.join(m['heavy_background_apps'])} running during capture")
    if r.get("cvar_overrides"):
        ov_s = ", ".join(f"`{k}={v}`" for k, v in r["cvar_overrides"].items())
        lines.append(f"* **Temporary CVar overrides:** {ov_s}")

    lines += [
        "",
        "## Headline Results (All Steady-State Frames)",
        "",
        "| Metric | Value | DevMachinePlan M1 Target |",
        "|---|---:|---:|",
        f"| **Median FPS** | **{ov['fps']['median']:.1f} fps** | ≥ 45 fps (PIE) / ≥ 60 fps (Standalone) |",
        f"| **1% Low FPS** (99th pct frame) | **{ov['fps']['low_1pct']:.1f} fps** | — |",
        f"| Average FPS | {ov['fps']['avg']:.1f} fps | — |",
        f"| Frame time (median / p99 / max) | {ov['frame_ms']['median']:.2f} / {ov['frame_ms']['p99']:.2f} / {ov['frame_ms']['max']:.1f} ms | no hitch > 100 ms |",
        f"| Hitches (> 50 ms / > 100 ms) | {ov['hitches']['gt_50ms']} / {ov['hitches']['gt_100ms']} | 0 (> 100 ms) |",
        f"| **GPU time (median / avg)** | **{ov['gpu_ms']['median']:.2f} / {ov['gpu_ms']['avg']:.2f} ms** | ≤ 28 ms (min-spec 30 fps) |",
        f"| GameThread (median / avg) | {ov['game_thread_ms']['median']:.2f} / {ov['game_thread_ms']['avg']:.2f} ms | ≤ 12 ms |",
        f"| RenderThread active (median / avg) | {ov['render_thread_ms']['median']:.2f} / {ov['render_thread_ms']['avg']:.2f} ms | ≤ 12 ms |",
        f"| Scene total triangles (loaded) | {inv['total_triangles'] / 1e6:.2f} M ({inv['static_mesh_actors']} SM actors, {inv['total_sections']} sections) | — |",
        f"| Rendered triangles (avg / max across VPs) | **{vis['avg_rendered_triangles'] / 1e6:.2f} M / {vis['max_rendered_triangles'] / 1e6:.2f} M** | ≤ 1.5 M |",
        f"| Rendered mesh sections (avg / max across VPs) | {vis['avg_rendered_sections']:.0f} / {vis['max_rendered_sections']} | — |",
        f"| RenderTarget Pool / Non-Stream Tex | {ov['memory_mb']['rt_pool_used_avg']:.0f} MB / {ov['memory_mb']['tex_non_streaming_avg']:.0f} MB | — |",
    ]
    if ov["rhi"]["draw_calls_avg"] > 0:
        lines.append(
            f"| RHI Draw Calls / Primitives (avg) | {ov['rhi']['draw_calls_avg']:.0f} / {ov['rhi']['primitives_avg']:.0f} | ≤ 2,000 draws |"
        )

    lines += [
        "",
        "## Per-Viewpoint Breakdown",
        "",
        "| Viewpoint | Frames | Med FPS | 1% Low | GPU ms | Game ms | Render ms | Max ms | Rendered Tris | Rendered Secs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for seg_id, seg in r["segments"].items():
        if not seg.get("frames"):
            continue
        v = seg.get("visibility", {})
        tris_s = f"{v['rendered_triangles'] / 1e6:.2f} M" if v.get("rendered_triangles") else "—"
        secs_s = str(v["rendered_sections"]) if v.get("rendered_sections") else "—"
        lines.append(
            f"| `{seg_id}` | {seg['frames']} | **{seg['fps']['median']:.1f}** | {seg['fps']['low_1pct']:.1f} | "
            f"{seg['gpu_ms']['median']:.2f} | {seg['game_thread_ms']['median']:.2f} | "
            f"{seg['render_thread_ms']['median']:.2f} | {seg['frame_ms']['max']:.1f} | {tris_s} | {secs_s} |"
        )

    lines += [
        "",
        "## Top GPU Passes (Overall Average)",
        "",
        "| GPU Pass | Avg ms | Median ms |",
        "|---|---:|---:|",
    ]
    for p in ov.get("top_gpu_passes", []):
        lines.append(f"| `{p['pass']}` | {p['avg_ms']:.2f} | {p['median_ms']:.2f} |")

    lines += [
        "",
        "## Loaded Scene Geometry Breakdown",
        "",
        "| Category | Actors | Sections | Triangles | Share |",
        "|---|---:|---:|---:|---:|",
    ]
    tot = max(inv["total_triangles"], 1)
    for cat, rec in inv.get("by_category", {}).items():
        pct = 100.0 * rec["triangles"] / tot
        lines.append(
            f"| `{cat}` | {rec['actors']} | {rec['sections']} | {rec['triangles']:,} | {pct:.1f}% |"
        )

    lines += [
        "",
        "## Active CVars",
        "",
        "```json",
        json.dumps(cv, indent=2),
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run fixed-viewpoint Unreal Engine performance benchmark.")
    ap.add_argument("--label", required=True, help="Short label for this run (e.g. baseline, d2_low, d3_terrain)")
    ap.add_argument("--level", default=None, help="Level name in viewpoints.json (defaults to currently open level)")
    ap.add_argument("--vp-seconds", type=float, default=5.0, help="Seconds to hold each fixed viewpoint (default 5.0)")
    ap.add_argument("--warmup", type=float, default=0.6, help="Seconds to trim after each camera cut (default 0.6)")
    ap.add_argument("--quick", action="store_true", help="Fast iteration mode: 2.0 s per viewpoint, no drive")
    ap.add_argument("--no-drive", action="store_true", help="Skip the smooth drive segment")
    ap.add_argument("--streaming-drive", action="store_true", help="Run only the 200 km/h Leblon->Arpoador streaming hitch test")
    ap.add_argument("--cvar", action="append", default=[], help="Temporary CVar override KEY=VALUE (repeatable)")
    ap.add_argument("--keep-csv", action="store_true", help="Keep raw CSV in Saved/Profiling/CSV/")
    args = ap.parse_args()

    vp_secs = 2.0 if args.quick else args.vp_seconds
    run_drive = False if (args.quick or args.no_drive) else True
    overrides = parse_cvar_overrides(args.cvar)

    report, json_path, md_path = run_benchmark(
        label=args.label,
        level_name=args.level,
        vp_seconds=vp_secs,
        warmup_s=args.warmup,
        run_drive=run_drive,
        streaming_drive_only=args.streaming_drive,
        cvar_overrides=overrides,
        keep_csv=args.keep_csv,
    )
    ov = report["overall"]
    vis = report["visibility_summary"]
    print("\n=== BENCHMARK COMPLETE ===")
    print(f"  Label:       {report['label']} ({report['level']})")
    print(f"  FPS:         median {ov['fps']['median']:.1f} | 1% low {ov['fps']['low_1pct']:.1f} | avg {ov['fps']['avg']:.1f}")
    print(f"  Frame / GPU: frame {ov['frame_ms']['median']:.2f} ms | GPU {ov['gpu_ms']['median']:.2f} ms | Game {ov['game_thread_ms']['median']:.2f} ms | Render {ov['render_thread_ms']['median']:.2f} ms")
    print(f"  Hitches:     >50ms: {ov['hitches']['gt_50ms']} | >100ms: {ov['hitches']['gt_100ms']} | max {ov['frame_ms']['max']:.1f} ms")
    print(f"  Triangles:   scene {report['scene_inventory']['total_triangles']/1e6:.2f} M | rendered avg {vis['avg_rendered_triangles']/1e6:.2f} M (max {vis['max_rendered_triangles']/1e6:.2f} M)")
    print(f"  Saved JSON:  {json_path}")
    print(f"  Saved MD:    {md_path}")


if __name__ == "__main__":
    main()
