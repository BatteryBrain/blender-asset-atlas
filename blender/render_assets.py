"""Render standardized, isolated 1024px preview evidence.

Request JSON has an items array. Each object/collection item needs source_path,
internal_datablock_type, internal_datablock_name, atlas_asset_id, and asset_display_name.
Run:
  blender --background --factory-startup --python blender/render_assets.py -- request.json output_dir result.json
"""
import json
import math
import os
import re
import sys
import time
import traceback
from pathlib import Path
import bpy
from mathutils import Vector

RESOLUTION = 1024
FILL_FRACTION = 0.82
WORLD_COLOR = (0.55, 0.55, 0.55, 1.0)

def safe_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")[:100] or "asset"

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        if collection.users == 0:
            bpy.data.collections.remove(collection)

def setup_scene():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = RESOLUTION
    scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.view_settings.look = "Medium High Contrast"
    scene.world.color = WORLD_COLOR
    bpy.ops.object.light_add(type="SUN", location=(4, -4, 6))
    bpy.context.object.data.energy = 2.0
    bpy.context.object.rotation_euler = (math.radians(28), 0, math.radians(38))
    bpy.ops.object.light_add(type="SUN", location=(-4, 2, 3))
    bpy.context.object.data.energy = 0.65
    bpy.context.object.rotation_euler = (math.radians(55), 0, math.radians(-115))

def load_target(item):
    kind, name, source_path = item["internal_datablock_type"], item["internal_datablock_name"], item["source_path"]
    with bpy.data.libraries.load(source_path, link=False) as (_source, destination):
        if kind == "objects":
            destination.objects = [name]
        elif kind == "collections":
            destination.collections = [name]
        elif kind == "materials":
            destination.materials = [name]
        else:
            raise ValueError(f"unsupported datablock type: {kind}")
    if kind == "objects":
        target = bpy.data.objects.get(name)
        if target is None:
            raise ValueError(f"object not appended: {name}")
        bpy.context.scene.collection.objects.link(target)
        return [target]
    if kind == "collections":
        collection = bpy.data.collections.get(name)
        if collection is None:
            raise ValueError(f"collection not appended: {name}")
        bpy.context.scene.collection.children.link(collection)
        return [obj for obj in collection.all_objects if obj.type in {"MESH", "CURVE", "SURFACE", "FONT"}]
    material = bpy.data.materials.get(name)
    if material is None:
        raise ValueError(f"material not appended: {name}")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1)
    sphere = bpy.context.object
    sphere.data.materials.append(material)
    return [sphere]

def bounds(objects):
    dependency_graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in objects:
        evaluated = obj.evaluated_get(dependency_graph)
        if evaluated.type not in {"MESH", "CURVE", "SURFACE", "FONT"}:
            continue
        try:
            mesh = evaluated.to_mesh()
            points.extend(evaluated.matrix_world @ vertex.co for vertex in mesh.vertices)
            evaluated.to_mesh_clear()
        except RuntimeError:
            points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    if not points:
        raise ValueError("no renderable geometry")
    minimum = Vector((min(point.x for point in points), min(point.y for point in points), min(point.z for point in points)))
    maximum = Vector((max(point.x for point in points), max(point.y for point in points), max(point.z for point in points)))
    return minimum, maximum

def frame_camera(minimum, maximum):
    center = (minimum + maximum) / 2
    radius = max((maximum - minimum).length / 2, 0.25)
    distance = radius / math.sin(math.radians(40) / 2) / FILL_FRACTION
    camera_location = center + Vector((distance * 0.8, -distance * 0.8, distance * 0.52))
    bpy.ops.object.camera_add(location=camera_location)
    camera = bpy.context.object
    camera.data.lens = 50
    camera.rotation_euler = (center - camera_location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = camera
    return round(distance, 3)

def missing_textures():
    missing = []
    for image in bpy.data.images:
        if image.source == "FILE" and not image.packed_file and image.filepath:
            candidate = bpy.path.abspath(image.filepath)
            if not os.path.exists(candidate):
                missing.append(image.filepath)
    return sorted(set(missing))

def render_item(item, output_dir):
    clear_scene()
    setup_scene()
    minimum, maximum = bounds(load_target(item))
    distance = frame_camera(minimum, maximum)
    filename = f"{item['atlas_asset_id']}_{safe_name(item['asset_display_name'])}.png"
    bpy.context.scene.render.filepath = str(Path(output_dir) / filename)
    bpy.ops.render.render(write_still=True)
    return filename, distance

def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    request_path, output_dir, result_path = args
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    request = json.loads(Path(request_path).read_text(encoding="utf-8-sig"))
    result = {"tool": "render_assets", "blender_version": bpy.app.version_string,
              "resolution": [RESOLUTION, RESOLUTION], "source_files_written": False,
              "blend_file_saved": False, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "records": []}
    for item in request["items"]:
        record = {key: item.get(key) for key in ("atlas_asset_id", "asset_display_name", "asset_kind", "logical_source_id")}
        started = time.time()
        try:
            filename, distance = render_item(item, output_dir)
            record.update(result="SUCCESS", output_file=filename, preview_method="EEVEE_EVALUATED_FULL_COLOR",
                          failure_reason=None, warnings=[], missing_textures=missing_textures(), camera_distance=distance)
        except Exception:
            record.update(result="FAILED", output_file=None, preview_method=item.get("planned_preview_method"),
                          failure_reason=traceback.format_exc(limit=4), warnings=[], missing_textures=[])
        record["render_seconds"] = round(time.time() - started, 2)
        result["records"].append(record)
        print("RENDER", record["asset_display_name"], record["result"], flush=True)
    result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    Path(result_path).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()

