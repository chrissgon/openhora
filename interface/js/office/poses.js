// @ts-check
// Which pose an agent's figure takes, and which frame of it shows at a moment. Pure: no document, no clock of its own.
//
//   state of the agent          where it is          pose           faces
//   working                     at its seat          type           up (its back to the room, at the desk)
//   ready (queued)              at its seat          wait           up
//   off                         at its seat          sit            up
//   idle                        at its seat          sit            up
//   idle                        away from its seat   stand          down
//   waiting for the person      at the board         raise_hand     down (towards the person)
//   any state, on its way       walking              walk           the way it walks
//
// Only the poses that tell something move: walk, type and raise_hand run their frames at the pace of POSE_DURATION; the others hold frame 0, so
// an office where nobody works, waits or walks is still and draws no frame. Under reduced motion every figure holds frame 0.

import { POSE_DURATION, POSE_FRAMES } from "./art/character/render.js";

/**
 * @typedef {import("./art/api.js").Pose} Pose
 * @typedef {import("./art/api.js").Dir} Dir
 */

/** The poses whose frames run. */
export const ANIMATED = new Set(["walk", "type", "raise_hand"]);

/**
 * The pose and the direction of a figure.
 * @param {{state: string, walking: boolean, atSeat: boolean, walkDir: Dir}} figure
 * @returns {{pose: Pose, dir: Dir}}
 */
export function poseFor({ state, walking, atSeat, walkDir }) {
  if (walking) return { pose: "walk", dir: walkDir };
  if (state === "waiting") return { pose: "raise_hand", dir: "down" };
  if (state === "working") return { pose: "type", dir: "up" };
  if (state === "ready") return { pose: "wait", dir: "up" };
  if (atSeat) return { pose: "sit", dir: "up" };
  return { pose: "stand", dir: "down" };
}

/**
 * The frame of `pose` after `ms` milliseconds in it: its frames in turn, each for POSE_DURATION[pose]; frame 0 for a pose that does not
 * animate and for reduced motion.
 * @param {Pose} pose
 * @param {number} ms
 * @param {boolean} reduced
 * @returns {number}
 */
export function frameAt(pose, ms, reduced) {
  if (reduced || !ANIMATED.has(pose)) return 0;
  return Math.floor(Math.max(0, ms) / POSE_DURATION[pose]) % POSE_FRAMES[pose];
}
