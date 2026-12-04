# Lindverne Sunbringer — en Blender (bpy 5.0)

Reconstrucción paramétrica del personaje de ZZZ hecha **directamente con el motor de
Blender** (no con un motor externo). Todo el geometría se genera por código con `bpy`;
el `.blend` es el resultado de ejecutar `build.py`.

> Nota de procedencia: no se encontraron en Drive ni en el repo los archivos de Forma.
> La **referencia usada es el diseño canónico** de Lindverne Sunbringer (Zenless Zone
> Zero, HoYoverse): pelo largo plateado medio recogido en coletas altas, heterocromía
> (ojo izquierdo dorado, derecho azul), cuernos negros con brillo rojo, vestido
> blindado azul-negro con corsé y abertura de diamante, mangas separadas azules,
> guantes negros, garter, botas con lazos-alas y puntera dorada, cuello de piel y
> adornos sakura. Se verificó con el modelo real del juego (skowt.cc, 1.68 m) y con
> modelos FBX de ZZZ (Anbi: 17.848 caras de cuerpo, 136 huesos, UV0+UV2).
>
> Limitación honesta: el visor de skowt.cc **bloquea el acceso automatizado** a los
> archivos del modelo original (HTTP 409 `gate:reload`; el visor oficial también
> falla con `unwrap`), y GitHub no aloja el FBX de Lindverne. Así que la réplica es
> **paramétrica a partir del diseño**, no una extracción del asset original.

---

## 1. Qué hay aquí

| Archivo | Descripción |
|---|---|
| `build.py` | Generador paramétrico completo (cuerpo, cara, pelo, ropa, rig, blendshapes, cloth, partículas, materiales, luces y renders). |
| `build_v1.py` | Versión anterior (interpretación genérica con chaqueta y falda), como punto de comparación. |
| `lindverne.blend` | Escena final: 56 objetos, rig de 20 huesos y 52 blendshapes. |
| `preview_*.png` | Vistas de arcilla (frontal, lateral, 3/4) para validar geometría. |
| `look_*.png` | Vistas finales con materiales (frontal, lateral, 3/4, cara, espalda). |
| `check.py` | Informe numérico: vértices/caras, aristas no manífolas, anchos por altura, simetría. |
| `analyze.py` | Estadísticas del `.blend` + análisis de los renders. |
| `ascii_view.py` | Mapa ASCII por ray-casting (front/side): permite "ver" la distribución de piezas sin abrir Blender. |
| `render_views.py` | Re-renderiza las 5 vistas finales del `.blend` con las cámaras correctas. |
| `beauty.py` | Renders de presentación con iluminación de estudio (4 vistas, 1000×1300). |
| `export_glb.py` | Exporta el `.blend` a un GLB en Y-up nativo (`export_yup=True`); acepta ruta de salida. |
| `suits.py` | Genera las 4 variantes de ropa interior (GLB + renders). |
| `run.sh` | Regenera el `.blend` y los renders. |

### Visor 3D en el navegador (`viewer/`)

Visor autocontenido con three.js (sin `npm install`, sin build): sirve la carpeta y listo.

| Archivo | Descripción |
|---|---|
| `viewer/index.html` | Interfaz: import map, HUD con vistas, barra de modos. |
| `viewer/main.js` | Escena three.js: `GLTFLoader` + `OrbitControls`, 3 luces, suelo con sombras, auto-encuadre, 5 vistas (frontal/lateral/3-4/cara/espalda), modos Material/Arcilla/Normales, alambre y auto-rotación. |
| `viewer/lindverne.glb` | Modelo exportado (1,3 MB): 51 mallas, 19 materiales, 1 skin, 52 morph targets. |
| `viewer/suit_{negro,blanco,azul,rojo}.glb` | Variantes de ropa interior (mismo modelo, distinto material `Bodysuit*`). |
| `viewer/suits.html` | Comparador de las 4 variantes: `?glb=suit_azul.glb` cambia de modelo. |
| `viewer/vendor/` | three.js 0.187.0 copiado a mano (`three.module.js`, `three.core.js`, `GLTFLoader`, `OrbitControls`, utilidades). |
| `viewer/check_glb.mjs` | Validación sin navegador: `node check_glb.mjs [archivo.glb]` → 0 NaN, pesos de skin normalizados, índices en rango, bbox global. |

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
.venv/bin/python lindverne/build.py -- 3 fast suit=azul   # sin renders, ropa interior azul
```

`fast` omite los renders; `suit=negro|blanco|azul|rojo` elige la ropa interior.

### Ropa interior: 4 variantes

`Bodysuit` es un leotardo técnico (torso + cadera + botas de muslo) que asoma por
**dos sitios**: la abertura de diamante del corsé y la apertura frontal de la
falda. `suits.py` genera las cuatro variantes como GLB independientes y tres
renders de cada una (3/4, frontal y primer plano del torso con la ropa exterior
oculta):

```bash
python suits.py                 # negro, blanco, azul, rojo
python suits.py blanco rojo     # solo dos
```

| Variante | Material | Color base |
|---|---|---|
| `negro` | `BodysuitNegro` | rgb(0.03, 0.03, 0.045) |
| `blanco` | `BodysuitBlanco` | rgb(0.90, 0.90, 0.92) |
| `azul` | `BodysuitAzul` | rgb(0.10, 0.16, 0.42) |
| `rojo` | `BodysuitRojo` | rgb(0.55, 0.06, 0.10) |

Renderizados: `suit_<nombre>_{34,front,inner}.png`. Para verlos en el visor,
`viewer/suits.html` (pestañas por variante) o `index.html?glb=suit_azul.glb`.

### Piezas del modelo

| Grupo | Piezas |
|---|---|
| Cuerpo | `Body` (torso, busto, brazos, piernas, manos de 5 dedos) |
| Cabeza | `Skull`, `FacePlate`, `Eyes` (heterocroma: iris dorado + azul), `Brows`, `Nose`, `Mouth`, `Blush` |
| Pelo | `HairCap` + `HairStrands` (masa larga, 2 coletas altas, flequillo, ahoge) + partículas |
| Cuernos | `Horns` (ornamento negro con anillos) + `HornTips` (punta emisiva roja) |
| Ropa | `Corset` + `CorsetPanel_L/R` + `DiamondCutout` + `Seam_L/R`, `Gown_FrontL/FrontR/Back/SideL/SideR` + `Belt`, `Cape`, `Sleeve_L/R` + `SleeveTrim`, `Glove_L/R` + `GloveTrim`, `ThighGarter`, `Boot_L/R` + `ToeCap` + `Heel` + `WingBow` + `BootTrim`, `FurCollar`, `Sakura_L/R`, `Crystal`, `Bodysuit` (leotardo con botas de muslo) |
| Rig | `Rig` (20 huesos) · 52 blendshapes ARKit · cloth sim en falda, mangas, capa y cuello |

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
3. **Pelo por mechones**: casquillo (`HairCap`, abierto por delante, no baja de
   z=1.60 para no tapar cejas ni ojos) + **7 mechones traseros con onda en S**,
   2 mechones que enmarcan el rostro, **2 coletas altas**, flequillo de 11 puntas
   y ahoge. El pelo solo cae por la espalda: la version anterior lo hacia tambien
   por delante y el pecho quedaba tapado por una masa (el "sin forma" del primer
   visor). Ancho de `HairStrands`: 0.178 m (antes 0.261).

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
