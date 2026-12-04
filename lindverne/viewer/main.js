import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const app = document.getElementById('app');
const statsEl = document.getElementById('stats');
const loadEl = document.getElementById('load');
const errEl = document.getElementById('err');

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.25;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
app.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = null; // el fondo lo pinta el CSS (gradiente de estudio)

const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.01, 100);
camera.position.set(2.2, 1.7, 3.2);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.autoRotate = true;
controls.autoRotateSpeed = 1.0;
controls.minDistance = 0.4;
controls.maxDistance = 12;

// --- entorno (PMREM) para que los materiales PBR tengan reflexiones ---
{
  const env = new THREE.Scene();
  env.background = new THREE.Color(0x1a2030);
  const mk = (color, intensity, w, h, pos, rot) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
    );
    m.material.color.multiplyScalar(intensity);
    m.position.set(...pos);
    m.rotation.set(...rot);
    env.add(m);
  };
  // ventana principal grande y suave (frontal-izquierda, alta)
  mk(0xffffff, 5.0, 6, 5, [-3, 4, 4], [Math.PI / 3, -Math.PI / 4, 0]);
  // relleno frío a la derecha
  mk(0x9fc4ff, 1.6, 5, 4, [4, 2, 3], [Math.PI / 2.4, Math.PI / 3, 0]);
  // contra-luz cálida detrás
  mk(0xffd9a8, 2.2, 5, 3, [0, 3, -5], [Math.PI / 2.2, Math.PI, 0]);
  // suelo oscuro
  mk(0x222831, 1.0, 12, 12, [0, -2, 0], [Math.PI / 2, 0, 0]);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(env, 0.06).texture;
  pmrem.dispose();
}

// --- luces ---
scene.add(new THREE.HemisphereLight(0xcfe0ff, 0x332b22, 0.55));
const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.position.set(2.5, 4.0, 3.0);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.near = 0.5;
key.shadow.camera.far = 20;
key.shadow.camera.left = -3; key.shadow.camera.right = 3;
key.shadow.camera.top = 4; key.shadow.camera.bottom = -1;
key.shadow.bias = -0.0004;
key.shadow.normalBias = 0.02;
key.shadow.camera.updateProjectionMatrix();
scene.add(key);
const fill = new THREE.DirectionalLight(0x9db8ff, 0.55);
fill.position.set(-3, 2, 2);
scene.add(fill);
const rim = new THREE.DirectionalLight(0xffd9a0, 1.5);
rim.position.set(0, 3, -3);
scene.add(rim);

// --- suelo ---
const grid = new THREE.GridHelper(6, 60, 0x2b3547, 0x1a2230);
grid.position.y = 0;
scene.add(grid);
const ground = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 20),
  new THREE.ShadowMaterial({ opacity: 0.35 })
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.001;
ground.receiveShadow = true;
scene.add(ground);

// --- estado de materiales ---
const mats = { mode: 'material' };
let modelCenter = new THREE.Vector3(0, 0.97, 0);
let model = null;
const originals = [];
const clayMat = new THREE.MeshStandardMaterial({ color: 0xb9b2a8, roughness: 0.55, metalness: 0.0 });
const normalMat = new THREE.MeshNormalMaterial({ flatShading: false });

function applyMaterialMode(mode) {
  mats.mode = mode;
  if (!model) return;
  model.traverse((o) => {
    if (!o.isMesh) return;
    if (mode === 'clay') {
      o.material = clayMat;
    } else if (mode === 'normal') {
      o.material = normalMat;
    } else {
      const orig = originals.find((r) => r.mesh === o);
      if (orig) o.material = orig.material;
    }
  });
}

