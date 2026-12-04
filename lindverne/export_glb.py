"""Exporta lindverne.blend a GLB en Y-up nativo (export_yup=True).
Asi three.js recibe el modelo ya orientado y las bind matrices del skinning
son correctas: el visor no tiene que rotar nada.

Uso:  blender-python export_glb.py -- [ruta_salida]
Por defecto escribe viewer/lindverne.glb.
"""
import bpy
import sys

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
salida = argv[0] if argv else '/home/user/blender/lindverne/viewer/lindverne.glb'

bpy.ops.wm.open_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
bpy.ops.export_scene.gltf(
    filepath=salida,
    export_format='GLB',
    export_apply=False,
    export_yup=True,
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
print('GLB exportado ->', salida)
