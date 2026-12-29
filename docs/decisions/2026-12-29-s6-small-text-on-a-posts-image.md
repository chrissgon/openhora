## 2026-12-29: text too small on a post's image is told, and nothing is held (S6)

**Decision.** When a run makes the images of a week's posts, code reads the HTML beside each image and the stylesheets of the same folder it links, and a `font-size` in `px` under the project's smallest size puts one sentence first on the run's card (`runtime/small_text.py`). The smallest size is 1/30 of the image's width; a project changes it, or turns the notice off, with the key `small_text_px` of `runtime.json`. It only tells: no review is held and no autonomy rule changes.

**Why.** In a real week, images with a line of 13 px on a width of 1080 passed with nobody told. Sizes are a design choice of each project, so the platform fixes none and stops nothing for one (maintainer, 2026-12-29).

**What is accepted.** In a mode that lets proven work go on, the card is released and the sentence is not seen. A size written another way (another unit, the `font` shorthand, an SVG attribute) is not read. A rule of the stylesheet that no element uses still counts.

**Which images.** Every image the `attach-image` step will take, not only those the run returned: after one image is made again, the run returns that one alone, and the others would pass in silence.

**Rejected.** Holding the card for a person: it would set a taste as a limit. Refusing or blocking the image. Measuring the pixels of the picture: fragile.
