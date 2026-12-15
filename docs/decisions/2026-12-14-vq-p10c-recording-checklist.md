## 2026-12-14: The recording checklist, version 1, written from a reading of the maintainer's raw recordings (VQ-P10c; issue #1066)

**Status.** Built. It runs beside VQ-P10a and VQ-P10b and shares no file of their own with them.

**Context.** Issue #1066 asks for a checklist of what to check before recording a video, shown where the person starts a video, with each item written
from a fault that actually occurred in the maintainer's own raw recordings, as a lesson with no project data. It is advice: nothing is checked or
refused by it.

**The reading.** Five raw recordings, measured on the maintainer's computer with the renderer's `analyse` (the face box and the framing) and with the
loudness and noise measures. The recordings and their figures stay in the maintainer's project; only these counts and ranges are written here.
- Faults found: the face off the centre of the frame in 2 of 5; the hands in the caption band in 2 of 5; a busy background right behind the head in
  5 of 5; a dim face in 5 of 5 (the face's luma 104 to 121 of 255, and up to 14% of the frame crushed to black in one).
- Measured with no fault: all five in portrait, 1080x1920, with no rotation; integrated loudness -17 to -15 LUFS; true peak about -1.3 dBFS, with no
  clipping; room noise about -53 dB, about 37 dB under the voice; the face brighter than the background in every recording, so no backlight.

**The items** (approved by the maintainer on 2026-12-14, in Portuguese; the English below is the phrase table's):
1. Face in the centre of the frame: the zoom and the cards are placed from the face, and a face in a corner loses room to them.
2. Hands above the chest: the caption band sits just below the face, and gestures there compete with the text.
3. A plain background right behind the head: cards and captions come in over the background, and full shelves compete with them.
4. Strong light on the face, from the front: a dark face gets even darker under a colour filter and under the social networks' compression.

The first wording of item 2 spoke of the bottom quarter of the frame. In code the captions sit in the band below the face box down to row 1560 of 1920
(`zones.caption_bottom`, rows 1198 to 1560 with the default face box); the bottom quarter starts at row 1440, and the rows under 1560 are left to the
apps' interface. The maintainer's corrected wording, "just below the face", is the one in the phrase table, and its advice holds for the whole band.

**What is not an item, and why.** The issue named examples of faults (clipping, room noise, a backlit face, a phone held sideways, a face cut at the
chin). The reading did not find them: the loudness, the peak and the room noise were within bounds, the face was brighter than the background, and
every recording was upright portrait. An item names a fault that occurred, so none of these is one. A fault found in a later recording becomes an item
and raises the version.

**The version.** The list is version 1. A change of an item's text, of the list or of its order raises `CHECKLIST_VERSION` in
`runtime/ops_media_checklist.py`; a test pins the hash of the items in both languages to the version, so a change without a raise fails.

**Where it shows.**
- The page: the Videos section, above the upload, as a folded block. It is open while the project has started no video (no recording of the media list
  has a task) and folded after; nothing is stored in the browser, and after the first decision the person's own toggle wins for as long as the page lives.
  A raise of the version does not open it again on the page; the messaging app announces the new version where it matters most, on the phone.
- The messaging app: sent once per sender and version when a listed sender whose profile holds `media-phone` starts a video, before the video runs. It is
  sent inside `Videos.start`, in the job, before `video-phone-start` runs, the one place both the file path and the Drive-link path start a video; a
  failure is logged without the sender and never stops the video. The record is one store cursor per sender in the project's store, named by a hash of the
  sender's key and written only after the send succeeded, so a failed or deferred send is tried again with the next video; two videos started at the same
  moment may both send it (accepted: it is advice). It is once per sender, project and version, so a sender listed in two projects gets it once in each.
  It is one fixed sentence of the phrase table sent to that sender's own chat, as the other sentences of a phone video: no word of a recording or a post,
  no approval, no consent word and no new limit.
- The terminal: `video-checklist` prints it (version, title, items, advice, and the text as lines).

**Names.** The spec named the phrase part `p10`; it is `vq-p10c`, so that VQ-P10b's phrases go in a file of their own (two packages never edit one
part file). Three short frame sentences around the items (the title, the advice line and the message) are new words and are reviewed with the table.

**Decided by.** The items: the maintainer, 2026-12-14. Where the page opens it, where the messaging app sends it, where its record is kept, the level and
the verify call, and the frame sentences: the supervisor, 2026-12-14, on the recommended answers of the task. The wording of item 2: the maintainer,
2026-12-14.
