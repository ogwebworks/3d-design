// The Meridian Wilshire — interactive walkthrough viewer.
// Loads web/building_meta.json (exported from the spec) and web/models/meridian.glb (exported from Blender).
// If the .glb is missing it builds a simple massing from the metadata so the page always works.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = (id) => document.getElementById(id);
const status = (t) => { $('status').textContent = t; };

// ---------------------------------------------------------------- renderer / scene
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
// golden-hour gradient sky
{
  const g = document.createElement('canvas'); g.width = 2; g.height = 256;
  const x = g.getContext('2d'); const gr = x.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#6d8fb3'); gr.addColorStop(0.55, '#c9cfd2'); gr.addColorStop(0.8, '#f2d2a6'); gr.addColorStop(1, '#e9b98a');
  x.fillStyle = gr; x.fillRect(0, 0, 2, 256);
  const t = new THREE.CanvasTexture(g); t.colorSpace = THREE.SRGBColorSpace; scene.background = t;
}
scene.fog = new THREE.Fog(0xe7d8c2, 400, 1600);

const camera = new THREE.PerspectiveCamera(35, 1, 0.5, 5000);
const HOME = { pos: new THREE.Vector3(-170, 95, 230), target: new THREE.Vector3(0, 32, 0) };
camera.position.copy(HOME.pos);
const controls = new OrbitControls(camera, canvas);
controls.target.copy(HOME.target);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 15; controls.maxDistance = 900;
controls.autoRotate = true; controls.autoRotateSpeed = 0.35;

scene.add(new THREE.HemisphereLight(0xdfe8f0, 0x6b5a45, 0.8));
// sun from WSW (azimuth ~252 deg), low golden-hour elevation. three.js: +X east, -Z north.
const sun = new THREE.DirectionalLight(0xffd2a0, 3.2);
{
  const az = THREE.MathUtils.degToRad(252), el = THREE.MathUtils.degToRad(14);
  sun.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)).multiplyScalar(300);
  sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096);
  const s = sun.shadow.camera; s.left = -160; s.right = 160; s.top = 160; s.bottom = -160; s.near = 10; s.far = 900;
  sun.shadow.bias = -0.0004; scene.add(sun);
}
const ground = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000), new THREE.MeshStandardMaterial({ color: 0x8c8a72, roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -0.05; ground.receiveShadow = true; scene.add(ground);

// ---------------------------------------------------------------- data
const meta = await fetch('building_meta.json').then((r) => r.json());
const floorsByLevel = Object.fromEntries(meta.floors.map((f) => [f.level, f]));
const building = new THREE.Group(); scene.add(building);
const levelMeshes = {};          // level -> [mesh]
let selected = null, cutaway = false;

function register(mesh, level) {
  (levelMeshes[level] ||= []).push(mesh);
  mesh.userData.level = level;
  mesh.castShadow = true; mesh.receiveShadow = true;
  // clone materials so each floor can be highlighted independently
  mesh.material = Array.isArray(mesh.material) ? mesh.material.map((m) => m.clone()) : mesh.material.clone();
  for (const m of [].concat(mesh.material)) { m.userData.base = { opacity: m.opacity, transparent: m.transparent, emissive: m.emissive?.clone() }; }
}

async function loadGLB() {
  const loader = new GLTFLoader();
  const draco = new DRACOLoader(); draco.setDecoderPath('https://unpkg.com/three@0.170.0/examples/jsm/libs/draco/gltf/');
  loader.setDRACOLoader(draco);
  const gltf = await loader.loadAsync('models/meridian.glb');
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const lvl = o.userData.level || o.parent?.userData?.level || (o.name.split('__')[0]);
    const mats = [].concat(o.material);
    for (const m of mats) {                             // glass: make it read as glass in real-time
      if (/bronze_lowe/i.test(m.name)) {          // tower curtain wall: reads bronze from outside (EXT-01 / DET-00)
        m.color.set(0x5a4936); m.transparent = true; m.opacity = 0.82; m.metalness = 0.55; m.roughness = 0.08; m.depthWrite = false;
      } else if (/glass|water/i.test(m.name)) { m.transparent = true; m.opacity = /rail/i.test(m.name) ? 0.25 : 0.55; m.metalness = 0.1; m.roughness = 0.05; m.depthWrite = false; }
    }
    register(o, lvl);
  });
  building.add(gltf.scene);
}

