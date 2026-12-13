// Photo gallery: full-screen grid with category filters + lightbox (arrows, swipe, Esc).
// Images and captions come from gallery/gallery.json (AI-finished renders, see docs/07).
const root = document.getElementById('gallery');
const grid = root.querySelector('.g-grid');
const tabs = root.querySelector('.g-tabs');
const box = document.getElementById('lightbox');
const boxImg = box.querySelector('img');
const boxTitle = box.querySelector('.lb-title');
const boxCap = box.querySelector('.lb-cap');
const boxCount = box.querySelector('.lb-count');
let items = [], shown = [], cur = 0, lastFocus = null;

async function load() {
  if (items.length) return;
  try {
    items = await (await fetch('gallery/gallery.json')).json();
  } catch (e) {
    grid.innerHTML = '<p class="g-empty">No gallery images yet (web/gallery/gallery.json).</p>';
    return;
  }
  const cats = ['All', ...new Set(items.map(i => i.category))];
  tabs.innerHTML = '';
  for (const c of cats) {
    const b = document.createElement('button');
    b.textContent = c;
    b.setAttribute('aria-pressed', c === 'All');
    b.onclick = () => { tabs.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); render(c); };
    tabs.appendChild(b);
  }
  render('All');
}

function render(cat) {
  shown = items.filter(i => cat === 'All' || i.category === cat);
  grid.innerHTML = '';
  shown.forEach((it, n) => {
    const fig = document.createElement('button');
    fig.className = 'g-item';
    fig.setAttribute('aria-label', `${it.category}: ${it.title}`);
    fig.innerHTML = `<img src="${it.thumb}" alt="" loading="lazy" width="${it.w}" height="${it.h}"><span><b>${it.title}</b><small>${it.category}</small></span>`;
    fig.onclick = () => openBox(n);
    grid.appendChild(fig);
  });
}

function show(n) {
  cur = (n + shown.length) % shown.length;
  const it = shown[cur];
  boxImg.src = it.file;
  boxImg.alt = `${it.title}. ${it.caption}`;
  boxTitle.textContent = it.title;
  boxCap.textContent = it.caption;
  boxCount.textContent = `${cur + 1} / ${shown.length}`;
  box.querySelectorAll('.lb-prev, .lb-next').forEach(b => { b.hidden = shown.length < 2; });
  new Image().src = shown[(cur + 1) % shown.length].file;      // preload next
}

function openBox(n) { lastFocus = document.activeElement; box.hidden = false; show(n); box.querySelector('.lb-close').focus(); }
function closeBox() { box.hidden = true; boxImg.src = ''; lastFocus && lastFocus.focus(); }

export function openGallery() { root.hidden = false; load(); root.querySelector('.g-close').focus(); }
function closeGallery() { root.hidden = true; document.getElementById('bGallery').focus(); }

root.querySelector('.g-close').onclick = closeGallery;
box.querySelector('.lb-close').onclick = closeBox;
box.querySelector('.lb-prev').onclick = () => show(cur - 1);
box.querySelector('.lb-next').onclick = () => show(cur + 1);
box.addEventListener('click', e => { if (e.target === box) closeBox(); });

let x0 = null;
box.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; }, { passive: true });
box.addEventListener('touchend', e => {
  if (x0 === null) return;
  const dx = e.changedTouches[0].clientX - x0;
  if (Math.abs(dx) > 40) show(cur + (dx < 0 ? 1 : -1));
  x0 = null;
});

document.addEventListener('keydown', e => {
  if (!box.hidden) {
    if (e.key === 'Escape') closeBox();
    else if (e.key === 'ArrowRight') show(cur + 1);
    else if (e.key === 'ArrowLeft') show(cur - 1);
  } else if (!root.hidden && e.key === 'Escape') closeGallery();
});

document.getElementById('bGallery').onclick = openGallery;
if (location.hash === '#gallery') openGallery();
