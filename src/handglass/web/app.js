// Handglass viewer: draws JPEG frames from /ws onto the canvas and turns mouse, wheel and
// keyboard input into iPhone touch, button and key events.
'use strict';

const canvas = document.getElementById('screen');
const ctx = canvas.getContext('2d', { alpha: false });
const phone = document.getElementById('phone');
const overlay = document.getElementById('overlay');
const overlayTitle = document.getElementById('overlay-title');
const overlayText = document.getElementById('overlay-text');
const dot = document.getElementById('dot');
const statusText = document.getElementById('status-text');
const fpsText = document.getElementById('fps');
const more = document.getElementById('more');
const help = document.getElementById('help');

let rotation = 0;          // degrees the display is turned (0, 90, -90, 180)
let frameW = 0, frameH = 0;
let frames = 0;

// ---------- small helpers ----------
const toast = (() => {
  const el = document.createElement('div');
  el.className = 'toast';
  document.body.append(el);
  let timer;
  return (text) => {
    el.textContent = text;
    el.classList.add('show');
    clearTimeout(timer);
    timer = setTimeout(() => el.classList.remove('show'), 1600);
  };
})();

let chain = Promise.resolve();   // keeps device events in order on the wire
function send(path, payload) {
  chain = chain.then(() => fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  }).catch(() => {}));
  return chain;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const touch = (type, x, y) => send('/api/device/touch', { type, x, y });
const button = (name) => send('/api/device/button', { name, state: 'press' });
const keysDown = (usages) => send('/api/device/key', { usages });

// ---------- connection + frames ----------
function setStatus(s) {
  const live = s.state === 'live';
  if (s.rotation !== undefined && s.rotation !== rotation) { rotation = s.rotation; layout(); }
  dot.className = 'dot' + (live ? ' live' : s.state === 'offline' ? ' bad' : '');
  statusText.textContent = live ? 'Connected' : s.state === 'offline' ? 'Not connected'
    : s.state === 'asleep' ? 'iPhone asleep' : 'Connecting';
  if (live) { overlay.classList.add('gone'); return; }
  overlay.classList.remove('gone');
  overlay.classList.toggle('error', s.state === 'offline' || s.state === 'asleep');
  overlayTitle.textContent = s.state === 'offline' ? 'iPhone not connected'
    : s.state === 'asleep' ? 'iPhone is asleep' : 'Connecting';
  overlayText.innerHTML = '';
  overlayText.append(document.createTextNode(s.message || 'Looking for your iPhone...'));
  if (s.state === 'offline') {
    overlayText.append(document.createElement('br'), document.createTextNode('Need help? Run '));
    const code = document.createElement('code'); code.textContent = 'handglass doctor';
    overlayText.append(code);
  }
}

function connect() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.binaryType = 'blob';
  let drawing = false, pending = null;
  const draw = async (blob) => {
    drawing = true;
    try {
      const bmp = await createImageBitmap(blob);
      if (bmp.width !== frameW || bmp.height !== frameH) { frameW = bmp.width; frameH = bmp.height; layout(); }
      const sideways = Math.abs(rotation % 180) === 90;
      ctx.save();
      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate(rotation * Math.PI / 180);
      const w = sideways ? canvas.height : canvas.width, h = sideways ? canvas.width : canvas.height;
      ctx.drawImage(bmp, -w / 2, -h / 2, w, h);
      ctx.restore();
      bmp.close();
      frames++;
    } catch (e) { /* a torn frame: the next one replaces it */ }
    drawing = false;
    if (pending) { const p = pending; pending = null; draw(p); }
  };
  ws.onmessage = (ev) => {
    if (typeof ev.data === 'string') {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'status') setStatus(msg);
      return;
    }
    if (drawing) pending = ev.data; else draw(ev.data);   // always show the newest frame
  };
  ws.onclose = () => {
    setStatus({ state: 'connecting', message: 'Handglass is restarting...' });
    setTimeout(connect, 1500);
  };
}

function layout() {
  // The canvas backing store matches the stream; CSS scales it into the phone outline.
  const sideways = Math.abs(rotation % 180) === 90;
  const w = frameW || 1320, h = frameH || 2868;
  canvas.width = sideways ? h : w;
  canvas.height = sideways ? w : h;
  phone.style.aspectRatio = `${canvas.width} / ${canvas.height}`;
  phone.style.height = sideways ? 'auto' : '';
  phone.style.width = sideways ? 'min(94vw, 900px)' : '';
  phone.style.borderRadius = sideways ? '6% / 13%' : '';
}

setInterval(() => { fpsText.textContent = frames ? `${frames} fps` : ''; frames = 0; }, 1000);