function buildFallbackMassing() {
  const glass = new THREE.MeshStandardMaterial({ color: 0x5b6670, metalness: 0.6, roughness: 0.1 });
  const slab = new THREE.MeshStandardMaterial({ color: 0xe9e4da, roughness: 0.6 });
  const trav = new THREE.MeshStandardMaterial({ color: 0xd8cbb3, roughness: 0.7 });
  for (const f of meta.floors) {
    const [w, d] = f.plate;
    const g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(w - 0.4, f.height - 0.45, d - 0.4), f.type.startsWith('podium') ? trav : glass);
    body.position.y = f.elevation + 0.45 + (f.height - 0.45) / 2;
    const s = new THREE.Mesh(new THREE.BoxGeometry(w, 0.45, d), slab); s.position.y = f.elevation + 0.225;
    g.add(body, s); building.add(g);
    register(body, f.level); register(s, f.level);
  }
  status('Showing massing from building_meta.json — export models/meridian.glb from Blender for the full model.');
}

try { await loadGLB(); status(''); } catch (e) { console.warn('GLB not loaded, using fallback massing:', e); buildFallbackMassing(); }

// ---------------------------------------------------------------- floor UI
const list = $('floors');
for (const f of [...meta.floors].reverse()) {
  const el = document.createElement('div');
  el.className = 'fl'; el.dataset.level = f.level; el.setAttribute('role', 'option'); el.tabIndex = 0;
  el.innerHTML = `<b>${f.level}</b><span>${f.program.split(':')[0].split(',')[0]}</span>`;
  el.onclick = () => selectLevel(f.level);
  el.onkeydown = (ev) => { if (ev.key === 'Enter') selectLevel(f.level); };
  list.appendChild(el);
}

function setLook(level, mode) {   // mode: 'normal' | 'dim' | 'hidden' | 'hi'
  for (const m of levelMeshes[level] || []) {
    // in cut-away, the selected floor drops its ceiling so its furnished units are visible from above
    m.visible = mode !== 'hidden' && !(mode === 'hi' && cutaway && /ceiling/i.test(m.name));
    for (const mat of [].concat(m.material)) {
      const b = mat.userData.base;
      mat.transparent = mode === 'dim' ? true : b.transparent;
      mat.opacity = mode === 'dim' ? Math.min(b.opacity, 0.12) : b.opacity;
      if (mat.emissive) mat.emissive.copy(mode === 'hi' ? new THREE.Color(0x3a2a10) : (b.emissive || new THREE.Color(0)));
    }
  }
}

function refreshLooks() {
  const sel = selected ? floorsByLevel[selected] : null;
  for (const level of Object.keys(levelMeshes)) {
    const f = floorsByLevel[level];
    if (!sel) { setLook(level, 'normal'); continue; }
    if (level === selected) { setLook(level, 'hi'); continue; }
    const above = f ? f.elevation > sel.elevation : level === 'CROWN';
    if (cutaway && above) setLook(level, 'hidden');
    else if (level === 'SITE' || level === 'CONTEXT') setLook(level, 'normal');
    else setLook(level, 'dim');
  }
}

function unitBlurb(f) {
  const U = meta.units;
  const fmt = (u) => `<li><b>${u.name}</b> — ${u.area_m2} m² / ${u.area_sf} sf<br><span style="color:#7b7166">${u.balcony}</span></li>`;
  if (f.type === 'typical') return `<ul style="padding-left:16px;margin:8px 0">${fmt(U.A)}${fmt(U.B)}</ul>`;
  if (f.type === 'penthouse') return `<ul style="padding-left:16px;margin:8px 0">${fmt(U.PH)}</ul>`;
  return '';
}

function selectLevel(level) {
  selected = level;
  document.querySelectorAll('.fl').forEach((e) => e.classList.toggle('active', e.dataset.level === level));
  document.querySelector(`.fl[data-level="${level}"]`)?.scrollIntoView({ block: 'nearest' });
  const f = floorsByLevel[level];
  const panos = meta.panorama_nodes.filter((p) => p.level === level);
  $('detail').innerHTML = `<h3>${level} · ${f.type.replace(/_/g, ' ')}</h3>
    <div class="meta">Elevation +${f.elevation.toFixed(1)} m · floor-to-floor ${f.height} m · plate ${f.plate[0]} × ${f.plate[1]} m</div>
    <div>${f.program}</div>${unitBlurb(f)}
    <div class="btns">${panos.map((p) => `<button data-pano="${p.id}">360° ${p.id.replace(/_/g, ' ')}</button>`).join('')}</div>`;
  $('detail').querySelectorAll('[data-pano]').forEach((b) => (b.onclick = () => openPano(b.dataset.pano)));
  // fly camera to the floor
  const y = f.elevation + f.height / 2;
  flyTo(new THREE.Vector3(-95, y + 45, 120), new THREE.Vector3(0, y, 0));
  controls.autoRotate = false; $('bOrbit').classList.remove('on');
  refreshLooks();
}

