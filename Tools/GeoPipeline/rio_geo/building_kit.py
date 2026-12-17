"""Modular instanced building kit (D5 / PerformancePlan §5).

Generates a small set of unit-normalized (1 m x 1 m x 1 m, centered at XY=0, base at Z=0)
building modules with LOD0 + LOD1 meshes, simple box collision flags, and per-class cull distances.
Every district (Leblon-Arpoador, Copacabana, Vidigal, Lagoa, Centro, compressed map) shares the
same kit under /Game/Rio/Kit/Buildings/ and instances buildings via HISM per tile.
"""
import math
from pathlib import Path

import numpy as np

from .meshio import MeshBuilder


def _box_verts_tris(hx, hy, z0, z1, include_bottom=False):
    """Axis-aligned box centered at (0,0), half-extents (hx, hy), Z in [z0, z1], CCW outward normals."""
    v = [
        # +Y (north)
        (-hx, hy, z0), (hx, hy, z0), (hx, hy, z1), (-hx, hy, z1),
        # -Y (south)
        (hx, -hy, z0), (-hx, -hy, z0), (-hx, -hy, z1), (hx, -hy, z1),
        # +X (east)
        (hx, hy, z0), (hx, -hy, z0), (hx, -hy, z1), (hx, hy, z1),
        # -X (west)
        (-hx, -hy, z0), (-hx, hy, z0), (-hx, hy, z1), (-hx, -hy, z1),
        # +Z (roof)
        (-hx, -hy, z1), (hx, -hy, z1), (hx, hy, z1), (-hx, hy, z1),
    ]
    n = (
        [(0.0, 1.0, 0.0)] * 4
        + [(0.0, -1.0, 0.0)] * 4
        + [(1.0, 0.0, 0.0)] * 4
        + [(-1.0, 0.0, 0.0)] * 4
        + [(0.0, 0.0, 1.0)] * 4
    )
    t = []
    for f in range(5):
        o = f * 4
        t += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    if include_bottom:
        o = len(v)
        v += [(-hx, hy, z0), (hx, hy, z0), (hx, -hy, z0), (-hx, -hy, z0)]
        n += [(0.0, 0.0, -1.0)] * 4
        t += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    return np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64), np.asarray(n, dtype=np.float64)


def _add_parapet_body(mb, mat="M_FacadeWhite", rim_h=0.06, rim_inset=0.04):
    """Unit 1x1x1 body with a clean stepped rooftop parapet rim on LOD0 (~36 tris)."""
    # Main shaft (0 .. 1 - rim_h)
    v0, t0, n0 = _box_verts_tris(0.5, 0.5, 0.0, 1.0 - rim_h)
    mb.add(mat, v0, t0, n0)
    # 4 parapet rim walls around the top (1 - rim_h .. 1.0)
    z0, z1 = 1.0 - rim_h, 1.0
    t = rim_inset
    # North, South, East, West rim bars
    for (cx, cy, hx, hy) in (
        (0.0, 0.5 - t * 0.5, 0.5, t * 0.5),
        (0.0, -0.5 + t * 0.5, 0.5, t * 0.5),
        (0.5 - t * 0.5, 0.0, t * 0.5, 0.5 - t),
        (-0.5 + t * 0.5, 0.0, t * 0.5, 0.5 - t),
    ):
        bv, bt, bn = _box_verts_tris(hx, hy, z0, z1)
        bv = bv + np.array([cx, cy, 0.0])
        mb.add(mat, bv, bt, bn)


def _add_podium_body(mb, mat="M_GroundFloor"):
    """Unit 1x1x1 ground-floor shopfront / pilotis band with subtle top cornice ledge (~20 tris)."""
    v0, t0, n0 = _box_verts_tris(0.495, 0.495, 0.0, 0.88)
    mb.add(mat, v0, t0, n0)
    v1, t1, n1 = _box_verts_tris(0.505, 0.505, 0.88, 1.0)
    mb.add(mat, v1, t1, n1)


