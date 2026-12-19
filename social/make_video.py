#!/usr/bin/env python3
"""Render a 1080x1920 short video for a Tarpitha lesson (TikTok / YouTube Shorts).

Usage: python3 social/make_video.py <lesson id> [<lesson id> ...]
Lessons: 12 s, one image. Stories ("type": "story"): the full story over 2-3 images.
Writes social/out/lesson-<id>.mp4 with original ambient music (social/ambient.py) (and a -cover.jpg preview frame).
"""
import json, re, subprocess, sys, textwrap, urllib.request
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import ambient
from scipy.io import wavfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageStat

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "social" / "out"
CACHE = OUT / "img"
W, H = 1080, 1920
SS = 2                      # supersample for crisp text and smooth zoom
DUR, FPS = 12, 30
GOLD = (212, 170, 100)
FONT_DIR = "/usr/share/fonts/truetype/noto/"
F_TITLE = FONT_DIR + "NotoSerifDisplay-Regular.ttf"
F_ITALIC = FONT_DIR + "NotoSerifDisplay-Italic.ttf"
F_LABEL = FONT_DIR + "NotoSerif-Regular.ttf"


def closing_line(body: str) -> str:
    paras = [p.strip() for p in body.split("\n\n") if p.strip()]
    for p in paras:
        m = re.match(r"(?i)in (essence|short)\s*:\s*(.+)", p)
        if m:
            s = m.group(2).strip()
            return s[0].upper() + s[1:]
    last = paras[-1]
    if len(last) <= 150:
        return last
    sents = re.split(r"(?<=[.!?])\s+", last)
    out = ""
    for s in reversed(sents):
        if len(s) + len(out) > 150:
            break
        out = (s + " " + out).strip()
    return out or sents[-1]


def fit(draw, text, font_path, max_w, max_lines, start, minimum):
    size = start
    while size >= minimum:
        font = ImageFont.truetype(font_path, size * SS)
        for width in range(40, 8, -1):
            lines = textwrap.wrap(text, width)
            if all(draw.textlength(l, font=font) <= max_w * SS for l in lines):
                break
        if len(lines) <= max_lines:
            return font, lines
        size -= 4
    return font, lines


DEFAULT_IMG = "https://images.unsplash.com/photo-1499209974431-9dddcece7f88?w=1200&q=80&auto=format&fit=crop"


def background(lesson, url=None, max_luma=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    url = url or lesson.get("image") or DEFAULT_IMG
    m = re.search(r"photo-([0-9a-f-]+)", url)
    path = CACHE / (f"{m.group(1)}.jpg" if m else f"{lesson['id']}.jpg")
    if not path.exists():
        url = re.sub(r"w=\d+", "w=2400", url)
        urllib.request.urlretrieve(url, path)
    img = Image.open(path).convert("RGB")
    # cover-crop to 9:16
    tw, th = W * SS, H * SS
    scale = max(tw / img.width, th / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((l, t, l + tw, t + th))
    img = ImageEnhance.Brightness(img).enhance(0.55)
    # soft dark gradient toward the middle/bottom for legibility
    grad = Image.new("L", (1, th))
    for y in range(th):
        grad.putpixel((0, y), int(150 * min(1, max(0, (y / th - 0.15) / 0.6))))
    img = Image.composite(Image.new("RGB", img.size, (12, 10, 8)), img, grad.resize(img.size))
    if max_luma:   # stories carry long text: dim bright photos to a fixed level
        mean = ImageStat.Stat(img.convert("L")).mean[0]
        if mean > max_luma:
            img = ImageEnhance.Brightness(img).enhance(max_luma / mean)
    return img


def text_layer(lesson, part):
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W * SS // 2
    shadow = layer.copy()
    sd = ImageDraw.Draw(shadow)

    def put(y, line, font, fill):
        w = d.textlength(line, font=font)
        sd.text((cx - w / 2 + 3 * SS, y + 3 * SS), line, font=font, fill=(0, 0, 0, 160))
        d.text((cx - w / 2, y), line, font=font, fill=fill)

    if part == 1:
        label = ImageFont.truetype(F_LABEL, 30 * SS)
        if lesson.get("type") == "story":
            # "Wisdom in practice" stories: series label, then the subject (company/person, year).
            put(470 * SS, "W I S D O M   I N   P R A C T I C E", label, GOLD + (255,))
            if lesson.get("subject"):
                put(530 * SS, lesson["subject"], ImageFont.truetype(F_ITALIC, 46 * SS), (240, 225, 200, 255))
            top = 640
        else:
            put(520 * SS, f"T A R P I T H A   ·   {lesson['theme'].upper()}", label, GOLD + (255,))
            top = 590
        d.line([(cx - 60 * SS, top * SS), (cx + 60 * SS, top * SS)], fill=GOLD + (255,), width=2 * SS)
        font, lines = fit(d, lesson["title"], F_TITLE, 900, 7, 84, 52)
        lh = font.size * 1.28
        y = (top + 60) * SS
        for line in lines:
            put(y, line, font, (255, 252, 245, 255))
            y += lh
    else:
        font, lines = fit(d, closing_line(lesson["body"]), F_ITALIC, 860, 5, 52, 38)
        lh = font.size * 1.35
        y = (1700 * SS) - lh * len(lines) - 90 * SS
        for line in lines:
            put(y, line, font, (240, 225, 200, 255))
            y += lh
        put(1730 * SS, "tarpitha.com", ImageFont.truetype(F_LABEL, 34 * SS), GOLD + (255,))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6 * SS))
    return Image.alpha_composite(shadow, layer).resize((W, H), Image.LANCZOS)