// --- carga ---
// ?glb=suit_azul.glb permite cargar una variante concreta
const MODEL = new URLSearchParams(location.search).get('glb') || './lindverne.glb';
const loader = new GLTFLoader();
loader.load(
  './' + MODEL.replace(/^\.?\//, ''),
  (gltf) => {
    model = gltf.scene; // el GLB se exporta en Y-up nativo (export_yup=True)
    model.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.material) {
          o.material.side = THREE.DoubleSide;
          o.material.envMapIntensity = 0.6;
        }
        originals.push({ mesh: o, material: o.material });
      }
    });
    scene.add(model);

    // encuadre automático
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    modelCenter = center.clone();
    const size = box.getSize(new THREE.Vector3());
    const radius = Math.max(size.x, size.y, size.z) * 0.5;
    const dist = radius / Math.tan(THREE.MathUtils.degToRad(camera.fov * 0.5)) * 1.25;
    controls.target.copy(center);
    camera.position.copy(center).add(new THREE.Vector3(dist * 0.55, dist * 0.25, dist * 0.95));
    controls.update();
    camera.near = dist / 100; camera.far = dist * 20;
    camera.updateProjectionMatrix();

    const tris = originals.reduce((a, r) => a + (r.mesh.geometry.index ? r.mesh.geometry.index.count / 3 : r.mesh.geometry.attributes.position.count / 3), 0);
    statsEl.textContent = `1.79 m · ${originals.length} mallas · ${Math.round(tris).toLocaleString('es')} tris`;
    loadEl.style.display = 'none';
  },
  undefined,
  (e) => {
    console.error(e);
    errEl.textContent = 'No se pudo cargar ' + MODEL + ': ' + (e.message || e);
    loadEl.querySelector('.spin').style.display = 'none';
  }
);

// --- vistas ---
// vistas calculadas desde el centro del modelo (en Y-up)
const VIEWS = {
  front: { dir: [0, 0, 1], d: 3.4, tgt: 0.98 },
  side: { dir: [1, 0, 0], d: 3.4, tgt: 0.98 },
  threequarter: { dir: [0.6, 0.22, 1], d: 3.2, tgt: 0.95 },
  face: { dir: [0.35, 0.06, 1], d: 0.32, tgt: 1.69, face: true },
  back: { dir: [0, 0.1, -1], d: 3.4, tgt: 0.98 },
};

function setView(name) {
  const v = VIEWS[name];
  if (!v) return;
  // la cara tiene su propio centro; el resto usa el centro del modelo
  const base = v.face ? new THREE.Vector3(0, 1.693, 0) : modelCenter.clone();
  const dir = new THREE.Vector3(v.dir[0], v.dir[1], v.dir[2]).normalize();
  camera.position.copy(base).addScaledVector(dir, v.d);
  controls.target.set(base.x, v.tgt, base.z);
  controls.autoRotate = false;
  document.getElementById('rot').classList.remove('on');
  controls.update();
}

document.querySelectorAll('#views button').forEach((b) => {
  b.addEventListener('click', () => setView(b.dataset.view));
});

// --- barra inferior ---
const rotBtn = document.getElementById('rot');
rotBtn.addEventListener('click', () => {
  controls.autoRotate = !controls.autoRotate;
  rotBtn.classList.toggle('on', controls.autoRotate);
});
const matBtn = document.getElementById('mat');
matBtn.addEventListener('click', () => {
  const order = ['material', 'clay', 'normal'];
  const next = order[(order.indexOf(mats.mode) + 1) % order.length];
  applyMaterialMode(next);
  matBtn.textContent = next === 'material' ? 'Material' : next === 'clay' ? 'Arcilla' : 'Normales';
  matBtn.classList.toggle('on', next !== 'material');
});
const wireBtn = document.getElementById('wire');
wireBtn.addEventListener('click', () => {
  if (!model) return;
  model.traverse((o) => {
    if (o.isMesh && o.material) {
      const m = Array.isArray(o.material) ? o.material[0] : o.material;
      m.wireframe = !m.wireframe;
    }
  });
  wireBtn.classList.toggle('on');
});

// --- bucle ---
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

renderer.setAnimationLoop(() => {
  controls.update();
  renderer.render(scene, camera);
});
