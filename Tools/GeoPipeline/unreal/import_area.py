# Runs INSIDE the Unreal Editor (via unreal/ue_remote.py). Imports and places one pipeline area into the
# currently open level from Saved/RioPipeline/<aoi>_manifest.json.
#
#   .venv/bin/python unreal/ue_remote.py unreal/import_area.py '{"aoi": "test_leblon_vidigal"}'
#
# Steps
#   1. Load (World Partition) and delete every actor tagged RioArea:<aoi>. Only generated actors carry the tag;
#      hand-made work is never touched. Loading first matters: unloaded actors are invisible to actor queries
#      and would otherwise survive as duplicates.
#   2. Re-import each mesh in place (replace_existing) under the manifest's asset_root, bind slots to the shared
#      /Game/Rio/Materials/Blockout materials, swap the importer's convex hulls for per-triangle collision.
#   3. Spawn one actor per manifest entry with label, tags, outliner folder and spatial-loading flag.
#   4. Save.
# `ARGS` and `unreal` are injected by ue_remote.py.
import json

MATERIALS = "/Game/Rio/Materials/Blockout/"
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())

aoi = ARGS["aoi"]
kinds_filter = set(ARGS["kinds"]) if ARGS.get("kinds") else None
with open(PROJECT + "Saved/RioPipeline/" + aoi + "_manifest.json") as f:
    m = json.load(f)
area_tag = m["tags"][1]
actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
mesh_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
actors_to_import = [e for e in m["actors"] if not kinds_filter or e["kind"] in kinds_filter]
labels = {e["label"] for e in actors_to_import}

# 1. clear previously generated actors (load candidates first)
WP = unreal.WorldPartitionBlueprintLibrary
candidates = [d.guid for d in WP.get_actor_descs() if str(d.label) in labels]  # empty for non-WP levels
if candidates:
    WP.load_actors(candidates)
old = [a for a in actor_sub.get_all_level_actors()
       if a.actor_has_tag(area_tag) and (not kinds_filter or any(a.actor_has_tag("RioKind:" + k) for k in kinds_filter))]
for a in old:
    actor_sub.destroy_actor(a)
print(f"cleared {len(old)} generated actors (kinds={sorted(kinds_filter) if kinds_filter else 'ALL'})")

# 2. import meshes (plus separate coarse collision meshes where exported)
tasks = []
for e in actors_to_import:
    t = unreal.AssetImportTask()
    t.filename = e["obj"]
    t.destination_path = m["asset_root"] + "/" + e["kind"]
    t.destination_name = e["asset"]
    t.automated = True
    t.replace_existing = True
    t.save = False
    tasks.append(t)
    if e.get("collision_obj") and e.get("collision_asset"):
        ct = unreal.AssetImportTask()
        ct.filename = e["collision_obj"]
        ct.destination_path = m["asset_root"] + "/" + e["kind"] + "Collision"
        ct.destination_name = e["collision_asset"]
        ct.automated = True
        ct.replace_existing = True
        ct.save = False
        tasks.append(ct)
asset_tools.import_asset_tasks(tasks)

