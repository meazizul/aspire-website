"""
Build the demonstration video from a recording of the running system.

    python render.py rec_dir out.mp4 [poster.jpg]

rec_dir holds heard.wav and recording.json (what one listener received while
the made-up talk in talk.py ran through ASPIRE) and captions.json (align.py).
The sound of the main part is that recording, untouched apart from overall
loudness. The picture shows the slide that was on screen at each moment, who
is speaking, the words, and how far the listener is behind live, all taken
from the recording. Only the short opening and closing narration is added.

Needs Pillow, numpy, kokoro-onnx (for the narration) and ffmpeg.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import talk as talk_mod                                            # noqa: E402

W, H, FPS = 1920, 1080, 30
SR = 24000
BG = (16, 12, 8)
SURFACE = (27, 22, 17)
INK = (248, 248, 255)
INK2 = (217, 217, 224)
MUTED = (169, 169, 180)
LINE = (58, 50, 42)
BLUE = (0, 90, 238)
BRAND = (91, 147, 255)
AMBER = (237, 159, 16)
RED = (232, 72, 60)

INTRO = ("This is Aspire, running on a short sample talk. You will hear two voices: "
         "the presenter, and Aspire, describing each new slide in the presenter's next pause.")
OUTRO = "That was Aspire. Every slide, spoken, live. Learn more at aspire live, dot I O."
NARRATOR = "af_heart"       # ASPIRE's own voice, at normal speed, opens and closes the video
NOTE = ("Recorded from the running system. The talk, the presenter's voice "
        "and every figure in it were made up for this demonstration.")

SLIDE_BOX = (64, 128, 1216, 684)          # x, y, w, h
CAP_BOX = (64, 836, 1216, 196)
PANEL = (1328, 128, 528, 904)


def font(size: int, weight: str = "regular"):
    idx = {"regular": 0, "bold": 1, "medium": 10}[weight]
    try:
        return ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", size, index=idx)
    except OSError:
        return talk_mod.font(size, weight != "regular")


def wrap(d: ImageDraw.ImageDraw, text: str, f, width: int, max_lines: int = 99):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines[-1] and d.textlength(lines[-1] + "…", font=f) > width:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def logo(d: ImageDraw.ImageDraw, x: int, y: int, s: float) -> None:
    """The ASPIRE mark (same shapes as site/assets/logo.svg), s = pixels per SVG unit."""
    def r(a, b, w, h, rad, fill):
        d.rounded_rectangle([x + a * s, y + b * s, x + (a + w) * s, y + (b + h) * s], radius=rad * s, fill=fill)
    r(4, 10, 56, 44, 10, BLUE)
    for a, b, h, col in ((12, 30, 12, INK), (21, 24, 24, INK), (30, 18, 36, AMBER), (39, 22, 28, INK), (48, 28, 16, INK)):
        r(a, b, 5, h, 2.5, col)


def say(text: str, voice: str) -> np.ndarray:
    from kokoro_onnx import Kokoro
    m = os.environ.get("KOKORO_MODEL_DIR", os.path.expanduser("~/Projects/aspire-main/models/kokoro")) + "/"
    k = say.k = getattr(say, "k", None) or Kokoro(m + "kokoro-v1.0.onnx", m + "voices-v1.0.bin")
    s, sr = k.create(text, voice=voice, speed=1.0, lang="en-us")
    assert sr == SR
    s = np.asarray(s, np.float32)
    nz = np.where(np.abs(s) > 0.01)[0]
    return s[max(0, nz[0] - 240):nz[-1] + 2400]


def card(title_lines, sub_lines, note: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    logo(d, 150, 150, 2.4)
    d.text((330, 196), "ASPIRE", font=font(84, "bold"), fill=INK)
    y = 400
    for t in title_lines:
        d.text((150, y), t, font=font(92, "medium"), fill=INK)
        y += 116
    y += 30
    for t in sub_lines:
        d.text((150, y), t, font=font(46), fill=INK2)
        y += 66
    d.line([150, H - 170, W - 150, H - 170], fill=LINE, width=2)
    for i, ln in enumerate(wrap(d, note, font(30), W - 300)):
        d.text((150, H - 140 + i * 42), ln, font=font(30), fill=MUTED)
    return img


class Main:
    """The middle of the video: one frame for any moment of the recording."""

    def __init__(self, rec: dict, caps: list, heard: np.ndarray):
        self.rec, self.caps = rec, caps
        slides = talk_mod.talk()
        x, y, w, h = SLIDE_BOX
        self.bases = []
        for s in slides:
            img = Image.new("RGB", (W, H), BG)
            d = ImageDraw.Draw(img)
            logo(d, 60, 30, 1.0)
            d.text((136, 40), "ASPIRE", font=font(40, "bold"), fill=INK)
            d.text((300, 50), "demonstration on a sample talk", font=font(28), fill=MUTED)
            d.text((x, y - 36), "ON SCREEN IN THE ROOM", font=font(22, "medium"), fill=MUTED)
            d.text((PANEL[0], y - 36), "WHAT A BLIND LISTENER HEARS", font=font(22, "medium"), fill=MUTED)
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
            img.paste(s.image.resize((w, h), Image.LANCZOS), (x, y), mask)
            d.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=16, outline=LINE, width=2)
            self.bases.append(img)
        self.slide_at = [s["live_at"] for s in rec["slides"]]
        self.st_t = np.array([s["at"] for s in rec["states"]])
        self.st_b = np.array([s["behind"] for s in rec["states"]])
        self.st_r = np.array([s["rate"] for s in rec["states"]])
        self.desc = [c for c in caps if c["who"] == "aspire"]
        # loudness of the recording, 100 values a second, for the moving bars
        n = len(heard) // 240
        env = np.sqrt((heard[:n * 240].astype(np.float32).reshape(n, 240) ** 2).mean(axis=1))
        self.env = np.clip(env / (np.percentile(env, 97) + 1e-6), 0, 1) ** 0.7

    def frame(self, t: float) -> Image.Image:
        cur = max(i for i, a in enumerate(self.slide_at) if a <= t or i == 0)
        img = self.bases[cur].copy()
        d = ImageDraw.Draw(img)
        cap = next((c for c in self.caps if c["start"] <= t <= c["end"] + 0.25), None)
        speaking = next((c for c in self.desc if c["start"] <= t <= c["end"]), None)
        behind = float(np.interp(t, self.st_t, self.st_b))
        if speaking:                                    # exact: the description holds the talk
            behind = max(behind, 0.0)
        rate = float(self.st_r[min(len(self.st_r) - 1, np.searchsorted(self.st_t, t))])

        # ── words under the slide ────────────────────────────────────────────
        x, y, w, h = CAP_BOX
        is_a = bool(cap and cap["who"] == "aspire")
        d.rounded_rectangle([x, y, x + w, y + h], radius=16, fill=SURFACE,
                            outline=AMBER if is_a else LINE, width=3 if is_a else 2)
        if cap:
            tag = "ASPIRE  ·  slide description" if is_a else "PRESENTER"
            d.text((x + 28, y + 18), tag, font=font(22, "bold"), fill=AMBER if is_a else BRAND)
            f = font(36 if is_a else 40, "medium" if is_a else "regular")
            lines = wrap(d, cap["text"], f, w - 56, 3)
            for i, ln in enumerate(lines):
                d.text((x + 28, y + 54 + i * (44 if is_a else 50)), ln, font=f, fill=INK)

        # ── the listener's side ──────────────────────────────────────────────
        px, py, pw, ph = PANEL
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=20, fill=BG, outline=BLUE, width=3)
        d.text((px + 32, py + 28), "Listening on a phone", font=font(32, "medium"), fill=INK)
        d.rounded_rectangle([px + pw - 122, py + 26, px + pw - 32, py + 66], radius=20, outline=RED, width=2)
        if int(t * 1.25) % 2 == 0:
            d.ellipse([px + pw - 110, py + 39, px + pw - 96, py + 53], fill=RED)
        d.text((px + pw - 88, py + 33), "LIVE", font=font(22, "bold"), fill=INK)

        # moving bars: the last few seconds of sound, amber while ASPIRE speaks
        bx, by, bw_, bh = px + 32, py + 96, pw - 64, 130
        nb, step = 58, 0.07
        for j in range(nb):
            tt = t - (nb - 1 - j) * step
            k = int(tt * 100)
            v = float(self.env[max(0, k - 6):k + 1].max()) if k > 0 and k < len(self.env) else 0.0
            col = AMBER if any(c["start"] <= tt <= c["end"] for c in self.desc) else INK2
            hh = max(4, v * bh)
            cx = bx + j * (bw_ / nb)
            d.rounded_rectangle([cx, by + (bh - hh) / 2, cx + 5, by + (bh + hh) / 2], radius=2, fill=col)

        yy = by + bh + 30
        d.text((px + 32, yy), "NOW HEARING", font=font(20, "bold"), fill=MUTED)
        if speaking:
            d.text((px + 32, yy + 30), "ASPIRE", font=font(54, "bold"), fill=AMBER)
            sub = f"describing slide {speaking['slide']} in a pause"
        else:
            d.text((px + 32, yy + 30), "The presenter", font=font(54, "bold"), fill=INK)
            sub = (f"played at {rate:.1f}× to catch up" if behind > 0.45 and rate > 1.04
                   else "live, at normal speed")
        d.text((px + 32, yy + 100), sub, font=font(28), fill=INK2)

        yy += 170
        d.line([px + 32, yy, px + pw - 32, yy], fill=LINE, width=2)
        d.text((px + 32, yy + 24), "BEHIND LIVE", font=font(20, "bold"), fill=MUTED)
        shown = round(behind * 5) / 5 if behind >= 0.35 else 0.0
        num = f"{shown:.1f}"
        d.text((px + 32, yy + 52), num, font=font(84, "bold"), fill=INK)
        nw = d.textlength(num, font=font(84, "bold"))
        d.text((px + 44 + nw, yy + 100), "seconds", font=font(30), fill=INK2)
        gy = yy + 160
        d.rounded_rectangle([px + 32, gy, px + pw - 32, gy + 16], radius=8, fill=SURFACE)
        fill_w = (pw - 64) * min(1.0, behind / 10.0)
        if fill_w > 6:
            d.rounded_rectangle([px + 32, gy, px + 32 + fill_w, gy + 16], radius=8, fill=AMBER)

        yy = gy + 46
        d.line([px + 32, yy, px + pw - 32, yy], fill=LINE, width=2)
        d.text((px + 32, yy + 24), "SLIDES DESCRIBED", font=font(20, "bold"), fill=MUTED)
        yy += 62
        f = font(24)
        for c in [c for c in self.desc if c["start"] <= t][-2:]:    # the two most recent fit
            now = speaking is c
            body = c["text"].split(". ", 1)[1] if ". " in c["text"] else c["text"]
            d.text((px + 32, yy), f"Slide {c['slide']}", font=font(24, "bold"), fill=AMBER if now else INK)
            for i, ln in enumerate(wrap(d, body, f, pw - 64, 2)):
                d.text((px + 32, yy + 32 + i * 30), ln, font=f, fill=INK2 if now else MUTED)
            yy += 104
        return img


def main(rec_dir: Path, out: Path, poster: Path | None) -> None:
    rec = json.loads((rec_dir / "recording.json").read_text())
    caps = json.loads((rec_dir / "captions.json").read_text())
    with wave.open(str(rec_dir / "heard.wav")) as w:
        assert w.getframerate() == SR
        heard = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)

    t0 = max(0.0, rec["talk_started"] - 0.8)
    t1 = min(len(heard) / SR, max(c["end"] for c in caps) + 1.6)
    intro, outro = say(INTRO, NARRATOR), say(OUTRO, NARRATOR)
    peak = np.abs(heard).max() / 32768.0
    gain = min(1.0, 0.85 * peak / max(1e-6, np.abs(intro).max()))  # narration no louder than the talk
    intro_s = len(intro) / SR + 1.2
    main_s = t1 - t0
    outro_s = len(outro) / SR + 2.2
    fade = 0.5

    def pad(x, seconds):
        return np.concatenate([x, np.zeros(max(0, int(seconds * SR) - len(x)), np.float32)])
    audio = np.concatenate([
        pad(np.concatenate([np.zeros(int(0.5 * SR), np.float32), intro * gain]), intro_s),
        heard[int(t0 * SR):int(t1 * SR)].astype(np.float32) / 32768.0,
        pad(np.concatenate([np.zeros(int(0.7 * SR), np.float32), outro * gain]), outro_s),
    ])
    wav = rec_dir / "video_audio.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())

    c_in = card(["A live talk, the way", "a blind listener hears it"],
                ["Two voices: the presenter, and ASPIRE describing",
                 "each new slide in the presenter's next pause."], NOTE)
    c_out = card(["Every slide, spoken. Live."], ["aspirelive.io"], NOTE)
    m = Main(rec, caps, heard)

    total = intro_s + main_s + outro_s
    n = int(round(total * FPS))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
           "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("DEMO_CRF", "21"),
           "-pix_fmt", "yuv420p", "-g", str(FPS * 4), "-movflags", "+faststart",
           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
           "-shortest", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    first_main = m.frame(t0)
    last_main = m.frame(t1 - 1 / FPS)
    for i in range(n):
        t = i / FPS
        if t < intro_s - fade:
            img = c_in
        elif t < intro_s:
            img = Image.blend(c_in, first_main, (t - (intro_s - fade)) / fade)
        elif t < intro_s + main_s:
            img = m.frame(t0 + t - intro_s)
        elif t < intro_s + main_s + fade:
            img = Image.blend(last_main, c_out, (t - intro_s - main_s) / fade)
        else:
            img = c_out
        ff.stdin.write(img.tobytes())
        if i % 300 == 0:
            print(f"  {t:6.1f} of {total:.1f} s", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed")
    if poster:
        p = next(c for c in caps if c["who"] == "aspire" and c["slide"] == 2)
        m.frame(p["start"] + 3.0).resize((1280, 720), Image.LANCZOS).save(poster, quality=88)

    # times in the finished video, for the page's transcript and chapter list
    shift = intro_s - t0
    info = dict(seconds=round(total, 1), intro=INTRO, outro=OUTRO, note=NOTE,
                main_starts=round(intro_s, 2),
                captions=[dict(c, start=round(c["start"] + shift, 2), end=round(c["end"] + shift, 2)) for c in caps])
    (rec_dir / "video.json").write_text(json.dumps(info, indent=1))
    print(f"wrote {out}  {total:.1f} s  {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
