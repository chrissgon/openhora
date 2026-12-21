// @ts-check
// Ported from the old page's `interface/js/scene/loop.js` at commit c382295a^ (the workbench's own code, removed with the old page).
// The render scheduler: the state machine that decides when a frame is drawn. It imports nothing and touches no page, so a test can run it with a
// fake clock. The rules:
//   - a frame is drawn only when something asked for one (requestRender: data, camera, hover, focus or size changed) or while an animation runs;
//     there is no standing loop: the loop starts for the work and stops when it is done;
//   - an ambient animation (a figure breathing) is drawn at most AMBIENT_FPS times a second; a transition (a move) is drawn on every browser frame
//     while it lasts;
//   - while the page is hidden nothing is scheduled and nothing is drawn; on becoming visible one frame is drawn;
//   - with reduced motion an ambient animation is never started (the frame it would have drawn is still asked for once).

export const AMBIENT_FPS = 30;

/**
 * @typedef {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, render: (t: number) => void,
 *   hidden?: () => boolean, reduced?: () => boolean }} LoopDeps
 * raf(fn) gives a handle, caf(handle) cancels it, render(timestamp) draws, hidden() is the initial state, reduced() says whether motion is reduced.
 */

/**
 * @param {LoopDeps} deps
 */
export function createLoop({ raf, caf, render, hidden = () => false, reduced = () => false }) {
  /** @type {Map<string, { ambient: boolean }>} */
  const animations = new Map();
  let dirty = false;
  /** @type {number | null} */
  let handle = null;
  let last = -Infinity;
  let isHidden = Boolean(hidden());
  let renders = 0;
  let disposed = false;
  const interval = 1000 / AMBIENT_FPS;

  function wanted() {
    return dirty || animations.size > 0;
  }

  function schedule() {
    if (disposed || handle !== null || isHidden || !wanted()) return;
    handle = raf(tick);
  }

  /** @param {number} timestamp */
  function tick(timestamp) {
    handle = null;
    if (disposed || isHidden) return;
    let draw = false;
    if (animations.size === 0) {
      draw = dirty;
    } else {
      const transition = [...animations.values()].some((a) => !a.ambient);
      draw = transition || timestamp - last >= interval - 1;
    }
    if (draw) {
      dirty = false;
      last = timestamp;
      renders += 1;
      render(timestamp);
    }
    schedule();
  }

  /** Something changed: draw one frame at the next browser frame. */
  function requestRender() {
    dirty = true;
    schedule();
  }

  /**
   * Start an animation by name; `ambient` ones are held to AMBIENT_FPS and are not started with reduced motion.
   * @param {string} name @param {{ ambient?: boolean }} [options]
   */
  function start(name, { ambient = false } = {}) {
    if (ambient && reduced()) {
      requestRender();
      return false;
    }
    animations.set(name, { ambient });
    dirty = true;
    schedule();
    return true;
  }

  /** An animation ended. One last frame is drawn (its final state). @param {string} name */
  function stop(name) {
    if (animations.delete(name)) {
      dirty = true;
      schedule();
    }
  }

  /** The page became hidden or visible. @param {boolean} value */
  function setHidden(value) {
    isHidden = Boolean(value);
    if (isHidden) {
      if (handle !== null) caf(handle);
      handle = null;
    } else {
      dirty = true;
      schedule();
    }
  }

  function isRunning() {
    return animations.size > 0;
  }

  /** True while the animation `name` is started and not stopped. @param {string} name */
  function isActive(name) {
    return animations.has(name);
  }

  function stats() {
    return { renders, scheduled: handle !== null, animations: animations.size, hidden: isHidden };
  }

  function dispose() {
    disposed = true;
    if (handle !== null) caf(handle);
    handle = null;
    animations.clear();
  }

  return { requestRender, start, stop, setHidden, isRunning, isActive, stats, dispose };
}
