// @ts-check
// Which poses run their frames in the building, and the frame a pose shows after a time in it. The frames and their durations are the renderer's
// (render.js POSE_FRAMES, POSE_DURATION). Ported in part from the old page's interface/js/office/poses.js at commit c382295a^.

import { POSE_DURATION, POSE_FRAMES } from "./art/character/render.js";
import { fnv1a32 } from "./hash.js";

/** @typedef {import("./art/api.js").Pose} Pose */

/** The poses whose frames run in the building: typing, the raised hand, waiting, standing (idle) and sitting, walking and running, and the idle life's poses (use, drink, read, stretch, play, talk, cheer, laugh, sulk, sleep). */
export const ANIMATED = new Set(["type", "raise_hand", "wait", "stand", "sit", "walk", "use", "drink", "read", "stretch", "play", "talk", "cheer", "laugh", "sulk", "run", "sleep"]);

/**
 * The frame of `pose` after `ms` in it, shifted by `phase` ms: its frames in turn, each for POSE_DURATION[pose]; frame 0 for a pose that does not
 * animate and under reduced motion.
 * @param {Pose} pose @param {number} ms @param {boolean} reduced @param {number} [phase]
 */
export function frameAt(pose, ms, reduced, phase = 0) {
  if (reduced || !ANIMATED.has(pose)) return 0;
  return Math.floor(Math.max(0, ms + phase) / POSE_DURATION[pose]) % POSE_FRAMES[pose];
}

/**
 * A figure's phase: a stable offset in [0, 1000) ms from its id, so two figures in one pose do not move in step.
 * @param {string} id
 */
export function phaseOf(id) {
  return fnv1a32(id) % 1000;
}
