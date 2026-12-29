## 2026-12-29: text too small on a post's image is told, and nothing is held (S6)

**Decision.** When a run makes the images of a week's posts, code reads the HTML beside each image and the stylesheets it links, and a `font-size` in `px` under the project's smallest size puts one sentence first on the run's card (`runtime/small_text.py`). The smallest size is 1/30 of the image's width; a project changes it, or turns the notice off, with the key `small_text_px` of `runtime.json`. It only tells: no review is held and no autonomy rule changes.

**Which stylesheets.** One whose path, `..` worked out, stays in the results folder of the same week (`docs/design/results/social-<week>/`), with no link anywhere on the way; for an image kept elsewhere, one of its own folder. No absolute path and no scheme. The design said the same folder only; a real page made again in a folder of its own links the first one's sheet, and the miss was silent.

**Why.** In a real week, images with a line of 13 px on a width of 1080 passed with nobody told. Sizes are a design choice of each project, so the platform fixes none and stops nothing for one (maintainer, 2026-12-29).

**What is accepted.** In a mode that lets proven work go on, the card is released and the sentence is not seen.

**Wrong notices accepted.** A size the image never shows still counts: a rule inside `@media print`, a rule no element uses or under `display: none`, a size on `body` that every element overrides.

**Not read.** The `font` shorthand, `var()`, `clamp()`, the units `em`, `rem`, `%` and `pt`, SVG attributes, and a stylesheet brought in by `@import`.

**An enlarged page is not judged**, because its px are not the image's: a style with `zoom` or `scale(`, or an image wider than the widest `width` in px of its styles where no number of px in them is the image's width. So a page that writes only small widths in px, and its frame's width nowhere it can be read, says nothing too. A frame written as a custom property (`--w:1080px` with `width:var(--w)`) is judged.

**Bounds.** The text is read under the project's write lock, so each pattern takes time in line with the text, an HTML or stylesheet over 512 KB is not read, and at most 10 stylesheets and 20 images are looked at.

**Which images.** Every image the `attach-image` step will take, not only those the run returned: after one image is made again, the run returns that one alone, and the others would pass in silence.

**Rejected.** Holding the card for a person: it would set a taste as a limit. Refusing or blocking the image. Measuring the pixels of the picture: fragile.
