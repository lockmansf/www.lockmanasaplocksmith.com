"""New LOCKMAN video formats (1080x1920, 30 fps, original music, same end card as the other looks).

  quiz        "Locksmith Quiz": a question, 3 answers, a 10-second countdown ring that ticks,
              then the right answer lights up green with a one-line explanation.
  typewriter  "Locksmith Tip": a short tip typed letter by letter with key clicks and a cursor.
  wide        turns any finished vertical video into a 16:9 (1920x1080) version for regular
              YouTube: the video sits in the middle over a blurred, darkened copy of itself.

Usage:
  python3 -m video.formats quiz out.mp4 --question "..." --answer "A text" --answer "B text" --answer "C text" \
        --correct 2 --explain "..." [--photo job.jpg] [--background night-bokeh] [--music-mood upbeat]
        [--look bolt [--screws]]      # bright look: a deadbolt slides shut as the countdown
  python3 -m video.formats typewriter out.mp4 --title "Locksmith Tip" --text "..." [--photo job.jpg] \
        [--background steel-dusk] [--music-mood chill] [--look card|glow]
  python3 -m video.formats wide in.mp4 [out.mp4]     # default out: in-wide.mp4
"""
import argparse
import math
import subprocess
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from video import looks, moods, music, quiz_bolt

W, H, FPS = looks.W, looks.H, looks.FPS
YELLOW = looks.YELLOW
GREEN = (46, 204, 113)
WHITE = (255, 255, 255)
OUTRO = 4.0


def _encode(out, total, frame, sfx_events, mood, crf=21):
    sfx = np.zeros(int((total + 1) * music.SR))
    for maker, at, vol in sfx_events:
        music.add(sfx, maker() * vol, at)
    wav = Path(out).with_suffix(".wav")
    moods.render(mood, total, wav, sfx)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    poster = None
    for n in range(int(total * FPS)):
        img = frame(n / FPS).convert("RGB")
        if poster is None and n / FPS >= min(5.0, total / 2):
            poster = img
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
    wav.unlink(missing_ok=True)
    (poster or img).resize((540, 960)).save(Path(out).with_suffix(".jpg"), quality=85)
    return out


def _plate(bg_name, photo):
    """Background plate: named background, or the job photo blurred and darkened."""
    src = looks.load(photo) if photo else None
    name = "blurred-photo" if src is not None and bg_name == "blurred-photo" else bg_name
    return lambda t: looks.background(name, t, src)


def _wrap(d, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _center(d, y, text, fnt, fill, stroke=4):
    tw = d.textlength(text, font=fnt)
    d.text(((W - tw) / 2, y), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, fill[3] if len(fill) > 3 else 255))


def _badge(img, text, y, k):
    d = ImageDraw.Draw(img)
    f = looks.font("inter-black", 64)
    tw = d.textlength(text, font=f)
    x0 = (W - tw) / 2 - 40
    a = int(255 * k)
    d.rounded_rectangle((x0, y, x0 + tw + 80, y + 104), 52, fill=YELLOW + (a,))
    d.text((x0 + 40, y + 14), text, font=f, fill=(15, 15, 15, a))


