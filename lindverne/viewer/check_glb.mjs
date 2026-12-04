// Valida un GLB sin navegador: geometría, materiales y skinning.
// Uso: node check_glb.mjs [archivo.glb]   (por defecto lindverne.glb)
import { readFileSync } from 'node:fs';

const nombre = process.argv[2] || 'lindverne.glb';
const file = new URL('./' + nombre, import.meta.url);
const buf = readFileSync(file);
if (buf.readUInt32LE(0) !== 0x46546c67) throw new Error('no es glTF');

let off = 12;
let json = null;
while (off < buf.length) {
  const len = buf.readUInt32LE(off);
  const type = buf.readUInt32LE(off + 4);
  const data = buf.subarray(off + 8, off + 8 + len);
  if (type === 0x4e4f534a) json = JSON.parse(data.toString('utf8'));
  off += 8 + len;
}
if (!json) throw new Error('sin chunk JSON');

const bin = (() => {
  let o = 12;
  while (o < buf.length) {
    const len = buf.readUInt32LE(o);
    const type = buf.readUInt32LE(o + 4);
    if (type === 0x004e4942) return buf.subarray(o + 8, o + 8 + len);
    o += 8 + len;
  }
  return null;
})();
if (!bin) throw new Error('sin chunk BIN');

const COMP = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NC = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

function readAcc(i) {
  const a = json.accessors[i];
  const bv = json.bufferViews[a.bufferView];
  const T = COMP[a.componentType];
  const n = NC[a.type];
  const start = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const stride = bv.byteStride && bv.byteStride !== T.BYTES_PER_ELEMENT * n ? bv.byteStride : 0;
  const count = a.count;
  const out = [];
  if (!stride) {
    const arr = new T(bin.buffer, bin.byteOffset + start, count * n);
    for (let k = 0; k < count; k++) out.push(Array.from(arr.slice(k * n, k * n + n)));
  } else {
    for (let k = 0; k < count; k++) {
      const b = new T(bin.buffer, bin.byteOffset + start + k * stride, n);
      out.push(Array.from(b));
    }
  }
  return out;
}

const meshes = json.meshes || [];
const nodes = json.nodes || [];
const matNames = (json.materials || []).map((m) => m.name);
let bad = 0;
const report = { meshes: [], materials: matNames.length, skins: (json.skins || []).length };

for (const n of nodes) {
  if (n.mesh === undefined) continue;
  const mesh = meshes[n.mesh];
  for (const prim of mesh.primitives) {
    const pos = readAcc(prim.attributes.POSITION);
    const nrm = prim.attributes.NORMAL !== undefined ? readAcc(prim.attributes.NORMAL) : null;
    const jnt = prim.attributes.JOINTS_0 !== undefined ? readAcc(prim.attributes.JOINTS_0) : null;
    const wgt = prim.attributes.WEIGHTS_0 !== undefined ? readAcc(prim.attributes.WEIGHTS_0) : null;
    const idx = prim.indices !== undefined ? readAcc(prim.indices).flat() : pos.map((_, k) => k);

    const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
    let nan = 0;
    for (const p of pos) {
      for (let k = 0; k < 3; k++) {
        if (!Number.isFinite(p[k])) nan++;
        if (p[k] < mn[k]) mn[k] = p[k];
        if (p[k] > mx[k]) mx[k] = p[k];
      }
    }
    // peso de skin normalizado
    let wbad = 0;
    if (wgt) for (const w of wgt) {
      const s = w.reduce((a, b) => a + b, 0);
      if (Math.abs(s - 1) > 0.02) wbad++;
    }
    // índices dentro de rango
    let ibad = 0;
    for (const i of idx) if (i < 0 || i >= pos.length) ibad++;

    const size = [mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]];
    const r = {
      name: n.name || mesh.name,
      verts: pos.length,
      tris: idx.length / 3,
      mat: prim.material !== undefined ? matNames[prim.material] : null,
      bbox: size.map((v) => +v.toFixed(3)),
      nan, wbad, ibad,
    };
    report.meshes.push(r);
    if (nan || ibad || (wgt && wbad > pos.length * 0.05)) bad++;
  }
}

// bbox global
const all = report.meshes.flatMap((m) => {
  const [w, h, d] = m.bbox;
  return [];
});
let gmin = [Infinity, Infinity, Infinity], gmax = [-Infinity, -Infinity, -Infinity];
for (const m of report.meshes) {
  // usar min/max reales por malla
}
// recalcular con min/max reales
gmin = [Infinity, Infinity, Infinity]; gmax = [-Infinity, -Infinity, -Infinity];
for (const n of nodes) {
  if (n.mesh === undefined) continue;
  const pos = readAcc(meshes[n.mesh].primitives[0].attributes.POSITION);
  for (const p of pos) for (let k = 0; k < 3; k++) {
    if (p[k] < gmin[k]) gmin[k] = p[k];
    if (p[k] > gmax[k]) gmax[k] = p[k];
  }
}
report.globalMin = gmin.map((v) => +v.toFixed(3));
report.globalMax = gmax.map((v) => +v.toFixed(3));
report.globalSize = gmax.map((v, k) => +(v - gmin[k]).toFixed(3));
report.bad = bad;

console.log(JSON.stringify(report, null, 1));
if (bad) { console.error('FALLOS:', bad); process.exit(1); }
console.log('GLB OK ·', report.meshes.length, 'mallas ·', report.materials, 'materiales ·', report.skins, 'skin');
