## 2026-12-23: four more characters nobody can see are refused, and how the rest were searched (HIDDEN-CHARS-2, #1398)

This corrects the table and two known limits of `2026-12-23-hidden-chars-refused-before-the-card.md`. The rest of that entry stands: where the rule is asked, the sentence, and that a stored document keeps its hash and its card.

**Decision.** `runtime/hidden_text.py` refuses four more characters.

- **U+070F**, the Syriac abbreviation mark. Outside Syriac it turns the order of the text: `Refund 100 <U+070F> 200 - 900` is drawn as `Refund 100 900 - 200`. It is quiet only right before a Syriac letter, where it draws its line and the letter itself, which is seen, already sets the order.
- **U+FFFC**, the object replacement character. Never quiet: a text holds no object.
- **U+1D159**, the musical null notehead. Never quiet.
- **U+2800**, the blank braille pattern. Quiet when it is alone between two braille patterns that have dots: that is how braille writes the space between two words, and the reader sees the gap between the dots.

**A direction mark after a point.** The review of this change found an older way through: U+200E, U+200F and U+061C were quiet beside a Hebrew point or an Arabic vowel, whatever that stood on. `Refund 100 _<U+05C5><U+200F> 200 - 900` was drawn as `Refund 100 _900 - 200`, and the point was lost in the underscore. The mark is now quiet only right before a letter written from right to left, or right after one with its points.

**The search.** A throwaway script, not kept, in Chromium 159 (Playwright 1.63.0) on a Linux machine with 29 font families. It took every assigned character of Unicode 17 outside the table, but the private-use ones: 159377.

1. *What draws nothing.* Each character was drawn on a canvas at 24 pixels, alone and between `a` and `b`, and its pixels were counted. The ideographs and the Hangul syllables were drawn in the default font, the others also in a monospaced one and in a font that has a glyph for nearly every character.
2. *What turns the order.* Each character but the ideographs and the Hangul syllables was put in four short frames (`Refund 100 X 200 - 900` is one), and the place of each letter, digit and sign of the frame was read from the page. The faintest of those that turn the order were listed by their pixels.
3. *What this machine has no font for.* The names of the characters were searched for words such as blank, null, filler and invisible.

It found the four and no other unseen character that turns the order. What else it found empty is named below. Every character that Unicode says to leave undrawn (Default_Ignorable_Code_Point) is in the table.

**What stays out, by name.**

- The blanks (U+0020, U+00A0, U+2000 to U+200A, U+202F, U+205F, U+3000): honest texts hold them.
- U+13441 and U+13442, the full and the half blank of the Egyptian hieroglyphs. Their names say they are blank. No font of this machine draws them (it shows a box with their number), so what they look like was not seen. They take room and turn no order.
- Signs that join others or fill a place, and that a font made for their script may leave undrawn: U+16FE4, U+11A47, U+11A99, U+1107F, U+2D7F. Here each is a box or a small sign.
- Characters that came out empty here and that have a shape in the standard: U+3095, U+3096, U+3099, U+309A, U+309D to U+30A0, U+16910, U+1D9FF and 112 compatibility ideographs (U+F9EA, U+FACF to U+FAD1, U+FAD5 to U+FAD7, some of U+2F803 to U+2FA1D). The font that this machine picked for them is at fault, and a text may hold them.
- Small signs of the scripts written from right to left. They turn the order as any letter of those scripts does, and they are seen, but some are only a dot or two (U+109F6, U+109F7, U+FBB2 to U+FBB5, U+060D, U+0701 and U+0702 among them), and some look like common signs: U+05C3 like a colon, U+05C0 like a bar, U+05BE like a hyphen.
- The number signs of Arabic and Kaithi (U+0600 to U+0605, U+06DD, U+0890, U+0891, U+08E2, U+110BD, U+110CD): drawn, and they turned the order in none of the four frames.

**Known limits.**

- Refused though honest: braille, or a picture made of its patterns, with a blank at an edge or two in a row; music written with a null notehead; a text copied from a page with an image in it, which leaves U+FFFC.
- A direction mark beside a letter that the running Python does not know yet is refused.
- U+200B, U+200C and U+200D are still quiet beside a vowel sign of a script that uses them, whatever it stands on. The sign is seen and the order does not change.
- The words said near a blank braille pattern, U+FFFC or U+1D159 are joined (`pay<U+2800>now` is said as `paynow`). To say them apart could show a piece of a key.
- One font set and one browser were used. Another machine can draw a character empty that this one draws, and a sequence of characters was not searched, only one at a time.
- U+FFFC was a box in the page of this browser and nothing on its canvas: what a person sees depends on the program.

**Golden rows.** None. 0 model calls, 0 lab runs.