def render(lesson):
    if lesson.get("type") == "story":
        return render_story(lesson)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "tmp"
    tmp.mkdir(exist_ok=True)
    background(lesson).save(tmp / "bg.png")
    text_layer(lesson, 1).save(tmp / "t1.png")
    text_layer(lesson, 2).save(tmp / "t2.png")
    wavfile.write(tmp / "music.wav", ambient.SR, ambient.generate(lesson["id"], DUR))
    out = OUT / f"lesson-{lesson['id']}.mp4"
    frames = DUR * FPS
    fc = (
        f"[0:v]zoompan=z='1+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={W}x{H}:fps={FPS},format=yuv420p[bg];"
        f"[1:v]format=rgba,fade=t=in:st=0.6:d=1.2:alpha=1[a];"
        f"[2:v]format=rgba,fade=t=in:st=4.5:d=1.2:alpha=1[b];"
        f"[bg][a]overlay=0:0[v1];[v1][b]overlay=0:0,fade=t=out:st={DUR-0.8}:d=0.8,format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "bg.png"),
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "t1.png"),
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "t2.png"),
        "-i", str(tmp / "music.wav"),
        "-filter_complex", fc, "-map", "[v]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-t", str(DUR), "-movflags", "+faststart", str(out),
    ], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "8", "-i", str(out),
                    "-frames:v", "1", str(OUT / f"lesson-{lesson['id']}-cover.jpg")], check=True)
    return out


# ---------------------------------------------------------------- stories
# "Wisdom in practice" stories show the WHOLE story: a title card, then every
# paragraph in readable chunks, over 2-3 images ([image] + images[]) that change
# per paragraph and crossfade. Length follows the amount of text (~60-90 s).

XF = 0.8                      # crossfade between paragraphs (s)
WPS = 2.8                     # on-screen reading speed (words per second)
CREAM, SOFT = (255, 252, 245, 255), (240, 225, 200, 255)


def chunks(par, limit=40):
    """Split a paragraph into balanced sentence groups of at most ~limit words."""
    sents = re.split(r"(?<=[.!?])\s+", par.strip())
    total = len(par.split())
    k = max(1, -(-total // limit)) if total > limit + 8 else 1
    target = total / k
    out, cur = [], []
    for sn in sents:
        cur.append(sn)
        if len(out) < k - 1 and len(" ".join(cur).split()) >= target * 0.85:
            out.append(" ".join(cur)); cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def story_card(lesson, kind, text=""):
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    shadow = layer.copy()
    sd = ImageDraw.Draw(shadow)
    cx = W * SS // 2

    def put(y, line, font, fill):
        w = d.textlength(line, font=font)
        sd.text((cx - w / 2 + 3 * SS, y + 3 * SS), line, font=font, fill=(0, 0, 0, 170))
        d.text((cx - w / 2, y), line, font=font, fill=fill)

    label = ImageFont.truetype(F_LABEL, 30 * SS)
    if kind == "title":
        return text_layer(lesson, 1)
    # small series header on every text scene
    put(250 * SS, "W I S D O M   I N   P R A C T I C E", ImageFont.truetype(F_LABEL, 26 * SS), GOLD + (255,))
    if lesson.get("subject"):
        put(300 * SS, lesson["subject"], ImageFont.truetype(F_ITALIC, 38 * SS), SOFT)
    if kind == "essence":
        font, lines = fit(d, text, F_ITALIC, 880, 11, 60, 44)
        lh = font.size * 1.35
        y = 1000 * SS - lh * len(lines) / 2
        put(y - 110 * SS, "I N   E S S E N C E", label, GOLD + (255,))
        d.line([(cx - 60 * SS, y - 50 * SS), (cx + 60 * SS, y - 50 * SS)], fill=GOLD + (255,), width=2 * SS)
        fill = SOFT
    else:
        font, lines = fit(d, text, F_TITLE, 900, 13, 56, 42)
        lh = font.size * 1.38
        y = 1000 * SS - lh * len(lines) / 2
        fill = CREAM
    for line in lines:
        put(y, line, font, fill)
        y += lh
    put(1730 * SS, "tarpitha.com", ImageFont.truetype(F_LABEL, 34 * SS), GOLD + (255,))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6 * SS))
    return Image.alpha_composite(shadow, layer).resize((W, H), Image.LANCZOS)


