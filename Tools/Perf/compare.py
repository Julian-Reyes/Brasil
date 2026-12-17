#!/usr/bin/env python3
"""Compare two saved benchmark JSON reports OR run a live A/B CVar comparison in Unreal.

Usage (compare two saved reports):
  python3 Tools/Perf/compare.py Docs/Performance/results/A.json Docs/Performance/results/B.json

Usage (live A/B test on the running editor):
  Tools/GeoPipeline/.venv/bin/python Tools/Perf/compare.py --ab \
    --a-label csm --a-cvar r.Shadow.Virtual.Enable=0 \
    --b-label vsm --b-cvar r.Shadow.Virtual.Enable=1 --quick
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PERF_DIR = Path(__file__).resolve().parent


def _pct_delta(a: float, b: float) -> str:
    if abs(a) < 1e-6:
        return "—"
    pct = 100.0 * (b - a) / a
    return f"{pct:+.1f}%"


def compare_reports(a: dict[str, Any], b: dict[str, Any]) -> str:
    aov, bov = a["overall"], b["overall"]
    avis, bvis = a["visibility_summary"], b["visibility_summary"]
    ainv, binv = a["scene_inventory"], b["scene_inventory"]

    lines = [
        f"# Comparison: `{a['label']}` vs `{b['label']}`",
        "",
        f"* **A:** `{a['label']}` (`{a['machine']['git_commit']}`, {a['machine']['timestamp_iso']})",
        f"* **B:** `{b['label']}` (`{b['machine']['git_commit']}`, {b['machine']['timestamp_iso']})",
        "",
        "| Metric | A | B | Delta | Status |",
        "|---|---:|---:|---:|---|",
    ]

    def _row(name: str, va: float, vb: float, unit: str, higher_better: bool) -> None:
        diff = vb - va
        pct_s = _pct_delta(va, vb)
        if abs(va) < 1e-6:
            status = ""
        else:
            pct = 100.0 * diff / va
            good = pct > 5.0 if higher_better else pct < -5.0
            bad = pct < -5.0 if higher_better else pct > 5.0
            status = "BETTER" if good else ("REGRESSION" if bad else "~same")
        lines.append(f"| {name} | {va:.2f} {unit} | {vb:.2f} {unit} | {diff:+.2f} ({pct_s}) | {status} |")

    _row("Median FPS", aov["fps"]["median"], bov["fps"]["median"], "fps", True)
    _row("1% Low FPS", aov["fps"]["low_1pct"], bov["fps"]["low_1pct"], "fps", True)
    _row("Frame time (median)", aov["frame_ms"]["median"], bov["frame_ms"]["median"], "ms", False)
    _row("GPU time (median)", aov["gpu_ms"]["median"], bov["gpu_ms"]["median"], "ms", False)
    _row("GameThread (median)", aov["game_thread_ms"]["median"], bov["game_thread_ms"]["median"], "ms", False)
    _row("RenderThread (median)", aov["render_thread_ms"]["median"], bov["render_thread_ms"]["median"], "ms", False)
    _row("Max frame time", aov["frame_ms"]["max"], bov["frame_ms"]["max"], "ms", False)
    _row("Scene triangles", ainv["total_triangles"] / 1e6, binv["total_triangles"] / 1e6, "M", False)
    _row("Rendered tris (avg)", avis["avg_rendered_triangles"] / 1e6, bvis["avg_rendered_triangles"] / 1e6, "M", False)
    _row("UE RSS", a["machine"]["ue_rss_mb"], b["machine"]["ue_rss_mb"], "MB", False)
    _row("RT Pool", aov["memory_mb"]["rt_pool_used_avg"], bov["memory_mb"]["rt_pool_used_avg"], "MB", False)

    # Per-viewpoint FPS diff
    common_segs = [k for k in a["segments"] if k in b["segments"]]
    if common_segs:
        lines += [
            "",
            "## Per-Viewpoint Delta",
            "",
            "| Viewpoint | A Med FPS | B Med FPS | FPS Delta | A GPU ms | B GPU ms | GPU Delta |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for k in common_segs:
            sa, sb = a["segments"][k], b["segments"][k]
            if not sa.get("frames") or not sb.get("frames"):
                continue
            af, bf = sa["fps"]["median"], sb["fps"]["median"]
            ag, bg = sa["gpu_ms"]["median"], sb["gpu_ms"]["median"]
            lines.append(
                f"| `{k}` | {af:.1f} | {bf:.1f} | {bf - af:+.1f} ({_pct_delta(af, bf)}) | "
                f"{ag:.2f} | {bg:.2f} | {bg - ag:+.2f} ({_pct_delta(ag, bg)}) |"
            )

    # Top GPU pass diffs
    pa = {p["pass"]: p["avg_ms"] for p in aov.get("top_gpu_passes", [])}
    pb = {p["pass"]: p["avg_ms"] for p in bov.get("top_gpu_passes", [])}
    all_passes = sorted(set(pa) | set(pb), key=lambda k: abs(pb.get(k, 0) - pa.get(k, 0)), reverse=True)
    if all_passes:
        lines += [
            "",
            "## Largest GPU Pass Changes",
            "",
            "| GPU Pass | A avg ms | B avg ms | Delta ms |",
            "|---|---:|---:|---:|",
        ]
        for p in all_passes[:10]:
            va, vb = pa.get(p, 0.0), pb.get(p, 0.0)
            lines.append(f"| `{p}` | {va:.2f} | {vb:.2f} | {vb - va:+.2f} |")

    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Compare two benchmark JSON reports or run an automated A/B test.")
    ap.add_argument("files", nargs="*", help="Two benchmark JSON files (A then B)")
    ap.add_argument("--ab", action="store_true", help="Run a live A/B comparison against the open Unreal Editor")
    ap.add_argument("--a-label", default="ab_A")
    ap.add_argument("--b-label", default="ab_B")
    ap.add_argument("--a-cvar", action="append", default=[], help="KEY=VAL for run A (repeatable)")
    ap.add_argument("--b-cvar", action="append", default=[], help="KEY=VAL for run B (repeatable)")
    ap.add_argument("--quick", action="store_true", help="2 s per viewpoint, skip drive")
    ap.add_argument("--vp-seconds", type=float, default=5.0)
    args = ap.parse_args()

    if args.ab:
        sys.path.insert(0, str(PERF_DIR))
        from benchmark import parse_cvar_overrides, run_benchmark

        vp_s = 2.0 if args.quick else args.vp_seconds
        rep_a, path_a, _ = run_benchmark(
            label=args.a_label,
            vp_seconds=vp_s,
            run_drive=not args.quick,
            cvar_overrides=parse_cvar_overrides(args.a_cvar),
        )
        rep_b, path_b, _ = run_benchmark(
            label=args.b_label,
            vp_seconds=vp_s,
            run_drive=not args.quick,
            cvar_overrides=parse_cvar_overrides(args.b_cvar),
        )
        print("\n" + compare_reports(rep_a, rep_b))
        print(f"\nSaved A: {path_a}\nSaved B: {path_b}")
        return

    if len(args.files) != 2:
        ap.error("Provide two JSON result paths, or use --ab for a live A/B test.")

    a = json.loads(Path(args.files[0]).read_text(encoding="utf-8"))
    b = json.loads(Path(args.files[1]).read_text(encoding="utf-8"))
    print(compare_reports(a, b))


if __name__ == "__main__":
    main()
