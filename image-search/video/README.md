# Explainer video

- `satellite-search-explainer.mp4`: the video, 4 min 21 s, 1920x1080, captions in the picture, no sound. It follows Mike's outline of 26 December 2026: intro, land use example, the quarry question, how it works, the parts, cuGeo speed test, data sources, credits and links.
- `transcript.txt`: every caption and card, with times.
- `record.py`: records the real demo page in its own clean browser. `build.py`: turns the recordings into the video.
- `satellite-search-explainer-third-version-2026-12-26.mp4`: the video before this one (4 minutes), the same without the server's speed test. Its scripts, README and transcript are in git at commit `afc762b`.
- `satellite-search-explainer-second-version-2026-12-26.mp4`: the one before that. Its scripts, README and transcript are in `drafts/second-version-2026-12-26/`.
- `satellite-search-explainer-first-version-2026-12-26.mp4`: the first one, with `drafts/first-version-2026-12-26/`.
- `drafts/`: also earlier plans. Out of date where they differ from the video.

The recordings and the tools are in WSL, `/opt/demo-video`: `take3` for this version, except the two speed tests, which are links to `take2`, so keep that folder.

## Making it again

Close the demo page first if you record: a speed test makes its clicks wait. The page must be running on port 8770, and nothing else should use the GPU.

    V="/mnt/c/HeavyNemo Project/image-search/video"; P=/opt/demo-video/venv/bin/python
    export HOME=/opt/demo-video/home TMPDIR=/opt/demo-video/tmp
    $P "$V/record.py" /opt/demo-video/take4 outline
    $P "$V/record.py" /opt/demo-video/take4 speed 0 0
    $P "$V/record.py" /opt/demo-video/take4 speed 0 3
    $P "$V/build.py" /opt/demo-video/take4 /opt/demo-video/take4/out.mp4

To change only captions or cuts, edit `story()` and `cards()` in `build.py` and run its last line with `take3` and a new output folder, since it also writes `transcript.txt` beside the video. That takes about a minute and needs no GPU and no demo.

## Where the numbers come from

Captions read their numbers from the recording. "0.6 seconds" is the server's time for the recorded question (565 ms, from question to answer).
"HeavyDB did most of the work" is checked by `build.py`: cuGeo used 63 ms on the GPU in the recorded question, out of about half a second.
The card "The same test on a server" (added 27 December 2026) pairs the laptop's recorded run with the same test on AWS, read from `docs/results-aws-2026-12-27/speed-page-20261227-162329.json`. The medians of `bench.sh` were measured differently and are not used.
cuGeo was limited to 2 GB on the laptop. The server's limit was not recorded; the kit's default there is half the card. "About 4 to 10 times" is typed in, from `docs/RESULTS.md`: 4.1 in the kit's run, 10.1 in the benchmark with 4 GB.
Typed in by hand: the credits, the links, "on one laptop, with one run each", "November 2026" and the round "100,000".

## What the picture leaves out

The pages are real, but some things are hidden in the recording or covered in the video, so that no text is cut off and no two numbers disagree:
- rows and lines that would be half visible at the edge of the panel;
- on "Pick your parts", the block about cuGeo geometry. It has the times of an earlier run (15.2 s), which differ from the run in the video (21.5 s). The lines about other companies are further down and not shown;
- in the 100,000 test, about half a second after the measured time, while the page fetches the shapes. Its clock would run on past the result.

The pointer is drawn in afterwards, at the places that were really clicked.
