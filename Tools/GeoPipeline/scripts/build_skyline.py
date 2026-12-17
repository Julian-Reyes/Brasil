"""Step 5e (D4 / P4) - build an always-loaded low-poly Skyline layer for an AOI.

Design rule (Docs/Map/DesignPriorities.md, DevMachinePlan.md D4):
  Dois Irmaos, Pedra da Gavea, Corcovado, Morro do Cantagalo, Pao de Acucar, and the beachfront tower
  line must stay visible from anywhere along the beach even when distant World Partition cells stream out.

Outputs (GeoData/exports/<aoi>/skyline/):
  SM_Skyline_Mountains.obj   coarse mountain backdrop (z > 18 m only, sunk -2.5 m inside AOI to avoid z-fighting)
  SM_Skyline_Towers.obj      4-corner OBB impostors of tall formal towers (inset 0.45 m inside real meshes)

Both are appended to manifest.json with kind="Skyline", collision="none", always_loaded=True, cast_shadow=False.

Usage:  .venv/bin/python scripts/build_skyline.py --aoi test_leblon_arpoador
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rio_geo import buildings as bld  # noqa: E402
from rio_geo import terrain as ter  # noqa: E402
from rio_geo.common import (CONFIG, EXPORTS_DIR, PROCESSED_DIR, PROJECT_DIR, RAW_DIR,  # noqa: E402
                            aoi_bbox_utm, utm_to_ue)
from rio_geo.meshio import MeshBuilder  # noqa: E402


def _add_pedra_da_gavea(mb, pivot_e, pivot_n):
    """Low-poly flat-topped granite monolith at Pedra da Gavea's real UTM location (676050, 7455900, 844 m).
    Just outside full_10m.tif (left=678652), so synthesized as a recognizable silhouette on the western horizon."""
    ce, cn = 676050.0 - pivot_e, 7455900.0 - pivot_n
    # Concentric rings from base (z=-10) to flat granite summit table (z=844 m)
    rings = [
        (1150.0, 950.0, -10.0),
        (820.0, 680.0, 220.0),
        (540.0, 440.0, 520.0),
        (360.0, 290.0, 760.0),
        (260.0, 190.0, 844.0),
    ]
    n_seg = 14
    ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    # Slight deterministic cragginess so it reads as granite rather than a smooth cone
    crag = 1.0 + 0.08 * np.sin(3.0 * ang) + 0.05 * np.cos(5.0 * ang)
    verts = []
    for rx, ry, z in rings:
        for i in range(n_seg):
            verts.append((ce + rx * crag[i] * math.cos(ang[i]), cn + ry * crag[i] * math.sin(ang[i]), z))
    center_idx = len(verts)
    verts.append((ce, cn, 844.0))
    tris = []
    for r in range(len(rings) - 1):
        b0, b1 = r * n_seg, (r + 1) * n_seg
        for i in range(n_seg):
            j = (i + 1) % n_seg
            tris.append((b0 + i, b0 + j, b1 + j))
            tris.append((b0 + i, b1 + j, b1 + i))
    top_b = (len(rings) - 1) * n_seg
    for i in range(n_seg):
        j = (i + 1) % n_seg
        tris.append((top_b + i, top_b + j, center_idx))
    mb.add("M_Terrain", np.asarray(verts), np.asarray(tris, dtype=np.int64))


def build_mountains(aoi_bbox, pivot_e, pivot_n, step_m=80.0, min_z_m=18.0):
    """Build coarse mountain skyline mesh from full_10m.tif + surveyed landmark peaks."""
    dem_path = PROCESSED_DIR / "dem" / "full_10m.tif"
    with rasterio.open(dem_path) as src:
        dsm = src.read(1).astype(np.float64)
        tf = src.transform
        b = src.bounds

    # Apply surveyed peak corrections (Dois Irmaos 539 m, Corcovado 710 m, Pao de Acucar 396 m, etc.)
    full_ref = RAW_DIR / "osm" / "full" / "reference.gpkg"
    if full_ref.exists():
        pts = gpd.read_file(full_ref, layer="points")
        radii = CONFIG["landmark_peaks"]["radius_m"]
        sel = pts[pts["name"].isin(radii) & pts["natural"].astype(str).eq("peak")]
        moved = CONFIG["landmark_peaks"].get("centre_utm", {})
        peaks = [(r["name"], *moved.get(r["name"], (r.geometry.x, r.geometry.y)), float(r["ele"]), radii[r["name"]])
                 for _, r in sel.iterrows() if str(r.get("ele")) not in ("nan", "None")]
        peaks.sort(key=lambda p: -p[3])
        ter.raise_landmark_peaks(dsm, tf, peaks)

    # Sample coarse grid covering Zona Sul mountains (south of N7464500)
    w = max(b.left + 20.0, 678700.0)
    s = max(b.bottom + 20.0, 7454400.0)
    e = min(b.right - 20.0, 690400.0)
    n = min(b.top - 20.0, 7464500.0)
    hf = ter.resample_to_grid(dsm, tf, (w, s, e, n), step_m)
    xs, ys = hf.coords()
    X, Y = np.meshgrid(xs, ys)

    # Slightly sink mountain impostor inside the AOI so high-detail local terrain tiles win with zero z-fighting
    aw, as_, ae, an = aoi_bbox
    inside_aoi = (X >= aw - step_m) & (X <= ae + step_m) & (Y >= as_ - step_m) & (Y <= an + step_m)
    z = np.where(inside_aoi, hf.z - 2.5, hf.z)

    # Emit only quads where at least one corner is above min_z_m (mountains/hills only, never flat plain/sea)
    ny, nx = z.shape
    gy, gx = np.gradient(z, step_m)
    n_len = np.sqrt(gx * gx + gy * gy + 1.0)
    gnx, gny, gnz = -gx / n_len, -gy / n_len, 1.0 / n_len

    idx = np.arange(ny * nx).reshape(ny, nx)
    a, b_i = idx[:-1, :-1], idx[:-1, 1:]
    c, d = idx[1:, 1:], idx[1:, :-1]
    keep = (z[:-1, :-1] > min_z_m) | (z[:-1, 1:] > min_z_m) | (z[1:, 1:] > min_z_m) | (z[1:, :-1] > min_z_m)
    ka, kb, kc, kd = a[keep], b_i[keep], c[keep], d[keep]
    raw_tris = np.concatenate([np.column_stack([ka, kb, kc]), np.column_stack([ka, kc, kd])])

    # Compact to only referenced vertices
    used, inv = np.unique(raw_tris, return_inverse=True)
    tris = inv.reshape(-1, 3)
    uy, ux = np.divmod(used, nx)
    verts = np.column_stack([xs[ux] - pivot_e, ys[uy] - pivot_n, z[uy, ux]])
    norms = np.column_stack([gnx[uy, ux], gny[uy, ux], gnz[uy, ux]])

    mb = MeshBuilder()
    if len(tris):
        mb.add("M_Terrain", verts, tris, norms)
    _add_pedra_da_gavea(mb, pivot_e, pivot_n)
    return mb


def build_towers(out_dir, pivot_e, pivot_n, min_height_m=22.0, inset_m=0.45):
    """Build 4-corner OBB impostors for tall formal buildings so the beachfront skyline never pops."""
    houses_path = out_dir / "houses.gpkg"
    if not houses_path.exists():
        return MeshBuilder(), 0
    houses = gpd.read_file(houses_path)
    tall = houses[(~houses["informal"]) & ((houses["top"] - houses["ground_max"]) >= min_height_m)]

    mb = MeshBuilder()
    count = 0
    for _, r in tall.iterrows():
        poly = r.geometry
        if poly is None or poly.is_empty:
            continue
        obb = poly.minimum_rotated_rectangle
        if obb.geom_type != "Polygon":
            continue
        shrunk = obb.buffer(-inset_m, join_style="mitre")
        if shrunk.is_empty or shrunk.geom_type != "Polygon" or shrunk.area < 16.0:
            continue
        z0 = float(r["ground_min"]) - 0.5
        z1 = float(r["top"]) - inset_m
        if z1 <= z0 + 5.0:
            continue
        mesh = bld.extrude(shrunk, z0, z1, (pivot_e, pivot_n))
        if mesh is None:
            continue
        mat = r.get("material") if isinstance(r.get("material"), str) and r.get("material") else "M_FacadeWhite"
        mb.add(mat, *mesh)
        count += 1
    return mb, count


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--aoi", required=True)
    ap.add_argument("--min-tower-m", type=float, default=22.0)
    ap.add_argument("--mountain-step-m", type=float, default=80.0)
    args = ap.parse_args()

    out = EXPORTS_DIR / args.aoi
    sky_dir = out / "skyline"
    sky_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text())

    bbox = aoi_bbox_utm(args.aoi)
    W, S, E, N = bbox
    pe, pn = 0.5 * (W + E), 0.5 * (S + N)
    ux, uy, uz = utm_to_ue(pe, pn, 0.0)

    mtn = build_mountains(bbox, pe, pn, step_m=args.mountain_step_m)
    towers, n_towers = build_towers(out, pe, pn, min_height_m=args.min_tower_m)

    # Remove any previous Skyline entries before appending fresh ones
    manifest["actors"] = [a for a in manifest["actors"] if a.get("kind") != "Skyline"]

    added = []
    for name, mb in (("SM_Skyline_Mountains", mtn), ("SM_Skyline_Towers", towers)):
        if not mb.triangle_count:
            continue
        obj_path = sky_dir / f"{name}.obj"
        mb.write_obj(obj_path, None)
        entry = {
            "asset": name,
            "kind": "Skyline",
            "obj": str(obj_path),
            "label": f"GEN_{name[3:]}",
            "location_cm": [ux, uy, uz],
            "pivot_utm": [pe, pn],
            "materials": sorted(mb.parts),
            "triangles": mb.triangle_count,
            "collision": "none",
            "always_loaded": True,
            "cast_shadow": False,
        }
        manifest["actors"].append(entry)
        added.append(entry)

    # Also update always_loaded in manifest from project.json
    manifest["always_loaded"] = bool(CONFIG["aois"][args.aoi].get("always_loaded", False))
    manifest_text = json.dumps(manifest, indent=2)
    manifest_path.write_text(manifest_text)
    saved = PROJECT_DIR / "Saved" / "RioPipeline" / f"{args.aoi}_manifest.json"
    saved.write_text(manifest_text)

    print(
        f"[{time.time() - t0:.1f}s] skyline ({args.aoi}): "
        f"mountains {mtn.triangle_count:,} tris, towers {n_towers} OBBs ({towers.triangle_count:,} tris), "
        f"total {(mtn.triangle_count + towers.triangle_count):,} tris -> {sky_dir}"
    )


if __name__ == "__main__":
    main()
