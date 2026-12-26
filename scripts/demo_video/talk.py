"""
The made-up talk used for the demonstration video.

Four slides drawn with PIL and a presenter script. Nothing here is a real
talk, a real city or real data: "Riverton" and every figure are invented so
that no lecture, speaker or study participant is recorded. The presenter
points at things without naming them ("this district", "right here"), which
is exactly what leaves a blind listener behind.

    python talk.py out_dir      # writes slide1.png ... slide4.png to look at
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080

NAVY = (16, 42, 92)
INK = (28, 32, 40)
GREY = (104, 112, 124)
LINE = (214, 219, 228)
BLUE = (0, 90, 238)
AMBER = (237, 159, 16)
TEAL = (20, 140, 130)
PLUM = (130, 84, 170)
PAPER = (250, 250, 252)


def font(size: int, bold: bool = False):
    names = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if bold
             else ["/System/Library/Fonts/Supplemental/Arial.ttf"])
    names += ["/System/Library/Fonts/Helvetica.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _base(title: str, number: int) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=BLUE)
    d.text((110, 78), title, font=font(74, True), fill=NAVY)
    d.line([110, 190, W - 110, 190], fill=LINE, width=3)
    d.text((110, H - 70), "Riverton Bike Share", font=font(28), fill=GREY)
    d.text((W - 150, H - 70), str(number), font=font(28), fill=GREY)
    return img, d


def slide_title() -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 36, H], fill=AMBER)
    d.text((150, 330), "Riverton Bike Share", font=font(120, True), fill="white")
    d.text((150, 490), "What we learned in year one", font=font(68), fill=(206, 220, 246))
    d.line([150, 620, 760, 620], fill=AMBER, width=6)
    d.text((150, 660), "Annual review, December 2026", font=font(44), fill=(206, 220, 246))
    return img


def slide_districts() -> Image.Image:
    img, d = _base("Rides by district, 2026", 2)
    data = [("University", 52, AMBER), ("Downtown", 41, BLUE), ("Harbor", 17, PLUM)]
    x0, base_y, bw, gap, scale = 380, 880, 270, 190, 11.2
    right = x0 + 3 * (bw + gap) - gap + 60
    for v in (10, 20, 30, 40, 50):
        y = base_y - v * scale
        d.line([x0 - 60, y, right, y], fill=LINE, width=2)
        d.text((x0 - 150, y - 20), f"{v}k", font=font(32), fill=GREY)
    d.line([x0 - 60, base_y, right, base_y], fill=INK, width=4)
    for i, (name, v, col) in enumerate(data):
        x = x0 + i * (bw + gap)
        top = base_y - v * scale
        d.rectangle([x, top, x + bw, base_y], fill=col)
        label = f"{v},000"
        tw = d.textlength(label, font=font(52, True))
        d.text((x + (bw - tw) / 2, top - 72), label, font=font(52, True), fill=INK)
        tw = d.textlength(name, font=font(42))
        d.text((x + (bw - tw) / 2, base_y + 22), name, font=font(42), fill=INK)
    return img


def slide_months() -> Image.Image:
    img, d = _base("Rides per month, 2026", 3)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    vals = [5.2, 5.9, 8.1, 11.4, 15.0, 18.6, 21.4, 19.8, 14.2, 9.6, 6.3, 4.9]
    x0, x1, base_y, scale = 260, 1760, 900, 28.0
    for v in (5, 10, 15, 20):
        y = base_y - v * scale
        d.line([x0, y, x1, y], fill=LINE, width=2)
        d.text((x0 - 110, y - 20), f"{v}k", font=font(32), fill=GREY)
    d.line([x0, base_y, x1, base_y], fill=INK, width=4)
    step = (x1 - x0 - 80) / 11
    pts = [(x0 + 40 + i * step, base_y - v * scale) for i, v in enumerate(vals)]
    d.line(pts, fill=BLUE, width=9, joint="curve")
    for (x, y), m in zip(pts, months):
        d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=BLUE)
        tw = d.textlength(m, font=font(34))
        d.text((x - tw / 2, base_y + 20), m, font=font(34), fill=INK)
    px, py = pts[6]
    d.ellipse([px - 20, py - 20, px + 20, py + 20], outline=AMBER, width=7)
    d.text((px + 44, py - 62), "Peak: July, 21,400 rides", font=font(44, True), fill=INK)
    d.text((pts[0][0] - 20, pts[0][1] - 70), "5,200", font=font(36), fill=GREY)
    d.text((pts[11][0] - 60, pts[11][1] - 70), "4,900", font=font(36), fill=GREY)
    return img


def slide_plan() -> Image.Image:
    img, d = _base("Plan for 2027", 4)
    items = [("1", "40 new stations", BLUE),
             ("2", "300 electric bikes", TEAL),
             ("3", "Half-price winter pass", PLUM)]
    for i, (n, text, col) in enumerate(items):
        y = 270 + i * 150
        d.ellipse([130, y, 220, y + 90], fill=col)
        tw = d.textlength(n, font=font(52, True))
        d.text((175 - tw / 2, y + 16), n, font=font(52, True), fill="white")
        d.text((270, y + 12), text, font=font(60), fill=INK)
    d.rounded_rectangle([130, 760, W - 130, 920], radius=24, fill=(255, 244, 220), outline=AMBER, width=5)
    d.text((180, 802), "Target: 200,000 rides in 2027", font=font(62, True), fill=INK)
    return img


@dataclass
class Slide:
    name: str
    image: Image.Image
    # (sentence, quiet seconds after it). The slide changes, the presenter
    # carries straight on, and the pauses between sentences are where a
    # description can go.
    lines: List[Tuple[str, float]] = field(default_factory=list)
    lead_s: float = 1.2      # slide is up this long before the presenter speaks
    tail_s: float = 1.2      # and this long after the last sentence

    @property
    def narration(self) -> str:
        return " ".join(s for s, _ in self.lines)


def talk() -> List[Slide]:
    return [
        Slide("title", slide_title(), [
            ("Good afternoon everyone, and thank you for joining.", 0.95),
            ("Today I want to walk you through our first year.", 1.3),
            ("We will look at where people rode, how the year unfolded, and what we are planning next.", 0.95),
            ("I will keep it short, so there is time for questions.", 1.2),
        ], lead_s=1.5, tail_s=1.6),
        Slide("districts", slide_districts(), [
            ("So, let's start with where people rode.", 0.95),
            ("Take a look at this chart.", 1.4),
            ("As you can see, this district is far ahead of the others, and this one over here is well behind.", 0.95),
            ("We think that gap comes down to one thing: how close the stations are to each other.", 0.95),
            ("Where the next station is a short walk away, people ride.", 0.95),
            ("Where it is a long walk, they take the car.", 0.95),
            ("So that is the first lesson of the year.", 1.2),
        ], tail_s=1.6),
        Slide("months", slide_months(), [
            ("Now look at how the year unfolded.", 0.95),
            ("This is rides per month.", 1.4),
            ("The shape of this line is what surprised us most.", 0.95),
            ("It climbs steadily, peaks right here in the middle, and then falls away faster than we expected.", 0.95),
            ("By the end of the year, we are back where we started.", 0.95),
            ("So the weather matters far more than we had assumed.", 0.95),
            ("And that shapes everything we do next.", 1.2),
        ], tail_s=1.6),
        Slide("plan", slide_plan(), [
            ("Which brings me to the plan for next year.", 0.95),
            ("There are three things on this list.", 1.4),
            ("We are taking them in order, and the first one is already funded.", 0.95),
            ("The second should help with the hills, and the third with the cold months.", 0.95),
            ("If we get all three right, I think the target at the bottom is realistic.", 1.2),
            ("Thank you for listening. I am happy to take questions.", 0.5),
        ], tail_s=2.0),
    ]


# ── the presenter's voice ────────────────────────────────────────────────────
# voice.py speaks every sentence once with an open voice model and keeps the
# clips in voice/ (24 kHz mono WAV, named by a hash of the sentence).
VOICE_DIR = Path(__file__).resolve().parent / "voice"


def clip_path(sentence: str) -> Path:
    import hashlib
    return VOICE_DIR / (hashlib.sha1(sentence.encode()).hexdigest()[:16] + ".wav")


def presenter_clip(sentence: str):
    """The recorded clip for a sentence as int16 samples at 24 kHz, or None."""
    import wave
    import numpy as np
    p = clip_path(sentence)
    if not p.exists():
        return None
    with wave.open(str(p)) as w:
        assert w.getframerate() == 24000 and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(talk(), 1):
        s.image.save(out / f"slide{i}.png")
        print(out / f"slide{i}.png", "|", s.narration)