def _add_water_tank(mb, mat="M_WaterTank", segs=8):
    """Unit 1x1x1 octagonal rooftop water tank (caixa d'agua, ~24 tris)."""
    ang = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    r = 0.5
    verts, norms, tris = [], [], []
    for i in range(segs):
        j = (i + 1) % segs
        ax, ay = r * math.cos(ang[i]), r * math.sin(ang[i])
        bx, by = r * math.cos(ang[j]), r * math.sin(ang[j])
        nx, ny = math.cos(0.5 * (ang[i] + ang[j])), math.sin(0.5 * (ang[i] + ang[j]))
        o = len(verts)
        verts += [(ax, ay, 0.0), (bx, by, 0.0), (bx, by, 1.0), (ax, ay, 1.0)]
        norms += [(nx, ny, 0.0)] * 4
        tris += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
    # Top cap
    c_idx = len(verts)
    verts.append((0.0, 0.0, 1.0))
    norms.append((0.0, 0.0, 1.0))
    ring_start = len(verts)
    for i in range(segs):
        verts.append((r * math.cos(ang[i]), r * math.sin(ang[i]), 1.0))
        norms.append((0.0, 0.0, 1.0))
    for i in range(segs):
        j = (i + 1) % segs
        tris.append((c_idx, ring_start + i, ring_start + j))
    mb.add(mat, np.asarray(verts), np.asarray(tris, dtype=np.int64), np.asarray(norms))


# Kit catalog metadata: collision, cull distance (metres, 0 = stream-bound), default material
KIT_SPECS = {
    "SM_Kit_Formal_Body": {
        "default_material": "M_FacadeWhite",
        "collision": "box",
        "cull_start_m": 0.0,
        "cull_end_m": 0.0,
        "cast_shadow": True,
    },
    "SM_Kit_Formal_Podium": {
        "default_material": "M_GroundFloor",
        "collision": "box",
        "cull_start_m": 0.0,
        "cull_end_m": 0.0,
        "cast_shadow": True,
    },
    "SM_Kit_Roof_MachineRoom": {
        "default_material": "M_RoofConcrete",
        "collision": "none",
        "cull_start_m": 220.0,
        "cull_end_m": 280.0,
        "cast_shadow": False,
    },
    "SM_Kit_Favela_House": {
        "default_material": "M_BuildingInformal",
        "collision": "box",
        "cull_start_m": 0.0,
        "cull_end_m": 0.0,
        "cast_shadow": True,
    },
    "SM_Kit_Favela_RoofRoom": {
        "default_material": "M_HouseRender",
        "collision": "none",
        "cull_start_m": 150.0,
        "cull_end_m": 210.0,
        "cast_shadow": False,
    },
    "SM_Kit_WaterTank": {
        "default_material": "M_WaterTank",
        "collision": "none",
        "cull_start_m": 120.0,
        "cull_end_m": 170.0,
        "cast_shadow": False,
    },
}


