#!/usr/bin/env python3
"""Fetch the Muse podcast feed and add the fields Spotify requires.

Runs hourly in GitHub Actions. Adds itunes:author, itunes:owner
(name + email), itunes:image and category to the channel, then writes
feed.xml next to this script. Episode items are passed through as-is.
"""
import sys
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = ("https://muse.ai/podcasts/feed/1315190011681301/"
          "a054849a-7756-4830-b9d3-c4d406f7b16a")
AUTHOR = "Muse"
EMAIL = "ai-latest-updates@muse.ai"
COVER = ("https://raw.githubusercontent.com/Priyanshubhatt-Ustallion/"
         "ai-latest-updates-feed/main/cover.jpg")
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
    items = channel.findall("item")
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    out = Path(__file__).with_name("feed.xml")
    tree.write(out, encoding="utf-8", xml_declaration=True)
    print(f"Wrote {out} with {len(items)} episodes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
