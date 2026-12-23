// The page-side recorder of the zoom measure (CITY-LOOK 7.3). `driver` adds it as an init script, before any page script runs; it is a tool and nothing under `interface/` loads it.
// It counts what the world does to the canvas and the Worker, records every frame (time, zoom), the wheel events the page was given, every paint job (kind, mip, round trip, stale
// or not) and the errors, and says when the world is "sharp": no upload left, the paint service idle, no old-mip tile left and the camera at rest. It reads the world through
// `globalThis.__wbWorld` and `globalThis.__wbPaint`, which `measure.py` puts into a COPY of the demo (never the repository).
(() => {
  const C = { put: 0, putPx: 0, draw: 0, drawPx: 0, getImg: 0, canvasNew: 0, canvasMoving: 0, ctxNew: 0, ctxMoving: 0, ctxKinds: {}, canvasSizeSet: 0, canvasPxAlloc: 0, imgData: 0, bitmaps: 0, transfers: 0, post: 0 };
  globalThis.__perfC = C;
  const moving = () => {
    const w = globalThis.__wbWorld;
    const cam = w && w.control && w.control.camera;
    return Boolean(cam && (cam.animating || cam.freeZoom));
  };
  const P = CanvasRenderingContext2D.prototype;
  const put = P.putImageData;
  P.putImageData = function (img, dx, dy, sx, sy, sw, sh) {
    C.put++;
    C.putPx += sw !== undefined ? sw * sh : img.width * img.height;
    return put.apply(this, arguments);
  };
  const draw = P.drawImage;
  P.drawImage = function () {
    const a = arguments;
    C.draw++;
    C.drawPx += a.length >= 9 ? a[7] * a[8] : a.length >= 5 ? a[3] * a[4] : (a[0].width || 0) * (a[0].height || 0);
    return draw.apply(this, a);
  };
  const get = P.getImageData;
  P.getImageData = function () { C.getImg++; return get.apply(this, arguments); };
  const ce = Document.prototype.createElement;
  Document.prototype.createElement = function (tag) {
    if (String(tag).toLowerCase() === "canvas") { C.canvasNew++; if (moving()) C.canvasMoving++; }
    return ce.apply(this, arguments);
  };
  const gc = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind) {
    C.ctxNew++;
    if (moving()) C.ctxMoving++;
    C.ctxKinds[kind] = (C.ctxKinds[kind] || 0) + 1;
    return gc.apply(this, arguments);
  };
  for (const prop of ["width", "height"]) {
    const d = Object.getOwnPropertyDescriptor(HTMLCanvasElement.prototype, prop);
    Object.defineProperty(HTMLCanvasElement.prototype, prop, {
      configurable: true, enumerable: d.enumerable, get: d.get,
      set(v) { const before = d.get.call(this); if (before !== v) { C.canvasSizeSet++; if (prop === "height") C.canvasPxAlloc += this.width * v; } d.set.call(this, v); },
    });
  }
  const ID = globalThis.ImageData;
  globalThis.ImageData = new Proxy(ID, { construct(t, args) { C.imgData++; return Reflect.construct(t, args); } });
  if (typeof globalThis.createImageBitmap === "function") {
    const cib = globalThis.createImageBitmap;
    globalThis.createImageBitmap = function () { C.bitmaps++; return cib.apply(this, arguments); };
  }
  try {
    const tr = ImageBitmapRenderingContext.prototype.transferFromImageBitmap;
    ImageBitmapRenderingContext.prototype.transferFromImageBitmap = function () { C.transfers++; return tr.apply(this, arguments); };
  } catch (e) { /* no bitmaprenderer here */ }
  const pm = Worker.prototype.postMessage;
  Worker.prototype.postMessage = function () { C.post++; return pm.apply(this, arguments); };

  // the recorder: rAF frame times, the zoom of every frame, long tasks, long animation frames, the world's stats, the wheel events, the paint jobs and the errors
  const R = { on: false, frames: [], zooms: [], long: [], loaf: [], pchanges: 0, pmoving: 0, lastP: null, maxTiles: 0, maxUnder: 0, maxUploads: 0, jobs: {}, wheel: [], errors: [], ps: [] };
  globalThis.__rec = R;
  let last = 0;
  function tick(t) {
    if (R.on) {
      if (last) R.frames.push(t - last);
      last = t;
      const w = globalThis.__wbWorld;
      if (w) {
        const s = w.stats();
        R.zooms.push(s.zoom);
        if (R.lastP !== null && s.p !== R.lastP) { R.pchanges++; R.ps.push(s.p); if (moving()) R.pmoving++; }
        R.lastP = s.p;
        R.maxTiles = Math.max(R.maxTiles, s.tiles);
        R.maxUnder = Math.max(R.maxUnder, s.under);
        R.maxUploads = Math.max(R.maxUploads, s.uploads);
      }
    } else last = 0;
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  window.addEventListener("wheel", (e) => { if (R.on) R.wheel.push({ t: performance.now(), dy: e.deltaY, mode: e.deltaMode, ctrl: e.ctrlKey }); }, { capture: true, passive: true });
  window.addEventListener("error", (e) => { R.errors.push(String(e.message || e.error)); });
  window.addEventListener("unhandledrejection", (e) => { R.errors.push("rejection: " + String(e.reason && e.reason.message || e.reason)); });
  try { new PerformanceObserver((l) => { if (R.on) for (const e of l.getEntries()) R.long.push({ start: e.startTime, dur: e.duration }); }).observe({ type: "longtask", buffered: false }); } catch (e) { /* none */ }
  try {
    new PerformanceObserver((l) => {
      if (!R.on) return;
      for (const e of l.getEntries()) R.loaf.push({ start: e.startTime, dur: e.duration, scripts: (e.scripts || []).map((s) => ({ fn: s.sourceFunctionName, url: (s.sourceURL || "").replace(/^.*\/js\//, "js/"), dur: s.duration, forced: s.forcedStyleAndLayoutDuration })) });
    }).observe({ type: "long-animation-frame", buffered: false });
  } catch (e) { /* none */ }

  // paint jobs: wrap the service once, as soon as the page is given it (a world made during a recording asks its first jobs at once) and again at each start; a job resolved
  // after its mip was left counts as stale, a cancelled one (null) as cancelled
  function wrapPaint() {
    const S = globalThis.__wbPaint && globalThis.__wbPaint.service;
    if (S && !S.__wrapped) {
      S.__wrapped = true;
      const paint = S.paint.bind(S);
      S.paint = (job, pr) => {
        const t0 = performance.now();
        const k = job.kind + (job.m !== undefined ? "@" + job.m : "");
        const pr2 = paint(job, pr);
        if (R.on) {
          const j = (R.jobs[k] = R.jobs[k] || { n: 0, done: 0, cancelled: 0, failed: 0, ms: [], stale: 0, uniq: 0 });
          j.n++;
          const uk = k + "|" + (job.tx ?? "") + "," + (job.ty ?? "") + "|" + (job.w ?? "") + "|" + (job.seed ?? "");
          if (!R.seen.has(uk)) { R.seen.add(uk); j.uniq++; }
          pr2.then((a) => {
            if (!a) { j.cancelled++; return; }
            j.done++;
            j.ms.push(performance.now() - t0);
            const w = globalThis.__wbWorld;
            if (w && job.m !== undefined && (job.kind === "ground" || job.kind === "low") && w.stats().mip !== job.m) j.stale++;
          }, () => { j.failed++; });
        }
        return pr2;
      };
    }
  }
  let paintGiven;
  Object.defineProperty(globalThis, "__wbPaint", { configurable: true, get: () => paintGiven, set: (p) => { paintGiven = p; wrapPaint(); } });

  globalThis.__recStart = () => {
    Object.assign(R, { on: true, frames: [], zooms: [], long: [], loaf: [], pchanges: 0, pmoving: 0, lastP: null, maxTiles: 0, maxUnder: 0, maxUploads: 0, jobs: {}, wheel: [], errors: [], ps: [], seen: new Set() });
    for (const k of Object.keys(C)) C[k] = k === "ctxKinds" ? {} : 0;
    wrapPaint();
  };
  globalThis.__recStop = () => { R.on = false; return { frames: R.frames, zooms: R.zooms, long: R.long, loaf: R.loaf, pchanges: R.pchanges, pmoving: R.pmoving, ps: R.ps, maxTiles: R.maxTiles, maxUnder: R.maxUnder, maxUploads: R.maxUploads, jobs: R.jobs, wheel: R.wheel, errors: R.errors, C: JSON.parse(JSON.stringify(C)) }; };
  // sharp: no upload left, the service not busy, no old-mip tile left, the camera at rest, for 6 frames; resolves with the ms it took after the call (or -1 past `max`)
  // a burst of wheel events dispatched IN THE PAGE, every `every` ms by the page's own clock (a DevTools call awaits each event, 25 to 50 ms each, which would stretch a 16 ms burst to a second);
  // resolves when the last one is delivered
  globalThis.__burst = (n, dy, ctrl, x, y, every) => new Promise((res) => {
    const el = globalThis.__wbWorld.el;
    const t0 = performance.now();
    let i = 0;
    const next = () => {
      el.dispatchEvent(new WheelEvent("wheel", { deltaX: 0, deltaY: dy, deltaMode: 0, ctrlKey: ctrl, clientX: x, clientY: y, bubbles: true, cancelable: true }));
      i += 1;
      if (i >= n) return res(i);
      setTimeout(next, Math.max(0, t0 + i * every - performance.now()));
    };
    next();
  });
  /** Whether every facade shown inside the world's view holds its picture. */
  const facadesIn = (w) => {
    const v = w.el.getBoundingClientRect();
    return [...w.el.querySelectorAll(".wb-scr-02-facade")].every((f) => {
      if (f.hidden || f.querySelector("canvas")) return true;
      const r = f.getBoundingClientRect();
      return !(r.width > 0 && r.right > v.left && r.left < v.right && r.bottom > v.top && r.top < v.bottom);
    });
  };
  // sharp in three senses, all timed from the call (the last input): `tiles` (what the person sees: the camera at rest, no tile of the view unpainted, no old-mip tile left and the
  // shown facades in, for 6 frames, whatever the service still does for the ring), `view` (the old rule: no upload left, the service idle, no old-mip tile, the camera at rest, for 6
  // frames) and `ring` (the view sharp AND the ring asked after SETTLE_MS of rest, painted and uploaded: the service idle again for 6 frames, at least RING_MS after the camera came to
  // rest); -1 past `max`. With `tiles` and `ring`, the bytes the kept tiles and the pool hold at that moment, and with `tiles` the jobs asked until then.
  globalThis.__waitSharp = (max, ringMs = 450) => new Promise((res) => {
    const t0 = performance.now();
    let calm = 0;
    let seen = 0;
    let view = null;
    let restAt = null;
    const out = { view: -1, ring: -1, tiles: -1, bytesTiles: null, bytesRing: null, jobsTiles: null };
    const step = () => {
      const w = globalThis.__wbWorld;
      const S = globalThis.__wbPaint && globalThis.__wbPaint.service;
      const s = w ? w.stats() : null;
      const cam = w && w.control.camera;
      const still = Boolean(cam) && !cam.animating && !cam.freeZoom;
      const now = performance.now();
      restAt = still ? (restAt === null ? now : restAt) : null;
      const idle = Boolean(s) && s.uploads === 0 && s.under === 0 && !s.unpainted && Boolean(S) && !S.busy && still;
      calm = idle ? calm + 1 : 0;
      seen = out.tiles < 0 && Boolean(s) && still && s.under === 0 && !s.unpainted && facadesIn(w) ? seen + 1 : 0;   // the facades are read from the layout only until it is found
      if (seen >= 6) {
        out.tiles = Math.max(0, now - t0 - 5 * 16.7);
        out.bytesTiles = s.bytes;
        out.jobsTiles = Object.values(R.jobs).reduce((n, j) => n + j.n, 0);
      }
      if (view === null && calm >= 6) { view = now - t0 - 5 * 16.7; out.view = Math.max(0, view); }
      if (view !== null && calm >= 6 && restAt !== null && now - restAt >= ringMs) { out.ring = Math.max(out.view, now - t0 - 5 * 16.7); out.bytesRing = s.bytes; return res(out); }
      if (now - t0 > max) return res(out);
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
  globalThis.__waitIdle = (max) => new Promise((res) => {
    const t0 = performance.now();
    let calm = 0;
    const step = () => {
      const w = globalThis.__wbWorld;
      const S = globalThis.__wbPaint && globalThis.__wbPaint.service;
      const s = w ? w.stats() : null;
      const idle = s && s.uploads === 0 && s.under === 0 && !s.unpainted && S && !S.busy && !w.control.camera.animating && !w.control.camera.freeZoom;
      calm = idle ? calm + 1 : 0;
      if (calm >= 6) return res(performance.now() - t0 - 5 * 16.7);
      if (performance.now() - t0 > max) return res(-1);
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
})();
