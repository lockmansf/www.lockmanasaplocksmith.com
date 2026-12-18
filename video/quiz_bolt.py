"""Quiz look "bolt": a bright foggy-morning quiz where the countdown is a real-looking deadbolt.

A cut-through view of a door edge, strike plate, door frame and wall stud sits under the answers.
The brass bolt slides into the frame during the 10 seconds; on the reveal it locks with a thunk,
the wrong answers fall away, the right one moves up and the explanation appears.
With screws=True two long screws also drive through the frame into the stud.

Used through:  python3 -m video.formats quiz out.mp4 --look bolt [--screws] ...
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from video import looks, music

W, H = looks.W, looks.H
NAVY = (18, 32, 52)
GREEN = (24, 138, 78)
YELLOW = looks.YELLOW
OUTRO = 4.0
S = 2  # the cut-through scene is drawn at double size and scaled down, so edges stay smooth
SW, SH = 960, 400


def thunk():
    """Heavy bolt landing in the strike."""
    n = int(0.5 * music.SR)
    t = np.arange(n) / music.SR
    body = np.sin(2 * np.pi * (70 * t + 14 * (1 - np.exp(-t * 30)))) * np.exp(-t * 14)
    clack = np.random.default_rng(5).uniform(-1, 1, n) * np.exp(-t * 90)
    return body * 0.9 + clack * 0.35


def _vgrad(w, h, stops):
    ys = np.linspace(0, 1, h)
    cols = np.stack([np.interp(ys, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], -1)
    return np.repeat(cols[:, None, :], w, axis=1)


def _wood(w, h, rgb, seed, vertical=True):
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 1, (1, w) if vertical else (h, 1))
    g = np.repeat(a, h if vertical else w, axis=0 if vertical else 1)
    g = np.asarray(Image.fromarray((g * 26 + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(float)
    out = np.array(rgb, float)[None, None, :] + (g[..., None] - 128) * 0.9 + rng.normal(0, 3, (h, w, 1))
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def _metal(w, h, dark, mid, light):
    arr = _vgrad(w, h, [(0, dark), (0.18, mid), (0.32, light), (0.55, mid), (1, dark)])
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


class Scene:
    DOOR, GAP, STRIKE, JAMB = 400, 24, 12, 130  # widths in output pixels, left to right; the rest is stud

    def __init__(self):
        x = lambda v: int(v * S)
        base = Image.new("RGB", (x(SW), x(SH)), (40, 44, 50))
        self.x_gap = self.DOOR
        self.x_strike = self.DOOR + self.GAP
        self.x_jamb = self.x_strike + self.STRIKE
        self.x_stud = self.x_jamb + self.JAMB
        base.paste(_wood(x(self.DOOR), x(SH), (52, 84, 112), 1), (0, 0))  # painted door
        base.paste(_wood(x(self.JAMB), x(SH), (226, 220, 206), 2), (x(self.x_jamb), 0))  # white trim frame
        base.paste(_wood(x(SW - self.x_stud), x(SH), (205, 160, 104), 3), (x(self.x_stud), 0))  # stud
        d = ImageDraw.Draw(base)
        d.rectangle((x(self.x_stud) - 3, 0, x(self.x_stud) + 3, x(SH)), fill=(120, 92, 60))
        d.rectangle((x(self.x_strike), x(40), x(self.x_jamb), x(SH - 40)), fill=(176, 138, 62))  # strike plate
        self.by0, self.by1 = 150, 250
        d.rectangle((x(170), x(self.by0 - 8), x(self.DOOR), x(self.by1 + 8)), fill=(24, 30, 38))  # bolt channel
        d.rectangle((x(self.x_strike), x(self.by0 - 8), x(self.x_jamb + 104), x(self.by1 + 8)), fill=(34, 28, 22))  # hole
        self.base = base
        self.bolt = _metal(x(230), x(self.by1 - self.by0), (120, 84, 24), (206, 160, 66), (255, 232, 160))
        self.mask = Image.new("L", self.bolt.size, 0)
        ImageDraw.Draw(self.mask).rounded_rectangle((0, 0) + self.bolt.size, 14, fill=255)
        self.frame_mask = Image.new("L", (SW, SH), 0)
        m = Image.new("L", (x(SW), x(SH)), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, x(SW) - 1, x(SH) - 1), x(30), fill=255)
        self.frame_mask = m.resize((SW, SH), Image.LANCZOS)
        self.screw_img = self._screw(330)

    @staticmethod
    def _screw(length):
        w, h = length * S, 34 * S
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shaft = _metal(w, h, (70, 76, 84), (150, 158, 168), (236, 240, 246)).convert("RGBA")
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        c = h / 2
        d.polygon([(0, 0), (9 * S, 0), (20 * S, c - 8 * S), (20 * S, c + 8 * S), (9 * S, h), (0, h)], fill=255)  # head
        d.rectangle((14 * S, c - 7 * S, w - 26 * S, c + 7 * S), fill=255)
        d.polygon([(w - 26 * S, c - 7 * S), (w - 1, c), (w - 26 * S, c + 7 * S)], fill=255)  # tip
        for px in range(90 * S, w - 24 * S, 10 * S):  # threads
            d.polygon([(px, c - 12 * S), (px + 5 * S, c - 12 * S), (px + 9 * S, c + 12 * S), (px + 4 * S, c + 12 * S)], fill=255)
        im.paste(shaft, (0, 0), m)
        return im

    def draw(self, throw, screw):
        """throw 0..1 = bolt position, screw 0..1 = how far the long screws are in."""
        im = self.base.copy()
        bx = 190 + throw * 106
        im.paste(self.bolt, (int(round((bx) * S)), self.by0 * S), self.mask)
        d = ImageDraw.Draw(im)
        if screw > 0:
            s = self.screw_img
            x_end = self.x_strike - 2
            off = (1 - screw) * 330
            for cy in (88, 312):
                im.paste(s, (int(round((x_end - off) * S)), int((cy - 17) * S)), s)
                if off > 0:  # the part still outside the door gap is hidden behind the door
                    piece = self.base.crop((0, int((cy - 20) * S), self.DOOR * S, int((cy + 20) * S)))
                    im.paste(piece, (0, int((cy - 20) * S)))
        f = looks.font("inter-bold", 30 * S)
        for text, cx, col in (("DOOR", 85, (255, 255, 255)), ("FRAME", self.x_jamb + self.JAMB / 2, NAVY),
                              ("WALL STUD", (self.x_stud + SW) / 2, (70, 42, 14))):
            tw = d.textlength(text, font=f)
            d.text((cx * S - tw / 2, 182 * S if text != "FRAME" else 18 * S), text, font=f, fill=col)
        return im.resize((SW, SH), Image.LANCZOS)


def _wrap(d, text, fnt, width):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def _balanced(d, text, fnt, width):
    """Same number of lines as _wrap, but of similar length (no lonely last word)."""
    n = len(_wrap(d, text, fnt, width))
    while width > 200 and len(_wrap(d, text, fnt, width - 10)) == n:
        width -= 10
    return _wrap(d, text, fnt, width)


def quiz(out, question, answers, correct, explain, bg, mood, encode, plate, screws=False):
    T_Q, T_COUNT, T_REVEAL = 2.4, 10.0, 5.0
    c0 = T_Q + 1.2
    r0 = c0 + T_COUNT
    body = r0 + T_REVEAL
    total = body + OUTRO
    scene = Scene()
    fin = looks.Finisher("clean", 5, vignette=0.3)
    fq, fa, fe = looks.font("inter-black", 88), looks.font("inter-bold", 56), looks.font("inter-semibold", 54)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    qlines, elines = _balanced(tmp, question, fq, W - 130), _balanced(tmp, explain, fe, W - 130)
    ay0 = 270 + 102 * len(qlines) + 46
    step = 150
    sy = ay0 + step * len(answers) + 50
    shadow = Image.new("RGBA", (SW + 120, SH + 120), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((60, 76, SW + 60, SH + 76), 30, fill=(10, 20, 34, 130))
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))

    def row(img, y, i, k, ok):
        lay = Image.new("RGBA", (W, 140), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((60, 6, W - 60, 130), 62, fill=(GREEN if ok else (255, 255, 255)) + (255,))
        d.ellipse((72, 18, 172, 118), fill=((255, 255, 255) if ok else NAVY) + (255,))
        if ok:
            d.line([(98, 70), (116, 90), (148, 48)], fill=GREEN + (255,), width=13, joint="curve")
        else:
            s = "ABCD"[i]
            f = looks.font("inter-black", 58)
            d.text((122, 68), s, font=f, fill=YELLOW + (255,), anchor="mm")
        d.text((204, 68), answers[i], font=fa, fill=((255, 255, 255) if ok else NAVY) + (255,), anchor="lm")
        if k < 1:
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * k)))
        img.alpha_composite(lay, (0, int(y)))

    def frame(t):
        n = int(t * looks.FPS)
        if t >= body:
            img = looks.background(bg, 3 + t)
            img.alpha_composite(Image.new("RGBA", (W, H), (52, 92, 138, 215)))
            card = looks.outro(t - body, bg, None, None, plate=img)
            if t - body < 0.4:
                card = Image.blend(content(body - 1e-3), card, looks.ease((t - body) / 0.4))
            return Image.fromarray(fin(card, n))
        return Image.fromarray(fin(content(t), n))

    def content(t):
        img = plate(t).copy()
        d = ImageDraw.Draw(img)
        k = looks.ease(looks.seg(t, 0, 0.5))
        fb = looks.font("inter-black", 44)
        d.rectangle((66, 178, 66 + 108 * k, 190), fill=YELLOW + (255,))
        d.text((66, 112), "LOCKSMITH QUIZ", font=fb, fill=NAVY + (int(255 * k),))
        for i, ln in enumerate(qlines):
            kk = looks.ease(looks.seg(t, 0.1 + i * 0.16, 0.6 + i * 0.16))
            d.text((66 - (1 - kk) * 50, 236 + i * 102), ln, font=fq, fill=NAVY + (int(255 * kk),))
        away = looks.ease(looks.seg(t, r0 + 0.15, r0 + 0.65))
        for i in range(len(answers)):
            kk = looks.ease(looks.seg(t, T_Q - 0.4 + i * 0.3, T_Q + 0.2 + i * 0.3))
            ok = t >= r0 and i + 1 == correct
            y = ay0 + i * step + (1 - kk) * 60
            if i + 1 == correct:
                y -= (correct - 1) * step * looks.ease(looks.seg(t, r0 + 0.45, r0 + 1.05))
            elif t >= r0:
                kk *= 1 - away
                y += away * 50
            if kk > 0:
                row(img, y, i, kk, ok)
        # cut-through scene
        ks = looks.ease(looks.seg(t, 1.0, 1.8))
        if ks > 0:
            p = looks.seg(t, c0, r0)
            whole = math.floor(p * 10)
            throw = min(1.0, (whole + looks.ease(min(1.0, (p * 10 - whole) / 0.55))) / 10) * 0.9  # one notch per tick
            if t >= r0:
                throw = 0.9 + 0.1 * looks.ease(looks.seg(t, r0, r0 + 0.12))
            scr = looks.ease(looks.seg(t, r0 + 0.7, r0 + 2.1)) if screws else 0
            sc = scene.draw(throw, scr).convert("RGBA")
            sc.putalpha(scene.frame_mask.point(lambda v: int(v * ks)))
            yy = int(sy + (1 - ks) * 80)
            sh = shadow.copy()
            sh.putalpha(sh.getchannel("A").point(lambda v: int(v * ks)))
            img.alpha_composite(sh, (0, yy - 60))
            img.alpha_composite(sc, (60, yy))
        if c0 <= t < r0:
            left = r0 - t
            num = str(math.ceil(left))
            pulse = 1 + 0.14 * max(0.0, 1 - (math.ceil(left) - left) * 4)
            col = NAVY if left > 3 else (196, 44, 36)
            d.text((W / 2, sy + SH + 115), num, font=looks.font("inter-black", int(150 * pulse)), fill=col + (255,), anchor="mm")
        if t >= r0:
            for i, ln in enumerate(elines):
                kk = looks.ease(looks.seg(t, r0 + 0.9 + i * 0.15, r0 + 1.4 + i * 0.15))
                d.text((66, ay0 + step + 24 + i * 70 + (1 - kk) * 30), ln, font=fe, fill=NAVY + (int(255 * kk),))
            kk = looks.ease(looks.seg(t, r0 + 1.6, r0 + 2.2))
            d.text((W / 2, sy + SH + 110), "Call Lockman: (415) 806-7343", font=looks.font("inter-black", 56),
                   fill=NAVY + (int(255 * kk),), anchor="mm")
        return img

    events = [(lambda: music.whoosh(np.random.default_rng(3), 0.8), 0.05, 0.4)]
    events += [(music.click, c0 + s, 0.9) for s in range(10)]
    events += [(thunk, r0, 0.9), (music.chime, r0 + 0.35, 0.8)]
    return encode(out, total, frame, events, mood, crf=18)
