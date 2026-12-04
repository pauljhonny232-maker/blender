# Lindverne Sunbringer — en Blender (bpy 5.0)

Reconstrucción paramétrica del personaje de ZZZ hecha **directamente con el motor de
Blender** (no con un motor externo). Todo el geometría se genera por código con `bpy`;
el `.blend` es el resultado de ejecutar `build.py`.

> Nota de procedencia: no se encontraron en Drive ni en el repo los archivos de Forma
> ni la ilustración de referencia. Se reconstruyó el personaje a partir del brief
> (medidas, decisiones de modelado y plan de 7 pasos). Si subes la ilustración o el
> `.blend`/código de Forma, se puede ajustar el diseño para clavar la fidelidad.

---

## 1. Qué hay aquí

| Archivo | Descripción |
|---|---|
| `build.py` | Generador paramétrico completo (cuerpo, cara, pelo, ropa, rig, blendshapes, cloth, partículas, materiales, luces y renders). |
| `lindverne.blend` | Escena final: 28 objetos, rig y 52 blendshapes. |
| `preview_*.png` | Vistas de arcilla (frontal, lateral, 3/4) para validar geometría. |
| `look_*.png` | Vistas finales con materiales (frontal, lateral, 3/4, cara, espalda). |
| `check.py` | Informe numérico: vértices/caras, aristas no manífolas, anchos por altura, simetría. |
| `analyze.py` | Estadísticas del `.blend` + análisis de los renders. |
| `ascii_view.py` | Mapa ASCII por ray-casting (front/side): permite "ver" la distribución de piezas sin abrir Blender. |
| `render_views.py` | Re-renderiza las 5 vistas finales del `.blend` con las cámaras correctas. |
| `export_glb.py` | Exporta el `.blend` a `viewer/lindverne.glb` en Y-up nativo (`export_yup=True`). |
| `run.sh` | Regenera el `.blend` y los renders. |

### Visor 3D en el navegador (`viewer/`)

Visor autocontenido con three.js (sin `npm install`, sin build): sirve la carpeta y listo.

| Archivo | Descripción |
|---|---|
| `viewer/index.html` | Interfaz: import map, HUD con vistas, barra de modos. |
| `viewer/main.js` | Escena three.js: `GLTFLoader` + `OrbitControls`, 3 luces, suelo con sombras, auto-encuadre, 5 vistas (frontal/lateral/3-4/cara/espalda), modos Material/Arcilla/Normales, alambre y auto-rotación. |
| `viewer/lindverne.glb` | Modelo exportado (749 KB): 24 mallas, 13 materiales, 1 skin, 52 morph targets. |
| `viewer/vendor/` | three.js 0.187.0 copiado a mano (`three.module.js`, `three.core.js`, `GLTFLoader`, `OrbitControls`, utilidades). |
| `viewer/check_glb.mjs` | Validación sin navegador: `node check_glb.mjs` → 0 NaN, pesos de skin normalizados, índices en rango, bbox global. |

Arranque:

```bash
cd viewer && python3 -m http.server 8000 --bind 0.0.0.0
# abrir http://localhost:8000
```

## 2. Requisitos y arranque

El sandbox no tenía binario de Blender ni librerías X/GL. Se instaló el motor como
módulo de Python y se generaron stubs mínimos para las 7 librerías que faltaban:

```bash
python3 -m venv .venv
.venv/bin/pip install bpy numpy pillow          # bpy 5.0.1
# stubs de libXrender/libXfixes/libXi/libxkbcommon/libSM/libICE/libGL
python3 xlibs/gen.py
.venv/bin/python lindverne/build.py -- 3        # reconstruye todo + renders
```

`run.sh` hace exactamente eso. El argumento `fast` (`build.py -- 3 fast`) omite los
renders para iterar rápido.

## 3. Medidas (del brief → modelo)

El personaje mira a **-Y** y el origen está en la base de los pies.

| Hito | Brief | Modelo |
|---|---|---|
| Altura total | 1.79 m | 1.752 coronilla + pelo/cuernos (1.94 con ahoge) |
| Coronilla | 1.752 | 1.752 |
| Barbilla | 1.478 | 1.478 |
| Ojos | 1.552 · IPD 0.0745 | 1.552 · IPD 0.0745 |
| Hombro | 1.395 | 1.395 |
| Busto | 1.24 | 1.24 |
| Cintura | 1.02 | 1.02 |
| Puntas de cuerno | ~1.90 | 1.915 |
| Ancho de cara | 0.142 | 0.142 (cráneo 0.142) |
| Ojo | 0.051 × 0.033 | 0.051 × 0.033 |