# ------------------------------------------------------------------ quiz
def quiz(out, question, answers, correct, explain, photo=None, bg="night-bokeh", mood="upbeat",
         look="ring", screws=False):
    assert 2 <= len(answers) <= 4 and 1 <= correct <= len(answers)
    plate = _plate(bg, photo)
    if look == "bolt":
        return quiz_bolt.quiz(out, question, answers, correct, explain, bg, mood, _encode, plate, screws)
    T_Q, T_COUNT, T_REVEAL = 2.4, 10.0, 4.6
    t_count0 = T_Q + 1.2
    t_reveal0 = t_count0 + T_COUNT
    body = t_reveal0 + T_REVEAL
    total = body + OUTRO
    letters = "ABCD"
    fq = looks.font("inter-black", 76)
    fa = looks.font("inter-bold", 54)
    fe = looks.font("inter-semibold", 48)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    qlines = _wrap(tmp, question, fq, W - 140)
    elines = _wrap(tmp, explain, fe, W - 160)

    def frame(t):
        if t >= body:
            return looks.outro(t - body, bg if bg != "blurred-photo" else "night-bokeh", None, None)
        img = plate(t).copy()
        dim = Image.new("RGBA", (W, H), (0, 0, 0, 90))
        img.alpha_composite(dim)
        d = ImageDraw.Draw(img)
        k = looks.ease(looks.seg(t, 0.0, 0.6))
        _badge(img, "LOCKSMITH QUIZ", 150 - (1 - k) * 60, k)
        y = 330
        for i, line in enumerate(qlines):
            kk = looks.ease(looks.seg(t, 0.4 + i * 0.25, 1.0 + i * 0.25))
            _center(d, y + (1 - kk) * 40, line, fq, WHITE + (int(255 * kk),))
            y += 96
        y += 50
        revealed = t >= t_reveal0
        for i, ans in enumerate(answers):
            kk = looks.ease(looks.seg(t, T_Q + i * 0.3, T_Q + 0.5 + i * 0.3))
            if kk <= 0:
                continue
            ok = revealed and i + 1 == correct
            fill = (GREEN + (235,)) if ok else ((40, 40, 46, int(120 * kk)) if revealed else (20, 24, 34, int(215 * kk)))
            edge = GREEN if ok else (YELLOW if not revealed else (90, 90, 90))
            x0 = 80 + (1 - kk) * 120
            d.rounded_rectangle((x0, y, x0 + W - 160, y + 128), 30, fill=fill, outline=edge + (int(255 * kk),), width=5)
            txt = f"{letters[i]}.  {ans}"
            col = (255, 255, 255, int(255 * kk)) if not revealed or ok else (170, 170, 170, int(255 * kk))
            size = 54
            fa_i = fa
            while d.textlength(txt, font=fa_i) > W - 160 - 150 and size > 34:  # leave room for the check mark
                size -= 2
                fa_i = looks.font("inter-bold", size)
            d.text((x0 + 40, y + 64 - size * 0.6), txt, font=fa_i, fill=col)
            if ok:
                d.text((x0 + W - 160 - 90, y + 26), "✓", font=looks.font("inter-black", 70), fill=(255, 255, 255, 255))
            y += 158
        # countdown ring
        cy = y + 150
        if t_count0 <= t < t_reveal0:
            left = t_reveal0 - t
            frac = left / T_COUNT
            r = 120
            d.ellipse((W / 2 - r, cy - r, W / 2 + r, cy + r), outline=(255, 255, 255, 60), width=16)
            col = YELLOW if left > 3 else (235, 70, 60)
            d.arc((W / 2 - r, cy - r, W / 2 + r, cy + r), -90, -90 + 360 * frac, fill=col + (255,), width=16)
            num = str(int(math.ceil(left)))
            pulse = 1 + 0.12 * max(0.0, 1 - (math.ceil(left) - left) * 4)
            fn = looks.font("inter-black", int(110 * pulse))
            tw = d.textlength(num, font=fn)
            d.text((W / 2 - tw / 2, cy - fn.size * 0.62), num, font=fn, fill=WHITE + (255,))
        elif revealed:
            kk = looks.ease(looks.seg(t, t_reveal0 + 0.4, t_reveal0 + 1.0))
            yy = cy - 120
            for line in elines:
                _center(d, yy + (1 - kk) * 30, line, fe, (255, 255, 255, int(255 * kk)), 3)
                yy += 64
            _center(d, yy + 30, "Call Lockman: (415) 806-7343", looks.font("inter-black", 54), YELLOW + (int(255 * kk),), 3)
        return img

    events = [(lambda: music.whoosh(np.random.default_rng(3), 0.8), 0.05, 0.5)]
    for s in range(10):
        events.append((music.click, t_count0 + s, 0.9))
    events.append((music.chime, t_reveal0, 0.9))
    return _encode(out, total, frame, events, mood)


# ------------------------------------------------------------------ typewriter tip
AMBER = (255, 196, 64)


