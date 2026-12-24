// @ts-check
// The plain name a file the person chose is sent under (decision W2-16 of 2026-12-21, taken by recommendation, open to the maintainer's change).
// The service takes an uploaded file only under a plain name, `[A-Za-z0-9][A-Za-z0-9._-]{0,99}` (runtime/service.py UPLOAD_NAME, checked again by
// runtime/drop.py NAME), and most names a person gives a file carry an accent, a space or a bracket. A name that is plain already is sent as it is;
// any other is made plain here: the accents dropped (NFKD, then every combining mark taken out: full-width letters and ligatures fold to ASCII),
// every run of other characters with the hyphens around it turned into one hyphen, the start cut to a letter or a digit, the extension kept, at
// most 100 characters with the extension kept, and `file` when nothing usable is left. Pure: no import, no browser.

/** The service's rule for an uploaded file's name, whole (`runtime/service.py` UPLOAD_NAME; `runtime/drop.py` NAME). */
export const UPLOAD_NAME = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;

const MAX = 100;        // characters of a plain name, the extension included
const EXT_MAX = 16;     // a longer "extension" stays part of the name

/**
 * The plain name `name` is sent under: `name` itself when the service takes it, else its plain form ("Relatório final (1).pdf" is
 * "Relatorio-final-1.pdf", "報告書.pdf" is "file.pdf"). Always a name `UPLOAD_NAME` takes.
 * @param {unknown} name
 * @returns {string}
 */
export function plainFileName(name) {
  const given = typeof name === "string" ? name : "";
  if (UPLOAD_NAME.test(given)) return given;
  const bare = given.normalize("NFKD").replace(/\p{M}+/gu, "");
  const dot = bare.lastIndexOf(".");
  let stem = bare;
  let ext = "";
  if (dot > 0 && dot < bare.length - 1) {
    const found = bare.slice(dot + 1).replace(/[^A-Za-z0-9]+/g, "");
    if (found && found.length <= EXT_MAX) { stem = bare.slice(0, dot); ext = found; }
  }
  const suffix = ext ? `.${ext}` : "";
  const tidy = stem.replace(/[^A-Za-z0-9._]*[^A-Za-z0-9._-][^A-Za-z0-9._]*/g, "-").replace(/^[^A-Za-z0-9]+/, "").replace(/[-.]+$/, "");
  const cut = tidy.slice(0, MAX - suffix.length).replace(/[-.]+$/, "");
  const out = (cut || "file") + suffix;
  return UPLOAD_NAME.test(out) ? out : `file${suffix}`;
}
