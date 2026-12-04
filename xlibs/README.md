# xlibs — stubs X/GL para bpy en el sandbox

`bpy` (Blender como módulo de Python) enlaza contra 7 librerías de sistema que no
están en este sandbox y `apt` está bloqueado:

```
libXrender.so.1  libXfixes.so.3  libXi.so.6  libxkbcommon.so.0
libSM.so.6       libICE.so.6     libGL.so.1
```

`gen.py` genera stubs con los símbolos que `bpy/__init__.so` y `bpy/lib/libusd_ms.so`
realmente referencian ( extraídos con `ldd -r` ), con el `SONAME` correcto y, en el
caso de `libxkbcommon`, la versión `V_0.5.0`. Blender en modo `_b_`/Cycles CPU no
invoca esas funciones, así que bastan para construir escenas y renderizar por CPU.

No sirven para EEVEE ni para abrir la UI (eso necesita las librerías reales).

Regenerar:

```bash
python3 xlibs/gen.py
export LD_LIBRARY_PATH=/home/user/blender/xlibs
```