def story_plan(lesson):
    """Segments (one per paragraph, each with one image) made of timed text cards."""
    imgs = [lesson.get("image") or DEFAULT_IMG] + list(lesson.get("images", []))
    paras = [p.strip() for p in lesson["body"].split("\n\n") if p.strip()]
    segs = []
    for i, par in enumerate(paras):
        cards = [("title", "", 5.0)] if i == 0 else []
        m = re.match(r"(?i)in (essence|short)\s*:\s*(.+)", par, re.S)
        if m:
            t = m.group(2).strip()
            t = t[0].upper() + t[1:]
            cards.append(("essence", t, max(6.0, len(t.split()) / WPS + 2.5)))
        else:
            for c in chunks(par):
                cards.append(("text", c, max(5.0, len(c.split()) / WPS + 2.0)))
        segs.append({"img": imgs[i % len(imgs)], "cards": cards})
    return segs


def render_segment(lesson, seg, idx, tmp):
    bg = tmp / f"s{idx}-bg.png"
    background(lesson, seg["img"], max_luma=38).save(bg)
    dur = sum(c[2] for c in seg["cards"])
    frames = round(dur * FPS)
    zoom = f"1+0.07*on/{frames}" if idx % 2 == 0 else f"1.07-0.07*on/{frames}"
    inputs = ["-i", str(bg)]           # single frame: zoompan expands it to `frames` frames
    fc = [f"[0:v]zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p[v0]"]
    t, last = 0.0, "v0"
    n = len(seg["cards"])
    for j, (kind, text, d) in enumerate(seg["cards"]):
        png = tmp / f"s{idx}-c{j}.png"
        story_card(lesson, kind, text).save(png)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(png)]
        # keep text clear of the crossfades at the segment edges
        a = t + (XF + 0.1 if j == 0 and idx > 0 else 0.4)
        b = t + d - (XF + 0.1 if j == n - 1 else 0.3)
        k = j + 1
        fc.append(f"[{k}:v]format=rgba,fade=t=in:st={a:.2f}:d=0.6:alpha=1,"
                  f"fade=t=out:st={b - 0.5:.2f}:d=0.5:alpha=1[t{k}]")
        fc.append(f"[{last}][t{k}]overlay=0:0[v{k}]")
        last = f"v{k}"
        t += d
    out = tmp / f"s{idx}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
                    "-map", f"[{last}]", "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)], check=True)
    return out, dur


def render_story(lesson):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "tmp"
    tmp.mkdir(exist_ok=True)
    parts = [render_segment(lesson, seg, i, tmp) for i, seg in enumerate(story_plan(lesson))]
    total = sum(d for _, d in parts) - XF * (len(parts) - 1)
    wavfile.write(tmp / "music.wav", ambient.SR, ambient.generate(lesson["id"], total))
    inputs, fc, last, off = [], [], "0:v", 0.0
    for i, (path, d) in enumerate(parts):
        inputs += ["-i", str(path)]
        if i:
            off += parts[i - 1][1] - XF
            fc.append(f"[{last}][{i}:v]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}]")
            last = f"x{i}"
    fc.append(f"[{last}]fade=t=in:st=0:d=0.6,fade=t=out:st={total - 1:.2f}:d=1,format=yuv420p[v]")
    out = OUT / f"lesson-{lesson['id']}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-i", str(tmp / "music.wav"),
                    "-filter_complex", ";".join(fc), "-map", "[v]", "-map", f"{len(parts)}:a",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", "-movflags", "+faststart",
                    str(out)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3", "-i", str(out),
                    "-frames:v", "1", str(OUT / f"lesson-{lesson['id']}-cover.jpg")], check=True)
    return out


if __name__ == "__main__":
    lessons = {l["id"]: l for l in json.load(open(ROOT / "lessons.json"))}
    for arg in sys.argv[1:]:
        print(render(lessons[int(arg)]))