// ---------- pointer -> touch ----------
// Device touch coordinates are 0..65535 across the un-rotated screen.
function toDevice(e) {
  const r = canvas.getBoundingClientRect();
  let u = (e.clientX - r.left) / r.width, v = (e.clientY - r.top) / r.height;
  u = Math.min(1, Math.max(0, u)); v = Math.min(1, Math.max(0, v));
  // undo the on-screen rotation to get back into the device's own orientation
  const turns = ((rotation % 360) + 360) % 360;
  let x = u, y = v;
  if (turns === 90) { x = v; y = 1 - u; }
  else if (turns === 270) { x = 1 - v; y = u; }
  else if (turns === 180) { x = 1 - u; y = 1 - v; }
  return { x: Math.round(x * 65535), y: Math.round(y * 65535) };
}

let active = null, last = null, moveQueued = false;
canvas.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  e.preventDefault();
  canvas.focus({ preventScroll: true });
  canvas.setPointerCapture(e.pointerId);
  active = e.pointerId;
  last = toDevice(e);
  touch('contact', last.x, last.y);
});
canvas.addEventListener('pointermove', (e) => {
  if (e.pointerId !== active) return;
  last = toDevice(e);
  if (moveQueued) return;            // coalesce moves to one per animation frame
  moveQueued = true;
  requestAnimationFrame(() => { moveQueued = false; if (active !== null) touch('contact', last.x, last.y); });
});
const release = (e) => {
  if (active === null || (e && e.pointerId !== active)) return;
  if (e && e.clientX !== undefined) last = toDevice(e);
  active = null;
  touch('release', last.x, last.y);
};
canvas.addEventListener('pointerup', release);
canvas.addEventListener('pointercancel', release);
canvas.addEventListener('lostpointercapture', release);
window.addEventListener('blur', () => release());
canvas.addEventListener('contextmenu', (e) => { e.preventDefault(); button('home'); });

// ---------- wheel -> scroll gesture ----------
let wheelSum = 0, wheelAt = null, wheelTimer = null, scrolling = false;
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  wheelSum += e.deltaY;
  wheelAt = toDevice(e);
  clearTimeout(wheelTimer);
  wheelTimer = setTimeout(flushWheel, 70);
}, { passive: false });
async function flushWheel() {
  if (scrolling || !wheelSum) return;
  scrolling = true;
  const dist = Math.max(-0.45, Math.min(0.45, -wheelSum / 1400)) * 65535;
  wheelSum = 0;
  const { x, y } = wheelAt;
  const y0 = Math.min(62000, Math.max(3500, y)), steps = 8;
  for (let i = 0; i <= steps; i++) {
    const yy = Math.round(Math.min(65535, Math.max(0, y0 + dist * i / steps)));
    touch('contact', x, yy);
    await sleep(14);
  }
  await sleep(40);                     // hold still so iOS treats it as a drag, not a fling
  await touch('release', x, Math.round(Math.min(65535, Math.max(0, y0 + dist))));
  scrolling = false;
  if (wheelSum) flushWheel();
}

// ---------- gestures ----------
async function gesture(points, holdMs = 0) {
  for (let i = 0; i < points.length; i++) {
    touch('contact', points[i][0], points[i][1]);
    await sleep(16);
  }
  if (holdMs) await sleep(holdMs);
  const [x, y] = points[points.length - 1];
  await touch('release', x, y);
}
const path = (x0, y0, x1, y1, n = 14) =>
  Array.from({ length: n + 1 }, (_, i) => [Math.round(x0 + (x1 - x0) * i / n), Math.round(y0 + (y1 - y0) * i / n)]);
const actions = {
  home: () => button('home'),
  lock: () => button('lock'),
  'volume-up': () => button('volume-up'),
  'volume-down': () => button('volume-down'),
  mute: () => button('mute'),
  siri: () => button('siri'),
  switcher: () => gesture(path(32768, 65300, 32768, 36000, 18), 450),
  control: () => gesture(path(58000, 300, 58000, 30000)),
  notifications: () => gesture(path(12000, 300, 12000, 40000)),
  spotlight: async () => { await button('home'); await sleep(500); await gesture(path(32768, 22000, 32768, 42000, 10)); },  // pull down on Home = Search (iPhone has no Cmd+Space)
  shot: screenshot,
  paste: pasteClipboard,
  help: () => { help.hidden = false; },
  more: () => {
    more.hidden = !more.hidden;
    document.querySelector('[data-act="more"]').setAttribute('aria-expanded', String(!more.hidden));
  },
};
document.querySelectorAll('[data-act]').forEach((b) => b.addEventListener('click', () => {
  const act = b.dataset.act;
  if (b.closest('.more') && act !== 'help') actions.more();
  if (b.closest('.more') && act === 'help') { more.hidden = true; }
  actions[act]?.();
  if (act !== 'more') canvas.focus({ preventScroll: true });
}));
document.getElementById('help-close').addEventListener('click', () => { help.hidden = true; canvas.focus(); });
help.addEventListener('click', (e) => { if (e.target === help) help.hidden = true; });

