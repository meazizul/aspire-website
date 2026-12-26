"""
Find when each presenter sentence is heard in the listener's recording.

The listener's sound is not the live talk: descriptions are inserted and the
talk is then played a little faster, so the script's own timing no longer
applies. A speech recognizer (faster-whisper, on this computer) listens to the
recording and gives a time for every word; the known script is matched to
those words, so the captions carry the script's exact text and the
recording's real timing.

    python align.py rec_dir     # reads heard.wav + recording.json, writes captions.json

It also reports how much of the script was found in the recording, which is a
check that nothing the presenter said was lost.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np


def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def main(rec_dir: Path) -> None:
    rec = json.loads((rec_dir / "recording.json").read_text())
    with wave.open(str(rec_dir / "heard.wav")) as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    from scipy.signal import resample_poly
    x = resample_poly(pcm.astype(np.float32) / 32768.0, 16000, sr).astype(np.float32)

    says = [e for e in rec["events"] if e["e"] == "say"]
    saids = [e for e in rec["events"] if e["e"] == "said"]
    spoken = [dict(who="aspire", slide=a["slide"], text=a["text"], start=a["at"], end=b["at"])
              for a, b in zip(says, saids)]

    # the stretches in between are the presenter
    edges = [0.0]
    for s in spoken:
        edges += [s["start"], s["end"]]
    edges.append(len(x) / 16000)
    stretches = list(zip(edges[0::2], edges[1::2]))

    from faster_whisper import WhisperModel
    model = WhisperModel("small.en", device="cpu", compute_type="int8")
    heard = []                                           # (word, start, end)
    for lo, hi in stretches:
        piece = x[int(lo * 16000):int(hi * 16000)]
        if len(piece) < 4000 or np.abs(piece).max() < 0.01:
            continue
        segs, _ = model.transcribe(piece, language="en", beam_size=5, vad_filter=False,
                                   condition_on_previous_text=False, word_timestamps=True)
        for s in segs:
            for wd in s.words or []:
                if norm(wd.word):
                    heard.append((norm(wd.word), lo + wd.start, lo + wd.end))

    lines = rec["presenter"]
    script = []                                          # (word, line index)
    for i, l in enumerate(lines):
        script += [(norm(w), i) for w in l["text"].split() if norm(w)]
    sm = difflib.SequenceMatcher(a=[w for w, _ in script], b=[w for w, _, _ in heard], autojunk=False)
    first, last, found = {}, {}, 0
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            li = script[blk.a + k][1]
            _, s, e = heard[blk.b + k]
            first.setdefault(li, s)
            last[li] = e
            found += 1

    caps = []
    for i, l in enumerate(lines):
        if i not in first:
            print("not found in the recording:", l["text"])
            continue
        caps.append(dict(who="presenter", text=l["text"], start=round(first[i], 2), end=round(last[i], 2)))
    caps += [dict(s, start=round(s["start"], 2), end=round(s["end"], 2)) for s in spoken]
    caps.sort(key=lambda c: c["start"])
    # a caption never runs into the next one
    for a, b in zip(caps, caps[1:]):
        a["end"] = round(min(max(a["end"], a["start"] + 0.6), b["start"] - 0.02), 2)
    (rec_dir / "captions.json").write_text(json.dumps(caps, indent=1))
    print(f"script words found in the recording: {found} of {len(script)} "
          f"({100 * found / len(script):.1f}%)")
    print("heard, in order:", " ".join(w for w, _, _ in heard))
    for c in caps:
        print(f"{c['start']:7.2f} {c['end']:7.2f}  {c['who']:9s} {c['text']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
