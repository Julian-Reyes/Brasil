#!/usr/bin/env python3
"""Parse an Unreal Engine CSV profile (Saved/Profiling/CSV/Profile*.csv) into performance metrics.

Supports:
- Handling UE 5.8's [HasHeaderRowAtEnd] trailing header/metadata rows cleanly.
- Overall and per-event-segment metrics (sliced on `csvprofile event <ID>` markers).
- Median FPS, average FPS, 1% low FPS (99th percentile frame time), 0.1% low FPS, hitches (>50 ms / >100 ms).
- GameThread, RenderThread (direct column or sum of Exclusive/RenderThread/* excluding EventWait), GPU, RHIThread ms.
- Top GPU passes (GPU/*), RHI draw calls & primitives (when populated), memory & render target pool.

Usage:
  python3 Tools/Perf/csv_summary.py Saved/Profiling/CSV/Profile(20261215_144728).csv
  python3 Tools/Perf/csv_summary.py --latest --json
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import re
from pathlib import Path
from typing import Any


EVENT_RE = re.compile(r"Cmd:\s*csvprofile\s+event\s+([A-Za-z0-9_.\-]+)", re.IGNORECASE)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def _col_vals(rows: list[list[str]], idx: int | None) -> list[float]:
    if idx is None:
        return []
    out: list[float] = []
    for r in rows:
        if len(r) > idx and r[idx]:
            try:
                out.append(float(r[idx]))
            except ValueError:
                pass
    return out


def load_ue_csv(path: str | Path) -> tuple[list[str], list[list[str]], list[tuple[int, str]]]:
    """Load UE CSV, resolving [HasHeaderRowAtEnd] and extracting event markers."""
    p = Path(path)
    with p.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        first_header = next(reader, [])
        data_rows: list[list[str]] = []
        final_header = first_header
        for row in reader:
            if not row:
                continue
            if row[0] == "EVENTS":
                final_header = row
                continue
            if row[0].startswith("["):
                continue
            data_rows.append(row)

    headers = final_header if len(final_header) >= len(first_header) else first_header
    ev_idx = headers.index("EVENTS") if "EVENTS" in headers else None
    events: list[tuple[int, str]] = []
    if ev_idx is not None:
        for i, row in enumerate(data_rows):
            if len(row) > ev_idx and row[ev_idx]:
                for m in EVENT_RE.finditer(row[ev_idx]):
                    events.append((i, m.group(1)))
    return headers, data_rows, events


def summarize_rows(
    headers: list[str],
    rows: list[list[str]],
    top_gpu_n: int = 12,
) -> dict[str, Any]:
    """Compute summary statistics over a slice of CSV frame rows."""
    hmap = {h: i for i, h in enumerate(headers)}
    ft = _col_vals(rows, hmap.get("FrameTime"))
    if not ft:
        return {"frames": 0}

    ft_sorted = sorted(ft)
    n = len(ft)
    total_s = sum(ft) / 1000.0
    ft_median = _percentile(ft_sorted, 50.0)
    ft_avg = sum(ft) / n
    ft_p95 = _percentile(ft_sorted, 95.0)
    ft_p99 = _percentile(ft_sorted, 99.0)
    ft_p999 = _percentile(ft_sorted, 99.9)
    ft_max = ft_sorted[-1]

    fps_median = 1000.0 / ft_median if ft_median > 0 else 0.0
    fps_avg = 1000.0 / ft_avg if ft_avg > 0 else 0.0
    fps_1pct_low = 1000.0 / ft_p99 if ft_p99 > 0 else 0.0
    fps_01pct_low = 1000.0 / ft_p999 if ft_p999 > 0 else 0.0

    gt = _col_vals(rows, hmap.get("GameThreadTime"))
    gpu = _col_vals(rows, hmap.get("GPUTime"))
    rhi_t = _col_vals(rows, hmap.get("RHIThreadTime"))

    # RenderThreadTime: prefer UE's direct column if nonzero, else sum active Exclusive/RenderThread/*
    rt_direct = _col_vals(rows, hmap.get("RenderThreadTime"))
    rt_crit = _col_vals(rows, hmap.get("RenderThreadTime_CriticalPath"))
    if rt_direct and max(rt_direct) > 0.01:
        rt = rt_direct
        rt_source = "RenderThreadTime"
    elif rt_crit and max(rt_crit) > 0.01:
        rt = rt_crit
        rt_source = "RenderThreadTime_CriticalPath"
    else:
        rt_cols = [
            i
            for i, h in enumerate(headers)
            if h.startswith("Exclusive/RenderThread/") and "EventWait" not in h
        ]
        rt = []
        for row in rows:
            s = 0.0
            for idx in rt_cols:
                if len(row) > idx and row[idx]:
                    try:
                        s += float(row[idx])
                    except ValueError:
                        pass
            rt.append(s)
        rt_source = "sum(Exclusive/RenderThread/* excl EventWait)"

    def _stats(vals: list[float]) -> dict[str, float]:
        if not vals:
            return {"avg": 0.0, "median": 0.0, "p99": 0.0, "max": 0.0}
        sv = sorted(vals)
        return {
            "avg": round(sum(vals) / len(vals), 2),
            "median": round(_percentile(sv, 50.0), 2),
            "p99": round(_percentile(sv, 99.0), 2),
            "max": round(sv[-1], 2),
        }

    # Top GPU passes
    gpu_passes: list[tuple[float, float, str]] = []
    for i, h in enumerate(headers):
        if h.startswith("GPU/"):
            vals = _col_vals(rows, i)
            if vals:
                avg = sum(vals) / len(vals)
                if avg >= 0.05:
                    med = _percentile(sorted(vals), 50.0)
                    gpu_passes.append((avg, med, h[4:]))
    gpu_passes.sort(reverse=True)
    top_gpu = [
        {"pass": name, "avg_ms": round(avg, 2), "median_ms": round(med, 2)}
        for avg, med, name in gpu_passes[:top_gpu_n]
    ]

    # RHI draws / primitives (0 on Metal when Nanite/RHIStats off, populated on DX11/DX12 or non-Nanite)
    draws = _col_vals(rows, hmap.get("RHI/DrawCalls"))
    prims = _col_vals(rows, hmap.get("RHI/PrimitivesDrawn"))

    # Memory / pool / actors
    mem_free = _col_vals(rows, hmap.get("MemoryFreeMB"))
    rt_pool = _col_vals(rows, hmap.get("RenderTargetPoolUsed"))
    tex_pool = _col_vals(rows, hmap.get("TextureStreaming/StreamingPool"))
    non_stream = _col_vals(rows, hmap.get("TextureStreaming/NonStreamingMips"))
    shader_mb = _col_vals(rows, hmap.get("Shaders/ShaderMemoryMB"))
    sm_actors = _col_vals(rows, hmap.get("ActorCount/StaticMeshActor"))
    total_actors = _col_vals(rows, hmap.get("ActorCount/TotalActorCount"))

    return {
        "frames": n,
        "duration_s": round(total_s, 2),
        "fps": {
            "median": round(fps_median, 1),
            "avg": round(fps_avg, 1),
            "low_1pct": round(fps_1pct_low, 1),
            "low_01pct": round(fps_01pct_low, 1),
        },
        "frame_ms": {
            "median": round(ft_median, 2),
            "avg": round(ft_avg, 2),
            "p95": round(ft_p95, 2),
            "p99": round(ft_p99, 2),
            "max": round(ft_max, 2),
        },
        "hitches": {
            "gt_50ms": sum(1 for x in ft if x > 50.0),
            "gt_100ms": sum(1 for x in ft if x > 100.0),
        },
        "game_thread_ms": _stats(gt),
        "render_thread_ms": {**_stats(rt), "source": rt_source},
        "gpu_ms": _stats(gpu),
        "rhi_thread_ms": _stats(rhi_t),
        "rhi": {
            "draw_calls_avg": round(sum(draws) / len(draws), 1) if draws else 0.0,
            "primitives_avg": round(sum(prims) / len(prims), 1) if prims else 0.0,
        },
        "memory_mb": {
            "free_avg": round(sum(mem_free) / len(mem_free), 1) if mem_free else 0.0,
            "rt_pool_used_avg": round(sum(rt_pool) / len(rt_pool), 1) if rt_pool else 0.0,
            "tex_streaming_pool_avg": round(sum(tex_pool) / len(tex_pool), 1) if tex_pool else 0.0,
            "tex_non_streaming_avg": round(sum(non_stream) / len(non_stream), 1) if non_stream else 0.0,
            "shader_mem_avg": round(sum(shader_mb) / len(shader_mb), 1) if shader_mb else 0.0,
        },
        "actors": {
            "static_mesh_avg": round(sum(sm_actors) / len(sm_actors), 1) if sm_actors else 0.0,
            "total_avg": round(sum(total_actors) / len(total_actors), 1) if total_actors else 0.0,
        },
        "top_gpu_passes": top_gpu,
    }


def _drop_warmup_ms(headers: list[str], rows: list[list[str]], warmup_ms: float) -> list[list[str]]:
    if warmup_ms <= 0 or not rows or "FrameTime" not in headers:
        return rows
    ft_idx = headers.index("FrameTime")
    acc = 0.0
    for i, r in enumerate(rows):
        if len(r) > ft_idx and r[ft_idx]:
            try:
                acc += float(r[ft_idx])
            except ValueError:
                pass
        if acc >= warmup_ms:
            return rows[i + 1 :] if i + 1 < len(rows) else rows
    return rows


def parse_csv_profile(
    path: str | Path,
    warmup_s: float = 0.5,
    top_gpu_n: int = 12,
) -> dict[str, Any]:
    """Parse a UE CSV profile and return both overall and per-event-segment summaries."""
    headers, rows, events = load_ue_csv(path)
    segments: dict[str, dict[str, Any]] = {}

    if events:
        for idx, (start_row, name) in enumerate(events):
            if name.upper() in ("END", "STOP"):
                continue
            end_row = events[idx + 1][0] if idx + 1 < len(events) else len(rows)
            seg_rows = rows[start_row:end_row]
            # Keep full frames for drive segments; trim camera-cut settle frames for static VPs
            drop_ms = 0.0 if name.upper().startswith("DRIVE") else warmup_s * 1000.0
            trimmed = _drop_warmup_ms(headers, seg_rows, drop_ms)
            if len(trimmed) < 5:
                trimmed = seg_rows
            segments[name] = summarize_rows(headers, trimmed, top_gpu_n=top_gpu_n)

        # Overall combines all steady-state frames across benchmark segments
        combined: list[list[str]] = []
        for idx, (start_row, name) in enumerate(events):
            if name.upper() in ("END", "STOP"):
                continue
            end_row = events[idx + 1][0] if idx + 1 < len(events) else len(rows)
            seg_rows = rows[start_row:end_row]
            drop_ms = 0.0 if name.upper().startswith("DRIVE") else warmup_s * 1000.0
            trimmed = _drop_warmup_ms(headers, seg_rows, drop_ms)
            combined.extend(trimmed if len(trimmed) >= 5 else seg_rows)
        overall = summarize_rows(headers, combined or rows, top_gpu_n=top_gpu_n)
    else:
        trimmed = _drop_warmup_ms(headers, rows, warmup_s * 1000.0)
        overall = summarize_rows(headers, trimmed if len(trimmed) >= 5 else rows, top_gpu_n=top_gpu_n)

    return {
        "csv_file": str(path),
        "total_raw_frames": len(rows),
        "overall": overall,
        "segments": segments,
    }


def format_text_summary(summary: dict[str, Any]) -> str:
    ov = summary["overall"]
    if not ov.get("frames"):
        return f"No frames found in {summary['csv_file']}"
    lines = [
        f"CSV: {summary['csv_file']} ({ov['frames']} steady frames, {ov['duration_s']} s)",
        f"  FPS:    median {ov['fps']['median']:.1f} | avg {ov['fps']['avg']:.1f} | 1% low {ov['fps']['low_1pct']:.1f} | 0.1% low {ov['fps']['low_01pct']:.1f}",
        f"  Frame:  median {ov['frame_ms']['median']:.2f} ms | p99 {ov['frame_ms']['p99']:.2f} ms | max {ov['frame_ms']['max']:.2f} ms | hitches >50ms: {ov['hitches']['gt_50ms']}, >100ms: {ov['hitches']['gt_100ms']}",
        f"  CPU/GPU: Game {ov['game_thread_ms']['median']:.2f} ms | Render {ov['render_thread_ms']['median']:.2f} ms | GPU {ov['gpu_ms']['median']:.2f} ms | RHI {ov['rhi_thread_ms']['median']:.2f} ms",
        f"  Memory: RT Pool {ov['memory_mb']['rt_pool_used_avg']:.0f} MB | Non-Stream Tex {ov['memory_mb']['tex_non_streaming_avg']:.0f} MB | Free {ov['memory_mb']['free_avg']:.0f} MB",
    ]
    if ov["rhi"]["draw_calls_avg"] > 0:
        lines.append(
            f"  RHI:    Draws {ov['rhi']['draw_calls_avg']:.0f} | Primitives {ov['rhi']['primitives_avg']:.0f}"
        )
    if ov["top_gpu_passes"]:
        top_str = ", ".join(f"{p['pass']} {p['avg_ms']:.2f}ms" for p in ov["top_gpu_passes"][:8])
        lines.append(f"  Top GPU: {top_str}")
    if summary.get("segments"):
        lines.append("\nPer-segment breakdown:")
        lines.append(f"  {'Segment':28s} {'Frames':>6s} {'MedFPS':>7s} {'1%Low':>7s} {'GameMs':>7s} {'RendMs':>7s} {'GPUMs':>7s} {'MaxMs':>7s}")
        for name, seg in summary["segments"].items():
            if not seg.get("frames"):
                continue
            lines.append(
                f"  {name:28s} {seg['frames']:6d} {seg['fps']['median']:7.1f} {seg['fps']['low_1pct']:7.1f} "
                f"{seg['game_thread_ms']['median']:7.2f} {seg['render_thread_ms']['median']:7.2f} "
                f"{seg['gpu_ms']['median']:7.2f} {seg['frame_ms']['max']:7.1f}"
            )
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Summarize an Unreal Engine CSV profile.")
    ap.add_argument("csv_path", nargs="?", help="Path to CSV file")
    ap.add_argument("--latest", action="store_true", help="Use newest CSV in Saved/Profiling/CSV/")
    ap.add_argument("--warmup", type=float, default=0.5, help="Warmup seconds to trim per viewpoint")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()

    if args.latest or not args.csv_path:
        root = Path(__file__).resolve().parents[2]
        files = sorted(glob.glob(str(root / "Saved/Profiling/CSV/*.csv")))
        if not files:
            raise SystemExit("No CSV profiles found in Saved/Profiling/CSV/")
        target = Path(files[-1])
    else:
        target = Path(args.csv_path)

    summary = parse_csv_profile(target, warmup_s=args.warmup)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(format_text_summary(summary))


if __name__ == "__main__":
    main()