async function screenshot() {
  const r = await fetch('/api/screenshot');
  if (!r.ok) { toast('No picture yet'); return; }
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `iPhone ${new Date().toISOString().slice(0, 19).replace(/[T:]/g, '-')}.png`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  toast('Screenshot saved to Downloads');
}

const CMD = 0xE3;  // HID left GUI = the iPhone's Command key
async function chord(usages) {  // modifiers first, like a real keyboard (iOS ignores them otherwise)
  const mods = usages.filter((u) => u >= 0xE0);
  const states = mods.length ? [mods, usages, mods, []] : [usages, []];
  for (const state of states) { await keysDown(state); await sleep(30); }
}

async function copyFromPhone() {  // after Ctrl+C / Ctrl+X on the iPhone, bring the text to the PC
  try {
    const r = await fetch('/api/device/clipboard');
    const { text } = await r.json();
    if (!text) return;
    await navigator.clipboard.writeText(text);
    toast('Copied to your PC');
  } catch (e) { /* no text on the iPhone clipboard, or the browser refused */ }
}

async function pasteClipboard() {
  let text = '';
  try { text = await navigator.clipboard.readText(); } catch (e) { toast('Allow clipboard access to paste'); return; }
  if (!text) { toast('Your clipboard is empty'); return; }
  await send('/api/device/clipboard', { text });
  await chord([CMD, 0x19]);   // Command+V on the iPhone
  toast('Pasted on iPhone');
}

// ---------- keyboard -> iPhone keyboard ----------
const CODE_TO_HID = (() => {
  const m = {};
  for (let i = 0; i < 26; i++) m['Key' + String.fromCharCode(65 + i)] = 0x04 + i;
  for (let i = 1; i <= 9; i++) m['Digit' + i] = 0x1D + i;
  m.Digit0 = 0x27;
  Object.assign(m, {
    Enter: 0x28, NumpadEnter: 0x28, Escape: 0x29, Backspace: 0x2A, Tab: 0x2B, Space: 0x2C,
    Minus: 0x2D, Equal: 0x2E, BracketLeft: 0x2F, BracketRight: 0x30, Backslash: 0x31,
    Semicolon: 0x33, Quote: 0x34, Backquote: 0x35, Comma: 0x36, Period: 0x37, Slash: 0x38,
    CapsLock: 0x39, Delete: 0x4C, ArrowRight: 0x4F, ArrowLeft: 0x50, ArrowDown: 0x51, ArrowUp: 0x52,
    ShiftLeft: 0xE1, ShiftRight: 0xE5, AltLeft: 0xE2, AltRight: 0xE6,
  });
  return m;
})();
const held = new Set();
const pushKeys = () => keysDown([...held]);
document.addEventListener('pointerdown', (e) => {
  if (!more.hidden && !e.target.closest('.more, [data-act="more"]')) actions.more();
});
window.addEventListener('keydown', (e) => {
  if (!help.hidden) { if (e.key === 'Escape') help.hidden = true; return; }
  if (!more.hidden && e.key === 'Escape') { actions.more(); return; }
  if (e.key === '?' && document.activeElement !== canvas) { help.hidden = false; return; }
  if (e.ctrlKey && !e.altKey) {
    // Handglass's own shortcuts (Ctrl+1/2/3 match iPhone Mirroring on a Mac)
    const own = { KeyH: 'home', KeyL: 'lock', KeyP: 'shot', KeyV: 'paste', Tab: 'switcher',
                  Digit1: 'home', Digit2: 'switcher', Digit3: 'spotlight' };
    if (own[e.code] && !e.shiftKey) { e.preventDefault(); if (!e.repeat) actions[own[e.code]](); return; }
    // Everything else: Ctrl is the iPhone's Command key (Ctrl+A select all, Ctrl+C copy, Ctrl+Z undo...)
    const usage = CODE_TO_HID[e.code];
    if (usage !== undefined && document.activeElement === canvas) {
      e.preventDefault();
      if (e.repeat) return;
      chord([CMD, ...(e.shiftKey ? [0xE1] : []), usage]);
      if (e.code === 'KeyC' || e.code === 'KeyX') setTimeout(copyFromPhone, 500);
      return;
    }
  }
  if (document.activeElement !== canvas) return;
  const usage = CODE_TO_HID[e.code];
  if (usage === undefined || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  if (e.repeat || held.has(usage)) return;
  held.add(usage);
  pushKeys();
});
window.addEventListener('keyup', (e) => {
  const usage = CODE_TO_HID[e.code];
  if (usage === undefined || !held.has(usage)) return;
  held.delete(usage);
  pushKeys();
});
canvas.addEventListener('blur', () => { if (held.size) { held.clear(); pushKeys(); } });

layout();
connect();