def typewriter(out, title, text, photo=None, bg="steel-dusk", mood="chill", cps=17.0, look="card"):
    """look: card = dark mono text on a cream paper card, centered badge;
    glow = amber glowing text on a dark smoked-glass panel with a thin amber frame, badge top-left."""
    if look == "glow":
        return _typewriter_glow(out, title, text, photo, bg, mood, cps)
    plate = _plate(bg, photo)
    ft = looks.font("mono", 62)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines = []
    for para in text.split("\n"):
        lines += _wrap(tmp, para, ft, W - 200) or [""]
    full = "\n".join(lines)
    t0 = 1.4
    t_typed = t0 + len(full) / cps
    body = t_typed + 3.0
    total = body + OUTRO

    def frame(t):
        if t >= body:
            return looks.outro(t - body, bg if bg != "blurred-photo" else "steel-dusk", None, None)
        img = plate(t).copy()
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 70)))
        k = looks.ease(looks.seg(t, 0.0, 0.7))
        _badge(img, title.upper(), 220 - (1 - k) * 60, k)
        # paper card
        card_h = 120 + 84 * len(lines)
        top = (H - card_h) / 2
        card = Image.new("RGBA", (W - 120, int(card_h)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((0, 0, card.size[0] - 1, card.size[1] - 1), 28, fill=(248, 244, 232, int(240 * k)))
        img.alpha_composite(card.filter(ImageFilter.GaussianBlur(0)), (60, int(top)))
        d = ImageDraw.Draw(img)
        n = max(0, int((t - t0) * cps))
        shown = full[:n]
        y = top + 60
        for i, line in enumerate(shown.split("\n")):
            d.text((120, y + i * 84), line, font=ft, fill=(25, 25, 30, 255))
        if (int(t * 2) % 2 == 0) or t < t_typed:  # blinking cursor
            last = shown.split("\n")[-1]
            row = shown.count("\n")
            cx = 120 + d.textlength(last, font=ft) + 6
            d.rectangle((cx, y + row * 84 + 6, cx + 30, y + row * 84 + 66), fill=(25, 25, 30, 255))
        if t > t_typed + 0.3:
            kk = looks.ease(looks.seg(t, t_typed + 0.3, t_typed + 1.0))
            _center(d, top + card_h + 70, "Locked out? (415) 806-7343", looks.font("inter-black", 58), YELLOW + (int(255 * kk),), 3)
        return img

    events = []
    for i, ch in enumerate(full):
        if ch.strip() and i % 2 == 0:
            events.append((music.click, t0 + i / cps, 0.35))
    events.append((music.chime, t_typed + 0.3, 0.7))
    return _encode(out, total, frame, events, mood)


def _typewriter_glow(out, title, text, photo, bg, mood, cps):
    plate = _plate(bg, photo)
    ft = looks.font("anon", 70)
    lh = 92
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines = []
    for para in text.split("\n"):
        lines += _wrap(tmp, para, ft, W - 260) or [""]
    full = "\n".join(lines)
    t0 = 1.6
    t_typed = t0 + len(full) / cps
    body = t_typed + 3.0
    total = body + OUTRO
    panel_h = 200 + lh * len(lines)
    top = int((H - panel_h) / 2 + 40)
    left = 70

    def frame(t):
        if t >= body:
            return looks.outro(t - body, bg if bg != "blurred-photo" else "steel-dusk", None, None)
        img = plate(t).copy()
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 90)))
        k = looks.ease(looks.seg(t, 0.2, 1.1))
        # badge: slides in from the left, top-left aligned
        d = ImageDraw.Draw(img)
        fb = looks.font("inter-black", 56)
        bw = d.textlength(title.upper(), font=fb) + 70
        bx = left - (1 - k) * (bw + 80)
        d.rectangle((bx, top - 150, bx + 14, top - 50), fill=AMBER + (int(255 * k),))
        d.text((bx + 40, top - 140), title.upper(), font=fb, fill=(255, 255, 255, int(255 * k)))
        # smoked-glass panel, rises gently
        py = int(top + (1 - k) * 50)
        box = (left, py, W - left, py + panel_h)
        region = img.crop(box).filter(ImageFilter.GaussianBlur(18))
        img.paste(region, box[:2])
        glass = Image.new("RGBA", img.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glass)
        gd.rounded_rectangle(box, 22, fill=(10, 14, 22, int(200 * k)), outline=AMBER + (int(170 * k),), width=3)
        gd.text((left + 50, py + 34), "LOCKMAN // FIELD NOTE", font=looks.font("anon", 34), fill=AMBER + (int(150 * k),))
        img.alpha_composite(glass)
        n = max(0, int((t - t0) * cps))
        shown = full[:n]
        txt = Image.new("RGBA", img.size, (0, 0, 0, 0))
        td = ImageDraw.Draw(txt)
        y = py + 110
        for i, line in enumerate(shown.split("\n")):
            td.text((left + 60, y + i * lh), line, font=ft, fill=AMBER + (255,))
        if (int(t * 2.5) % 2 == 0) or t < t_typed:  # underscore cursor
            last = shown.split("\n")[-1]
            row = shown.count("\n")
            cx = left + 60 + td.textlength(last, font=ft) + 4
            td.rectangle((cx, y + row * lh + 66, cx + 36, y + row * lh + 76), fill=AMBER + (255,))
        img.alpha_composite(txt.filter(ImageFilter.GaussianBlur(9)))  # soft glow
        img.alpha_composite(txt)
        if t > t_typed + 0.3:
            kk = looks.ease(looks.seg(t, t_typed + 0.3, t_typed + 1.0))
            d = ImageDraw.Draw(img)
            fp = looks.font("inter-black", 58)
            msg = "Lockman: (415) 806-7343"
            d.text((left + 10, py + panel_h + 60 + (1 - kk) * 30), msg, font=fp, fill=(255, 255, 255, int(255 * kk)),
                   stroke_width=3, stroke_fill=(0, 0, 0, int(255 * kk)))
        # light film grain
        g = (np.random.default_rng(int(t * FPS)).integers(0, 22, (H // 4, W // 4), dtype=np.uint8))
        grain = Image.fromarray(g, "L").resize((W, H), Image.BILINEAR)
        img.alpha_composite(Image.merge("RGBA", (grain, grain, grain, Image.new("L", (W, H), 14))))
        return img

    events = []
    for i, ch in enumerate(full):
        if ch.strip() and i % 2 == 0:
            events.append((music.click, t0 + i / cps, 0.3))
    events.append((music.chime, t_typed + 0.3, 0.7))
    return _encode(out, total, frame, events, mood, crf=18)


# ------------------------------------------------------------------ wide 16:9 version
def wide(src, out=None):
    src = Path(src)
    out = Path(out) if out else src.with_name(src.stem + "-wide.mp4")
    vf = ("[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=40:2,"
          "eq=brightness=-0.18:saturation=0.8[bg];[0:v]scale=-2:1080[fg];[bg][fg]overlay=(W-w)/2:0,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", vf,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "copy", "-movflags", "+faststart", str(out)],
                   check=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="kind", required=True)
    q = sub.add_parser("quiz")
    q.add_argument("out")
    q.add_argument("--question", required=True)
    q.add_argument("--answer", action="append", required=True)
    q.add_argument("--correct", type=int, required=True, help="1-based number of the right answer")
    q.add_argument("--explain", required=True)
    q.add_argument("--photo")
    q.add_argument("--background", default="night-bokeh", choices=looks.BACKGROUNDS)
    q.add_argument("--music-mood", default="upbeat", choices=moods.MOODS)
    q.add_argument("--look", default="ring", choices=("ring", "bolt"),
                   help="ring = dark cards + countdown ring; bolt = light, a deadbolt slides shut as the countdown")
    q.add_argument("--screws", action="store_true", help="bolt look: long screws drive into the stud on the reveal")
    tw = sub.add_parser("typewriter")
    tw.add_argument("out")
    tw.add_argument("--title", default="Locksmith Tip")
    tw.add_argument("--text", required=True)
    tw.add_argument("--photo")
    tw.add_argument("--background", default="steel-dusk", choices=looks.BACKGROUNDS)
    tw.add_argument("--music-mood", default="chill", choices=moods.MOODS)
    tw.add_argument("--look", default="card", choices=("card", "glow"),
                    help="card = cream paper card; glow = amber glowing text on dark smoked glass")
    wd = sub.add_parser("wide")
    wd.add_argument("src")
    wd.add_argument("out", nargs="?")
    a = ap.parse_args()
    if a.kind == "quiz":
        print(quiz(a.out, a.question, a.answer, a.correct, a.explain, a.photo, a.background, a.music_mood,
                   a.look, a.screws))
    elif a.kind == "typewriter":
        print(typewriter(a.out, a.title, a.text, a.photo, a.background, a.music_mood, look=a.look))
    else:
        print(wide(a.src, a.out))
