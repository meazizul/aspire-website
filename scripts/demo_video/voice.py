"""
Speak the presenter's sentences for the demonstration video.

Uses Chatterbox (Resemble AI, MIT license), an open voice model that runs on
this computer, with the model's own built-in voice: no person's voice is
copied. Every sentence is spoken whole, several times; a speech recognizer
checks that each take says exactly the sentence, and of those the take with
the calmest steady pace is kept. Clips go to voice/ as 24 kHz mono WAV, where
talk.py finds them.

    python voice.py            # all sentences of talk.py
    python voice.py --takes 6  # more takes to choose from

Needs its own environment (it pins its own torch):
    python3.13 -m venv .venv-voice && .venv-voice/bin/pip install chatterbox-tts==0.1.7 faster-whisper
The first run downloads the model, about 3.2 GB, from Hugging Face.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import talk as talk_mod                                            # noqa: E402

SR = 24000
MIN_PAUSE_S = 0.40        # a pause inside a sentence (at a comma) is at least this long,
                          # so a slide description has somewhere to go
EXAGGERATION = 0.5        # the model's defaults: a calm, even delivery
CFG_WEIGHT = 0.5


SAME_SOUND = {"road": "rode"}      # the recognizer cannot tell these apart by ear


def words(text: str):
    out = [w for w in (re.sub(r"[^a-z0-9']", "", x.lower()).replace("'", "") for x in text.split()) if w]
    return [SAME_SOUND.get(w, w) for w in out]


def frames_rms(x: np.ndarray, n: int = 240) -> np.ndarray:
    k = len(x) // n
    return np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-12)


def quiet_runs(x: np.ndarray, min_s: float):
    """(start, end) sample positions of stretches with no speech."""
    r = frames_rms(x)
    thr = max(0.004, 0.06 * np.percentile(r, 95))
    q = r < thr
    runs, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * 240 / SR >= min_s:
                runs.append((i * 240, j * 240))
            i = j
        else:
            i += 1
    return runs


def tidy(x: np.ndarray) -> np.ndarray:
    """Cut the quiet before and after, and give short inner pauses a minimum length."""
    r = frames_rms(x)
    thr = max(0.004, 0.06 * np.percentile(r, 95))
    loud = np.where(r >= thr)[0]
    a = max(0, loud[0] * 240 - int(0.03 * SR))
    b = min(len(x), (loud[-1] + 1) * 240 + int(0.10 * SR))
    x = x[a:b].copy()
    fade = int(0.03 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    out, pos = [], 0
    for s, e in quiet_runs(x, 0.12):
        if s < 0.2 * SR or e > len(x) - 0.2 * SR:
            continue
        need = int(MIN_PAUSE_S * SR) - (e - s)
        out.append(x[pos:e])
        if need > 0:                                   # repeat the quietest part of the pause
            mid = x[s + (e - s) // 4:e - (e - s) // 4]
            reps = int(np.ceil(need / max(1, len(mid))))
            out.append(np.tile(mid, reps)[:need] * 0.6)
        pos = e
    out.append(x[pos:])
    return np.concatenate(out)


def level(x: np.ndarray, target: float = 0.085) -> np.ndarray:
    r = frames_rms(x)
    active = r[r > 0.25 * np.percentile(r, 95)]
    g = target / max(1e-6, float(np.sqrt((active ** 2).mean())))
    return np.clip(x * min(g, 0.95 / max(1e-6, np.abs(x).max())), -1, 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--takes", type=int, default=4)
    ap.add_argument("--only", type=int, nargs="*", help="sentence numbers to redo (1-based)")
    args = ap.parse_args()

    import torch
    from chatterbox.tts import ChatterboxTTS
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = ChatterboxTTS.from_pretrained(device=device)
    assert model.sr == SR, model.sr
    asr = WhisperModel("small.en", device="cpu", compute_type="int8")

    sentences = [s for sl in talk_mod.talk() for s, _ in sl.lines]
    talk_mod.VOICE_DIR.mkdir(exist_ok=True)
    log_path = talk_mod.VOICE_DIR / "voice.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    takes = {}
    for n, text in enumerate(sentences, 1):
        if args.only and n not in args.only:
            continue
        want = words(text)
        good = []
        for k in range(args.takes):
            seed = 1000 * n + k + int(log.get(text, {}).get("redo", 0)) * 100
            torch.manual_seed(seed)
            wav = model.generate(text, exaggeration=EXAGGERATION, cfg_weight=CFG_WEIGHT)
            x = wav.squeeze().detach().cpu().numpy().astype(np.float32)
            x = tidy(x)
            segs, _ = asr.transcribe(resample_poly(x, 2, 3).astype(np.float32), language="en",
                                     beam_size=5, vad_filter=False, condition_on_previous_text=False)
            got = words(" ".join(s.text for s in segs))
            ratio = difflib.SequenceMatcher(a=want, b=got, autojunk=False).ratio()
            secs = len(x) / SR
            longest = max([(e - s) / SR for s, e in quiet_runs(x, 0.12)] or [0.0])
            ok = len(got) == len(want) and ratio >= 0.9 and longest < 1.2
            print(f"  {n:2d}.{k} seed {seed}: {secs:5.2f} s  {len(text) / secs:4.1f} ch/s  match {ratio:.2f}"
                  f"  longest pause {longest:.2f}  {'ok' if ok else 'NO: ' + ' '.join(got)}", flush=True)
            if ok:
                good.append(dict(seed=seed, x=x, rate=len(text) / secs, ratio=ratio))
        takes[text] = good
        if not good:
            print(f"  !! no usable take for sentence {n}: {text}", flush=True)

    rates = [t["rate"] for g in takes.values() for t in g]
    mid = float(np.percentile(rates, 30)) if rates else 0.0   # a presenter's pace: the calmer takes
    print(f"pace aimed for: {mid:.1f} characters a second")
    for text, good in takes.items():
        if not good:
            continue
        best = min(good, key=lambda t: (round(1 - t["ratio"], 2), abs(t["rate"] - mid)))
        x = level(best["x"])
        with wave.open(str(talk_mod.clip_path(text)), "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
        log[text] = dict(log.get(text, {}), seed=best["seed"], seconds=round(len(x) / SR, 2),
                         rate=round(best["rate"], 1), file=talk_mod.clip_path(text).name)
        print(f"kept seed {best['seed']}  {len(x) / SR:5.2f} s  {text}")
    log_path.write_text(json.dumps(log, indent=1))
    missing = [s for s in sentences if not talk_mod.clip_path(s).exists()]
    print("missing:", missing or "none")


if __name__ == "__main__":
    main()