def export_kit(kit_dir: Path, max_module_tris: int = 500) -> dict:
    """Write all modular building kit LOD0 + LOD1 OBJs to kit_dir and return manifest metadata."""
    kit_dir.mkdir(parents=True, exist_ok=True)
    builders_lod0 = {}
    builders_lod1 = {}

    # 1. Formal body (LOD0 parapet rim, LOD1 simple box)
    m0 = MeshBuilder()
    _add_parapet_body(m0, "M_FacadeWhite", rim_h=0.05, rim_inset=0.035)
    m1 = MeshBuilder()
    m1.add("M_FacadeWhite", *_box_verts_tris(0.5, 0.5, 0.0, 1.0))
    builders_lod0["SM_Kit_Formal_Body"] = m0
    builders_lod1["SM_Kit_Formal_Body"] = m1

    # 2. Formal podium
    p0 = MeshBuilder()
    _add_podium_body(p0, "M_GroundFloor")
    p1 = MeshBuilder()
    p1.add("M_GroundFloor", *_box_verts_tris(0.5, 0.5, 0.0, 1.0))
    builders_lod0["SM_Kit_Formal_Podium"] = p0
    builders_lod1["SM_Kit_Formal_Podium"] = p1

    # 3. Roof machine room
    r0 = MeshBuilder()
    r0.add("M_RoofConcrete", *_box_verts_tris(0.5, 0.5, 0.0, 1.0))
    builders_lod0["SM_Kit_Roof_MachineRoom"] = r0

    # 4. Favela house (LOD0 laje parapet rim, LOD1 simple box)
    f0 = MeshBuilder()
    _add_parapet_body(f0, "M_BuildingInformal", rim_h=0.07, rim_inset=0.045)
    f1 = MeshBuilder()
    f1.add("M_BuildingInformal", *_box_verts_tris(0.5, 0.5, 0.0, 1.0))
    builders_lod0["SM_Kit_Favela_House"] = f0
    builders_lod1["SM_Kit_Favela_House"] = f1

    # 5. Favela roof room
    fr0 = MeshBuilder()
    fr0.add("M_HouseRender", *_box_verts_tris(0.5, 0.5, 0.0, 1.0))
    builders_lod0["SM_Kit_Favela_RoofRoom"] = fr0

    # 6. Water tank
    wt0 = MeshBuilder()
    _add_water_tank(wt0, "M_WaterTank", segs=8)
    builders_lod0["SM_Kit_WaterTank"] = wt0

    out_meta = {}
    for name, spec in KIT_SPECS.items():
        mb0 = builders_lod0[name]
        if mb0.triangle_count > max_module_tris:
            raise RuntimeError(f"Building kit module {name} exceeds budget: {mb0.triangle_count} > {max_module_tris}")
        obj0 = kit_dir / f"{name}.obj"
        mb0.write_obj(obj0, None)
        entry = {
            **spec,
            "asset": name,
            "obj": str(obj0),
            "triangles_lod0": mb0.triangle_count,
        }
        if name in builders_lod1:
            mb1 = builders_lod1[name]
            obj1 = kit_dir / f"{name}_LOD1.obj"
            mb1.write_obj(obj1, None)
            entry["lod1_obj"] = str(obj1)
            entry["triangles_lod1"] = mb1.triangle_count
        out_meta[name] = entry
    return out_meta


def obb_instance_transform(poly, z0, z1, pivot):
    """Fit a rotated bounding box to `poly` and return (loc_ue_cm, yaw_ue_deg, scale, fill_ratio).

    Returns None if polygon is degenerate.
    Coordinate convention: UE +X = East, UE +Y = -North (South), UE +Z = Up, units = cm.
    Unit kit meshes are 1 m (100 cm) cubes centered at XY=0 with base at Z=0, top at Z=1.
    """
    if poly is None or poly.is_empty or poly.area < 4.0:
        return None
    obb = poly.minimum_rotated_rectangle
    if obb.geom_type != "Polygon" or obb.area < 4.0:
        return None
    coords = np.asarray(obb.exterior.coords)[:4, :2]
    if len(coords) < 4:
        return None
    e0 = coords[1] - coords[0]
    e1 = coords[2] - coords[1]
    l0 = float(np.hypot(e0[0], e0[1]))
    l1 = float(np.hypot(e1[0], e1[1]))
    if l0 < 1.0 or l1 < 1.0 or z1 <= z0 + 0.5:
        return None
    # Align local +X along the longer edge for deterministic yaw
    if l0 >= l1:
        sx, sy = l0, l1
        axis = e0
    else:
        sx, sy = l1, l0
        axis = e1
    # UTM (+East, +North) -> UE (+East, -North): yaw = atan2(-dy, dx)
    yaw_ue = math.degrees(math.atan2(-axis[1], axis[0]))
    cx, cy = float(coords[:, 0].mean()), float(coords[:, 1].mean())
    pe, pn = pivot
    loc_cm = [round((cx - pe) * 100.0, 1), round(-(cy - pn) * 100.0, 1), round(z0 * 100.0, 1)]
    scale = [round(sx, 3), round(sy, 3), round(z1 - z0, 3)]
    fill_ratio = float(poly.area / obb.area)
    return loc_cm, round(yaw_ue, 2), scale, fill_ratio
