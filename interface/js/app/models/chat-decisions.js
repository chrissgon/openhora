// @ts-check
// Which decisions a chat answer is about. Only the forms the runtime itself writes are read (runtime/ops_natural.py `_render` and `_kept`, and the answer
// of a typed `/pending`), never a loose number. Pure: the caller keeps the numbers that are open.

/** A decision's kind as the service writes it in a card, and as a list line's word in each language of the runtime's phrase tables. */
const KINDS = ["plan", "question", "review", "effect", "acceptance", "your_document"];
const WORDS = ["plan", "question", "review", "request", "acceptance", "your_document",
  "plano", "pergunta", "revis\u00e3o", "pedido de aprova\u00e7\u00e3o", "aceite", "documento"];
/** NAT_KEPT_CUT of each language: the last line of an answer that shows a card with something left out. */
const CUT_LINES = [
  /^Some of the text of decision (\d+) is left out here\. Open decision \1 to see it whole\.$/,
  /^Parte do pedido de aprova\u00e7\u00e3o (\d+) n\u00e3o aparece aqui\. Abra o pedido \1 para ver tudo\.$/,
];
const LIST_LINE = new RegExp(`^#(\\d+) (?:${WORDS.join("|")}): `);
const ONE_CARD = new RegExp(`^id: (\\d+)\\n(?:(?:task_id|run_id): [^\\n]*\\n)*kind: (?:${KINDS.join("|")})(?:\\n|$)`);

/** @param {unknown} row @returns {number | null} */
const idOf = (row) => {
  const card = /** @type {{ id?: unknown, kind?: unknown } | null} */ (row);
  return card && typeof card === "object" && Number.isInteger(card.id) && KINDS.includes(String(card.kind)) ? Number(card.id) : null;
};

/** A typed `/pending`: one card, or `{ pending: [...] }`. @param {string} text @returns {Array<number | null>} */
function fromJson(text) {
  try {
    const value = JSON.parse(text);
    return value && Array.isArray(value.pending) ? value.pending.map(idOf) : [idOf(value)];
  } catch {
    return [];
  }
}

/** @param {string} text @returns {Array<number | null>} */
function found(text) {
  if (text.startsWith("{")) return fromJson(text);
  const lines = text.split("\n");
  /** @type {number[]} */
  const cut = [];
  while (lines.length) {
    const line = lines[lines.length - 1];
    const match = CUT_LINES.map((form) => form.exec(line)).find(Boolean);
    if (!match) break;
    cut.unshift(Number(match[1]));
    lines.pop();
  }
  const list = lines.map((line) => LIST_LINE.exec(line));
  if (list.length && list.every(Boolean)) return list.map((match) => Number(/** @type {RegExpExecArray} */ (match)[1]));
  if (cut.length) return cut;
  const card = ONE_CARD.exec(lines.join("\n"));
  return card ? [Number(card[1])] : [];
}

/** The numbers of the decisions a chat answer names, in the order it names them and each once; [] for any other answer. @param {unknown} text */
export function decisionIdsOf(text) {
  if (typeof text !== "string") return [];
  return [...new Set(found(text.trim()).filter((id) => typeof id === "number"))];
}
