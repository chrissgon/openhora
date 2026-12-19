// @ts-check
// The chain audit view's model (SCREEN-9, `screens/chain_audit.js`, FLOW-15): every message of one chain between agents, oldest first (the plan's
// section 4, row 9). Pure: no document, no client, no storage; the mount (`mount/chain.js`) calls it on each draw.
//
// v1 (D-4 of the interface plan, and the answer to its question Q-1): the service has no read of a chain yet. The chain's head is the read of
// runtime-chains-autonomy (`GET …/chains/{id}`, G-34, F-42) and its messages that of runtime-conversations (`GET …/agent-messages`, G-33, F-35); until
// they land the view draws its error state with the one sentence the page gives every part whose read the service lacks, NOT_AVAILABLE, and no command.
// It never draws a chain head or a message the service did not give. The link at its top, to the audit screen filtered on this chain, is drawn when the
// view is ready, which is when the reads land; the drawer's Close and Escape are the way out until then.

import { auditHash } from "../routes.js";

/**
 * @typedef {import("../../screens/chain_audit.js").ChainAuditModel} ChainAuditModel
 */

/** The sentence of a part whose read the service lacks (the plan's question Q-1, answered: one sentence, no command). */
export const NOT_AVAILABLE = "This needs a newer openhora service.";

/** The reads the chain view waits for, by the gap ids of the plan's section 5. */
export const WAITS_FOR = Object.freeze(["G-33", "G-34"]);

/**
 * The view of chain `chain` of `project`. With no read of a chain in the service, the view is the error state the mount words with NOT_AVAILABLE.
 * @param {{ project: string, chain: number }} input
 * @returns {ChainAuditModel}
 */
export function chainView({ project, chain }) {
  return { open: true, state: "error", back: null, auditHref: auditHash(project, { chain: `chain:${chain}` }) };
}