meshes = {}
custom_col_count = 0
for e in actors_to_import:
    path = m["asset_root"] + "/" + e["kind"] + "/" + e["asset"]
    mesh = unreal.load_asset(path)
    if mesh is None:
        raise RuntimeError("import failed: " + path)
    # set_material per index; editing a copy of static_materials does not stick
    for i, slot in enumerate(mesh.static_materials):
        mat = unreal.load_asset(MATERIALS + str(slot.material_slot_name))
        if mat is None:  # e.g. beach slots before SM_BeachPalette.obj was imported once (see GeoPipeline README)
            raise RuntimeError("missing material " + MATERIALS + str(slot.material_slot_name) + " for " + path)
        mesh.set_material(i, mat)

    col_mesh = None
    if e.get("collision_asset"):
        cpath = m["asset_root"] + "/" + e["kind"] + "Collision/" + e["collision_asset"]
        col_mesh = unreal.load_asset(cpath)
        if col_mesh is None:
            raise RuntimeError("collision import failed: " + cpath)
        mesh_sub.remove_collisions(col_mesh)
        unreal.EditorAssetLibrary.save_loaded_asset(col_mesh)
        mesh.set_editor_property("complex_collision_mesh", col_mesh)
        custom_col_count += 1

    # Nanite on for rendering. When a separate coarse collision mesh is attached (D3 terrain), the Nanite fallback
    # no longer drives collision and can use a real low-detail mesh (25% tris) for non-Nanite Low-tier GPUs.
    # set_nanite_settings(..., apply_changes=True) rebuilds; set_editor_property alone does not.
    nanite = mesh_sub.get_nanite_settings(mesh)
    nanite.enabled = True
    nanite.generate_fallback = unreal.NaniteGenerateFallback.ENABLED
    nanite.fallback_target = unreal.NaniteFallbackTarget.PERCENT_TRIANGLES
    nanite.fallback_percent_triangles = 0.25 if col_mesh is not None else 1.0
    nanite.fallback_relative_error = 0.0
    nanite.keep_percent_triangles = 1.0
    nanite.trim_relative_error = 0.0
    mesh_sub.set_nanite_settings(mesh, nanite, True)
    mesh_sub.remove_collisions(mesh)
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag",
                             unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if e["collision"] == "complex_as_simple"
                             else unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    meshes[e["asset"]] = mesh
print(f"imported {len(meshes)} meshes ({custom_col_count} with separate complex collision)")

# 3. place
for e in actors_to_import:
    x, y, z = e["location_cm"]
    a = actor_sub.spawn_actor_from_object(meshes[e["asset"]], unreal.Vector(x, y, z))
    a.set_actor_label(e["label"])
    a.tags = [unreal.Name(t) for t in m["tags"] + ["RioKind:" + e["kind"]]]
    a.set_folder_path(m["outliner_root"] + "/" + e["kind"])
    # Sea plane and Skyline impostors stay always loaded; all tiled geometry streams via World Partition.
    always_loaded_actor = bool(e.get("always_loaded", False)) or e["asset"] == "SM_Sea" or e["kind"] == "Skyline"
    spatially_loaded = (not m["always_loaded"]) and (not always_loaded_actor)
    a.set_editor_property("is_spatially_loaded", spatially_loaded)
    if always_loaded_actor:
        try:
            a.set_editor_property("include_in_hlod", False)
        except Exception:
            pass
    if e.get("cast_shadow") is False and a.static_mesh_component:
        a.static_mesh_component.set_editor_property("cast_shadow", False)
print(f"placed {len(actors_to_import)} actors (always_loaded={m['always_loaded']})")