Todos los hitos se comprobaron por ray-casting y por los límites de los objetos.

## 4. Decisiones de modelado que definen el resultado

1. **Cráneo con placa facial plana** (superelipse `m=3.2`, en `y=-0.080`) donde se
   apoyan los ojos. Se evitó el error de "canicas flotantes" de la versión anterior:
   los ojos ya no son esferas sobre una cara elíptica.
2. **Ojos por capas planas extruidas** (de atrás hacia delante): blanco, iris, pupila,
   dos brillos, pestaña con flick, ceja, boca, colmillo y rubor. Todo son discos en el
   plano XZ ligeramente por delante de la placa, que es lo que los hace leerse anime.
3. **Pelo por mechones**: masa interior (`HairCap`) + **9 mechones con onda en S**
   (`sin(t·π·1.6)`), flequillo de 9 puntas y ahoge. El ancho de `sweep` se trató como
   **radio** (el error que convertía el pelo en cortina).

## 5. Estructura del modelo

```
Body (torso + brazos + piernas + pies + manos, una sola malla)
Skull · FacePlate · Eyes · Brows · Nose · Mouth · Blush
HairCap · HairStrands · Horns
Top · Skirt · Jacket_Back/FrontL/FrontR/Sleeve_L/Sleeve_R · Collar
Sock_L/R · Boot_L/R · Choker
Rig (20 huesos)
```

- **10.018 caras** y **11.184 vértices**, **0 aristas no manífolas** (todo cerrado).
- Rig: `Root → Spine1 → Spine2 → Chest → Neck → Head`, clavículas/brazos/manos y
  piernas/pies. Skinning por pesos automáticos; cara y pelo pesados 100% a `Head`.
  Huesos en modo **XYZ** para animar con Euler.
- **52 blendshapes ARKit** (`Eyes`, `Brows`, `Mouth`, `Skull`, `Nose`): blink, wide,
  squint, look*, brow*, jaw*, mouth* (smile/frown/pucker/funnel/roll/shrug/…),
  cheek*, noseSneer*, tongueOut. Todas con valor 0 en reposo.
- **Cloth sim** en Skirt, Jacket, Collar y Top; `Body` como Collision.
- **Partículas de pelo** (250 + hijos interpolados) en `HairCap`, restringidas al
  grupo de vértices `Scalp`.
- **Materiales Cycles** (Principled): piel, pelo, cuernos, 4 materiales de ojo, ropa.
  Iluminación a 3 puntas + world; render Cycles CPU con denoising.

## 6. Plan de 7 pasos — estado

| Paso | Estado |
|---|---|
| 1. Cara | ✅ placa facial, ojos por capas, cejas, boca, colmillo, rubor, nariz |
| 2. Pelo | ✅ masa + 9 mechones en S + flequillo + ahoge |
| 3. Cuerpo continuo | ✅ torso/brazos/piernas/pies/manos unidos |
| 4. Manos | ✅ palma + 4 dedos + pulgar |
| 5. Ropa | ✅ top, falda plisada, chaqueta abierta, cuello, calcetines, botas, gargantilla |
| 6. Look | ✅ materiales, luces, cámara, renders |
| 7. Rig + blendshapes + cloth + partículas | ✅ |

## 7. Diferencias respecto al brief (asumidas)

- **Densidad**: el brief de Forma habla de 36.581 caras; esta versión es más ligera
  (10.018) para renderizar rápido en CPU. Se puede subir resolución de anillos/mechones.
- **Ropa**: se ha interpretado un uniforme urbano ZZZ (chaqueta clara abierta, top
  oscuro, falda plisada, calcetines altos, botas). Sin ilustración de referencia.
- **Blendshapes**: son deformaciones procedurales por regiones, no esculpidas a mano.
  Son funcionales para el rig, no un match exacto de ARKit.
- **Cloth**: está configurado, sin hornear (para no disparar la simulación al abrir).

## 8. Próximos pasos sugeridos

1. Subir la ilustración de referencia para ajustar color de pelo/ojos y silueta de ropa.
2. Añadir pestañas inferiores, lengua y dientes si se quiere más detalle de boca.
3. Hornear el cloth de la falda y chaqueta.
4. Subir resolución (más segmentos en torso y mechones) si se quiere acercar a 36 k caras.
5. Pose inicial (A-pose/T-pose) y una vista de turno de 360°.
