// @ts-check
// The guided tour's model (SCREEN-25, FLOW-31 steps 3 to 5): the steps of one guide part's tour and the moves through them. Pure: no document, no
// client, no storage (onboarding REQ-9: a tour keeps no record of having run, so a part's tour always starts at its first step, REQ-48).
// A tour belongs to one part of the setup guide (REQ-11) and is started by that part's "Tour this part". The steps of each part are page words with an
// element to light (onboarding design decision 14 and its tour definitions); none is written yet (onboarding OPEN-1), and the built tour screen
// lights one element, the inbox icon with its count (`screens/guided_tour.js`, TourStep `target`). So `TOURS` holds no part yet: a part with no steps
// has no tour, and the guide, which draws the parts of the setup read (G-7), shows a part's tour button only when `stepsOf` gives it steps
// (`models/guide.js` `partOf`). A tour given steps runs by the rules below.

/** @typedef {import("../../screens/guided_tour.js").TourStep} TourStep */

/** One step of a part's tour: its words and the element it lights. @typedef {{ text: string, target: TourStep["target"] }} StepDef */

/** A tour that runs: the part it tours, its steps and the index of the step shown. @typedef {{ part: string, steps: readonly StepDef[], at: number }} TourState */

/** The steps of each part's tour, by the part's id (see the header: none is written yet). */
export const TOURS = Object.freeze(/** @type {Record<string, readonly StepDef[]>} */ ({}));

/**
 * The steps of a part's tour, or null when the part has none.
 * @param {string} part
 * @param {Readonly<Record<string, readonly StepDef[]>>} [tours]
 * @returns {readonly StepDef[] | null}
 */
export function stepsOf(part, tours = TOURS) {
  const steps = Object.prototype.hasOwnProperty.call(tours, part) ? tours[part] : null;
  return steps && steps.length ? steps : null;
}

/**
 * A tour of `part` at its first step, or null when there is no step to show.
 * @param {string} part
 * @param {readonly StepDef[] | null | undefined} steps
 * @returns {TourState | null}
 */
export function startTour(part, steps) {
  const usable = (steps || []).filter((s) => s && typeof s.text === "string" && s.text !== "" && s.target === "inbox");
  return usable.length ? { part, steps: Object.freeze(usable), at: 0 } : null;
}

/** The next step (Next), the last one staying the last. @param {TourState} tour @returns {TourState} */
export function nextStep(tour) {
  return { ...tour, at: Math.min(tour.at + 1, tour.steps.length - 1) };
}

/** The step before (Back), the first one staying the first. @param {TourState} tour @returns {TourState} */
export function backStep(tour) {
  return { ...tour, at: Math.max(tour.at - 1, 0) };
}

/** Whether the tour shows its last step (its Next reads "Finish" and ends it). @param {TourState} tour */
export function isLast(tour) {
  return tour.at === tour.steps.length - 1;
}

/**
 * The screen's step: its number from 1, the count, its words and its element.
 * @param {TourState} tour
 * @returns {TourStep}
 */
export function stepModel(tour) {
  const step = tour.steps[tour.at];
  return { step: tour.at + 1, count: tour.steps.length, text: step.text, target: step.target };
}
