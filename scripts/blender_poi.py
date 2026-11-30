"""blender -b -P scripts/blender_poi.py -- OUTPUT_DIRECTORY [SOURCE.blend]"""

import json
import math
import sys
from pathlib import Path
import bpy

args = sys.argv[sys.argv.index("--") + 1 :]
target = Path(args[0]).resolve()
target.mkdir(parents=True, exist_ok=True)
if len(args) > 1:
    bpy.ops.wm.open_mainfile(filepath=str(Path(args[1]).resolve()))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def material(name, rgb):
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*rgb, 1)
        return m

    wood = material("Warm larch", (0.37, 0.20, 0.085))
    green = material("Forest enamel", (0.08, 0.18, 0.17))
    brass = material("Window light", (0.98, 0.73, 0.36))
    stone = material("Stone plinth", (0.42, 0.44, 0.42))

    def box(name, xyz, dimensions, mat, angle=0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
        obj = bpy.context.object
        obj.name = name
        obj.dimensions = dimensions
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.rotation_euler.y = angle
        obj.data.materials.append(mat)
        return obj

    box("Foundation", (0, 0, 0.25), (9, 6.4, 0.5), stone)
    box("Timber walls", (0, 0, 2.35), (8.5, 6, 3.7), wood)
    for s in (-1, 1):
        box("Pitched roof", (s * 2.22, 0, 5.12), (5.05, 7, 0.28), green, s * 0.44)
    box("Chimney", (2.5, 1.2, 5.65), (0.68, 0.64, 2.2), stone)
    box("Door", (0, -3.04, 1.5), (1.32, 0.15, 2.2), green)
    for x in (-2.7, 2.7):
        box("Window frame", (x, -3.04, 2.55), (1.7, 0.2, 1.5), green)
        for pane in (-0.36, 0.36):
            box("Glazed pane", (x + pane, -3.18, 2.55), (0.56, 0.07, 1.18), brass)
    for x in (-4, 4):
        box("Porch post", (x, -4.45, 1.85), (0.23, 0.23, 3.7), wood)
    box("Porch roof", (0, -3.85, 3.74), (9, 2, 0.21), green)
    box("Porch deck", (0, -3.9, 0.23), (9, 2, 0.44), stone)

bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
vertices = []
colors = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH" or obj.hide_render:
        continue
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh()
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        mat = (
            mesh.materials[tri.material_index]
            if len(mesh.materials) > tri.material_index
            else None
        )
        rgb = mat.diffuse_color[:3] if mat else (0.66, 0.63, 0.55)
        for i in tri.vertices:
            v = ev.matrix_world @ mesh.vertices[i].co
            vertices.append([round(k, 4) for k in v])
            colors.append([round(min(1, max(0, k)) * 255) for k in rgb])
    ev.to_mesh_clear()
if not vertices:
    raise ValueError("The source scene contains no visible meshes.")
(target / "model.json").write_text(
    json.dumps(dict(vertices=vertices, colors=colors), separators=(",", ":"))
)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target / "landmark.blend"))
bpy.ops.export_scene.gltf(
    filepath=str(target / "landmark.glb"),
    export_format="GLB",
    export_cameras=False,
    export_lights=False,
)
