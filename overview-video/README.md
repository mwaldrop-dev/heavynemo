# Overview video, both scenarios (2026-12-28)
Version 2 is 2:36, 1920x1080, captions, no sound. Replays saved runs from the combined page (../showcase).
To change it: put this folder's files beside a copy of showcase named `page`, serve the parent on 127.0.0.1:8123,
edit captions and timings in `SC` in film.html, then run `node render.mjs PORT START END out.mp4` (split into ranges and join with ffmpeg concat).
Needs Chrome, Node 22 and ffmpeg. No GPU. About 3 minutes on 4 cores.
Page header, footer, record ids and the coast section are hidden in the recording to make text larger.

Version 2 (2026-12-28): 156 s, adds the "agents" scene (83 to 115 s). film.html is the version 2 source.