# 3b. Modular building kit HISM instances (D5)
want_kit = (not kinds_filter) or ("BuildingKit" in kinds_filter) or ("Buildings" in kinds_filter)
inst_file = m.get("building_instances")
if want_kit and inst_file:
    with open(inst_file) as f:
        inst_data = json.load(f)
    kit_root = inst_data["kit_root"]
    kit_specs = inst_data["kit"]

    # Clear old BuildingKit actors for this AOI
    kit_labels = {t["label"] for t in inst_data["tiles"]}
    kit_cands = [d.guid for d in WP.get_actor_descs() if str(d.label) in kit_labels]
    if kit_cands:
        WP.load_actors(kit_cands)
    old_kit = [a for a in actor_sub.get_all_level_actors()
               if a.actor_has_tag(area_tag) and a.actor_has_tag("RioKind:BuildingKit")]
    for a in old_kit:
        actor_sub.destroy_actor(a)
    print(f"cleared {len(old_kit)} old BuildingKit actors")

    # Import shared kit static meshes (with LOD1 + simple Box collision, Nanite OFF for HISM/DX11)
    kit_tasks = []
    for kname, spec in kit_specs.items():
        t = unreal.AssetImportTask()
        t.filename = spec["obj"]
        t.destination_path = kit_root
        t.destination_name = kname
        t.automated = True
        t.replace_existing = True
        t.save = False
        kit_tasks.append(t)
    asset_tools.import_asset_tasks(kit_tasks)

    kit_meshes = {}
    for kname, spec in kit_specs.items():
        kpath = kit_root + "/" + kname
        km = unreal.load_asset(kpath)
        if km is None:
            raise RuntimeError("kit import failed: " + kpath)
        mat0 = unreal.load_asset(MATERIALS + spec["default_material"])
        if mat0:
            km.set_material(0, mat0)
        # Import LOD1 box if provided
        if spec.get("lod1_obj"):
            mesh_sub.import_lod(km, 1, spec["lod1_obj"])
            mesh_sub.set_lod_screen_sizes(km, [1.0, 0.14])
        # Nanite OFF on modular kit: tiny 10-44 tri meshes use HISM instancing + LODs + DX11 natively
        nanite = mesh_sub.get_nanite_settings(km)
        nanite.enabled = False
        mesh_sub.set_nanite_settings(km, nanite, True)
        # Simple Box collision (never per-triangle) on structural bodies; none on roof extras
        mesh_sub.remove_collisions(km)
        body = km.get_editor_property("body_setup")
        if spec.get("collision") == "box":
            shape_enum = getattr(unreal, "ScriptCollisionShapeType", unreal.ScriptingCollisionShapeType)
            mesh_sub.add_simple_collisions(km, shape_enum.BOX)
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        unreal.EditorAssetLibrary.save_loaded_asset(km)
        kit_meshes[kname] = km
    print(f"imported {len(kit_meshes)} modular building kit meshes")

    # Spawn 1 spatially loaded Actor per tile with HISM components per (kit, material)
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hism_cls = unreal.HierarchicalInstancedStaticMeshComponent
    total_hism_comps = 0
    total_hism_insts = 0
    for td in inst_data["tiles"]:
        tx, ty, tz = td["location_cm"]
        actor = actor_sub.spawn_actor_from_class(unreal.Actor, unreal.Vector(tx, ty, tz))
        actor.set_actor_label(td["label"])
        actor.tags = [unreal.Name(t) for t in m["tags"] + ["RioKind:BuildingKit"]]
        actor.set_folder_path(m["outliner_root"] + "/BuildingKit")
        actor.set_editor_property("is_spatially_loaded", not m["always_loaded"])

        handles = sds.k2_gather_subobject_data_for_instance(actor)
        root_handle = handles[0]
        # Add a SceneComponent root first so HISM components attach cleanly
        root_params = unreal.AddNewSubobjectParams()
        root_params.parent_handle = root_handle
        root_params.new_class = unreal.SceneComponent
        scene_handle, _ = sds.add_new_subobject(root_params)

        for grp in td["groups"]:
            kname = grp["kit"]
            mname = grp["material"]
            spec = kit_specs[kname]
            km = kit_meshes[kname]
            mat = unreal.load_asset(MATERIALS + mname)

            params = unreal.AddNewSubobjectParams()
            params.parent_handle = scene_handle
            params.new_class = hism_cls
            comp_handle, _ = sds.add_new_subobject(params)
            comp_data = sds.k2_find_subobject_data_from_handle(comp_handle)
            lib = unreal.SubobjectDataBlueprintFunctionLibrary
            hism = lib.get_associated_object(comp_data) if hasattr(lib, "get_associated_object") else lib.get_object(comp_data)
            if hism is None:
                continue
            hism.set_static_mesh(km)
            if mat:
                hism.set_material(0, mat)
            hism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
            hism.set_cast_shadow(bool(spec.get("cast_shadow", True)))
            if spec.get("collision") == "none":
                hism.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            else:
                hism.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
            c_start = float(spec.get("cull_start_m", 0.0)) * 100.0
            c_end = float(spec.get("cull_end_m", 0.0)) * 100.0
            if c_end > 0.0:
                hism.set_cull_distances(int(c_start), int(c_end))
            transforms = [
                unreal.Transform(
                    location=unreal.Vector(it[0], it[1], it[2]),
                    rotation=unreal.Rotator(pitch=0.0, yaw=it[3], roll=0.0),
                    scale=unreal.Vector(it[4], it[5], it[6]),
                )
                for it in grp["instances"]
            ]
            hism.add_instances(transforms, False, False)
            total_hism_comps += 1
            total_hism_insts += len(transforms)
    print(f"placed {len(inst_data['tiles'])} BuildingKit actors ({total_hism_comps} HISM comps, {total_hism_insts:,} instances)")

# 4. save level + external actor packages
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
print("saved")
