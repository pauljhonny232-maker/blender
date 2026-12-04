"""Exporta lindverne.blend a GLB con orientacion Y-up nativa (sin export_yup).
El exporter de Blender con export_yup=False ya entrega el scene graph en Y-up,
asi las bind matrices del skinning son correctas y three.js no necesita rotar."""
import bpy

bpy.ops.wm.open_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
bpy.ops.export_scene.gltf(
    filepath='/home/user/blender/lindverne/viewer/lindverne.glb',
    export_format='GLB',
    export_apply=False,
    export_yup=False,
    export_materials='EXPORT',
    export_morph=True,
    export_morph_normal=False,
    export_morph_tangent=False,
    export_skins=True,
    export_animations=False,
    export_cameras=False,
    export_lights=False,
    export_normals=True,
    export_texcoords=True,
)
print('GLB exportado')
