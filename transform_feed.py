#!/usr/bin/env python3
"""Fetch the Muse podcast feed and add the fields Spotify requires.

Runs hourly in GitHub Actions. Adds itunes:author, itunes:owner
(name + email), itunes:image and category to the channel, generates a
unique cover image per episode (covers/<guid>.jpg) with the episode
theme, date and hour, points each item's itunes:image at it, and
writes feed.xml next to this script.
"""
import colorsys
import hashlib
import re
import sys
import textwrap
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = ("https://muse.ai/podcasts/feed/1315190011681301/"
          "a054849a-7756-4830-b9d3-c4d406f7b16a")
AUTHOR = "Muse"
EMAIL = "ai-latest-updates@muse.ai"
RAW = ("https://raw.githubusercontent.com/Priyanshubhatt-Ustallion/"
       "ai-latest-updates-feed/main")
COVER = f"{RAW}/cover.jpg"
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ET.register_namespace("itunes", ITUNES)
ET.register_namespace("atom", "http://www.w3.org/2005/Atom")
ET.register_namespace("content", "http://purl.org/rss/1.0/modules/content/")


def q(tag):
    return f"{{{ITUNES}}}{tag}"


def ensure(channel, tag, text=None, **attrs):
    el = channel.find(tag)
    if el is None:
        el = ET.SubElement(channel, tag, attrs)
    if text is not None:
        el.text = text
    for k, v in attrs.items():
        el.set(k, v)
    return el


def font(size, bold=True):
    from PIL import ImageFont
    names = (["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSans.ttf"])
    for name in names:
        for base in ("/usr/share/fonts/truetype/dejavu/",
                     "/usr/share/fonts/truetype/liberation/"):
            try:
                return ImageFont.truetype(base + name, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def parse_title(title):
    """Return (theme, date_line) from an episode title."""
    m = re.match(r"AI Latest Updates\s*[—-]\s*(.+?):\s*(.+)$", title or "")
    if m:
        return m.group(2).strip(), m.group(1).strip()
    m = re.match(r"AI Latest Updates:\s*(.+)$", title or "")
    if m:
        return m.group(1).strip(), "Hourly AI News"
    return (title or "AI Latest Updates").strip(), "Hourly AI News"


def make_cover(path, title):
    from PIL import Image, ImageDraw
    theme, date_line = parse_title(title)
    digest = hashlib.md5((title or "").encode()).digest()
    hue = digest[0] / 255.0
    hue2 = (hue + 0.12 + digest[1] / 2550.0) % 1.0

    def col(h, s, v):
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return int(r * 255), int(g * 255), int(b * 255)

    S = 1400
    img = Image.new("RGB", (S, S), col(hue, 0.72, 0.16))
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(S):  # diagonal gradient
        t = i / S
        c = tuple(int(a + (b - a) * t) for a, b in
                  zip(col(hue, 0.75, 0.14), col(hue2, 0.85, 0.42)))
        d.line([(0, i), (S, i)], fill=c)
    # decorative rings, offset varies per episode
    cx = 1050 + (digest[2] % 200) - 100
    cy = 300 + (digest[3] % 200) - 100
    for r in range(560, 120, -88):
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  outline=(255, 255, 255, 42), width=26)
    accent = col(hue2, 0.55, 1.0)
    d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=accent + (255,))

    x = 110
    d.rounded_rectangle([x, 120, x + 470, 205], radius=42,
                        fill=(255, 255, 255, 235))
    d.text((x + 38, 140), "HOURLY AI NEWS", font=font(44),
           fill=col(hue, 0.8, 0.25))
    d.text((x, 270), "AI LATEST", font=font(118), fill=(255, 255, 255))
    d.text((x, 398), "UPDATES", font=font(118), fill=accent)
    d.rectangle([x, 560, x + 180, 578], fill=accent)

    size = 96
    while size > 44:
        lines = textwrap.wrap(theme, width=max(10, int(1250 / (size * 0.58))))
        if len(lines) <= 4:
            break
        size -= 8
    y = 640
    for line in lines[:4]:
        d.text((x, y), line, font=font(size), fill=(255, 255, 255))
        y += int(size * 1.22)

    d.rounded_rectangle([x, 1150, x + 900, 1245], radius=47,
                        fill=(0, 0, 0, 110))
    d.text((x + 40, 1174), date_line.upper(), font=font(42),
           fill=(255, 255, 255))
    d.text((x, 1280), "with Muse & Jordan", font=font(48, bold=False),
           fill=(255, 255, 255, 220))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=88)


def main():
    req = urllib.request.Request(SOURCE, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    channel = root.find("channel")
    if channel is None:
        print("No channel in source feed", file=sys.stderr)
        return 1
    ensure(channel, q("author"), AUTHOR)
    owner = ensure(channel, q("owner"))
    ensure(owner, q("name"), AUTHOR)
    ensure(owner, q("email"), EMAIL)
    ensure(channel, q("image"), href=COVER)
    ensure(channel, q("explicit"), "false")
    ensure(channel, q("category"), text="Technology")

    here = Path(__file__).parent
    items = channel.findall("item")
    made = 0
    for item in items:
        guid = (item.findtext("guid") or "").strip()
        title = item.findtext("title") or ""
        if not guid:
            continue
        safe = re.sub(r"[^A-Za-z0-9._-]", "-", guid)
        cover_path = here / "covers" / f"{safe}.jpg"
        if not cover_path.exists():
            make_cover(cover_path, title)
            made += 1
        ensure(item, q("image"), href=f"{RAW}/covers/{safe}.jpg")

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    out = here / "feed.xml"
    tree.write(out, encoding="utf-8", xml_declaration=True)
    print(f"Wrote {out} with {len(items)} episodes, {made} new covers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