// click on the model to pick a floor
const ray = new THREE.Raycaster(); const ptr = new THREE.Vector2(); let downAt = null;
canvas.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
canvas.addEventListener('pointerup', (e) => {
  if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 4) return;
  const r = canvas.getBoundingClientRect();
  ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hit = ray.intersectObjects(building.children, true).find((h) => h.object.visible && floorsByLevel[h.object.userData.level]);
  if (hit) selectLevel(hit.object.userData.level);
});

// ---------------------------------------------------------------- camera tween
let tween = null;
function flyTo(pos, target, ms = 1200) {
  tween = { p0: camera.position.clone(), t0: controls.target.clone(), p1: pos, t1: target, start: performance.now(), ms };
}
$('bOrbit').onclick = (e) => { controls.autoRotate = !controls.autoRotate; e.currentTarget.classList.toggle('on', controls.autoRotate); };
$('bCut').onclick = (e) => { cutaway = !cutaway; e.currentTarget.classList.toggle('on', cutaway); refreshLooks(); };
$('bReset').onclick = () => {
  selected = null; refreshLooks(); flyTo(HOME.pos.clone(), HOME.target.clone());
  document.querySelectorAll('.fl').forEach((e) => e.classList.remove('active'));
  $('detail').innerHTML = '<h3>Select a floor</h3><div class="meta">Click a floor in the list or on the building.</div>';
};

// ---------------------------------------------------------------- 360 panorama viewer
const pc = $('pc');
const pr = new THREE.WebGLRenderer({ canvas: pc, antialias: true });
pr.setPixelRatio(Math.min(window.devicePixelRatio, 2));
const pScene = new THREE.Scene();
const pCam = new THREE.PerspectiveCamera(75, 1, 0.1, 100);
const sphereGeo = new THREE.SphereGeometry(50, 64, 32); sphereGeo.scale(-1, 1, 1);
const sphere = new THREE.Mesh(sphereGeo, new THREE.MeshBasicMaterial({ color: 0x222222 }));
pScene.add(sphere);
let panoOpen = false, yaw = 0, pitch = 0, drag = null;
function openPano(id) {
  panoOpen = true; $('pano').style.display = 'block'; $('ptitle').textContent = '360° · ' + id.replace(/_/g, ' ');
  $('pmsg').textContent = 'Loading…';
  new THREE.TextureLoader().load(`panos/${id}.jpg`, (t) => {
    t.colorSpace = THREE.SRGBColorSpace; sphere.material = new THREE.MeshBasicMaterial({ map: t }); $('pmsg').textContent = '';
  }, undefined, () => {
    $('pmsg').textContent = `No panorama yet for "${id}". Render it with:  blender -b blender/out/meridian_detailed.blend -P blender/render_views.py -- panos --only ${id}`;
  });
  resize();
}
$('pclose').onclick = () => { panoOpen = false; $('pano').style.display = 'none'; };
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && panoOpen) $('pclose').click(); });
pc.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY, yaw, pitch]; pc.setPointerCapture(e.pointerId); });
pc.addEventListener('pointermove', (e) => {
  if (!drag) return;
  yaw = drag[2] + (e.clientX - drag[0]) * 0.15; pitch = THREE.MathUtils.clamp(drag[3] + (e.clientY - drag[1]) * 0.15, -85, 85);
});
pc.addEventListener('pointerup', () => { drag = null; });
pc.addEventListener('wheel', (e) => { pCam.fov = THREE.MathUtils.clamp(pCam.fov + e.deltaY * 0.03, 30, 100); pCam.updateProjectionMatrix(); }, { passive: true });

// ---------------------------------------------------------------- loop
function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  pr.setSize(w, h, false); pCam.aspect = w / h; pCam.updateProjectionMatrix();
}
window.addEventListener('resize', resize); resize();

renderer.setAnimationLoop((now) => {
  if (tween) {
    const k = Math.min(1, (now - tween.start) / tween.ms), e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    camera.position.lerpVectors(tween.p0, tween.p1, e); controls.target.lerpVectors(tween.t0, tween.t1, e);
    if (k === 1) tween = null;
  }
  controls.update();
  if (panoOpen) {
    const p = THREE.MathUtils.degToRad(pitch), y = THREE.MathUtils.degToRad(yaw);
    pCam.lookAt(Math.sin(y) * Math.cos(p), Math.sin(p), -Math.cos(y) * Math.cos(p));
    pr.render(pScene, pCam);
  } else renderer.render(scene, camera);
});
