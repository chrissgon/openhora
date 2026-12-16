# speech-public-domain.mp3

A 14.6 second mono speech clip, used only by the audio tests (`providers/fetcher/tests/fetcher_audio_kit.py`) as the voice of a synthetic mix.

- Recording: "Zimmermann Telegram", read by Nicholi Volta for LibriVox (a short non-fiction collection), a text of 1917 by Arthur Zimmermann.
- Source file: https://upload.wikimedia.org/wikipedia/commons/0/0d/Librivox_-_Zimmermann_Telegram.mp3 (1,397,776 bytes, sha256 `a2aac78bbf7dc49eca5ff51f80a20d9220fde88a3b52f4c8830982ccfb689745`).
- Page that states the licence: https://commons.wikimedia.org/wiki/File:Librivox_-_Zimmermann_Telegram.mp3, where the file is marked "Creative Commons Public Domain Dedication" (CC0), as the metadata Wikimedia Commons serves for it says.
- Downloaded on 2026-12-14, once, from the URL above.
- This file is the stretch from 3.0 s to 17.6 s of the source, cut without re-encoding (`ffmpeg -ss 3.0 -t 14.6 -i <source> -c copy -map_metadata -1 -write_xing 0 -id3v2_version 0`), 234,057 bytes, sha256 `f3fd8a06a1c57e810f5526f37f2fa251b18a1165f64a45aa919584ceb90e8fe7`.
- A person's voice recorded by a volunteer and released to the public domain; no recording of a project of this repository's users, and no synthetic speech.
