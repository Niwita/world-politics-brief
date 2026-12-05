#!/usr/bin/env python3
"""Reads the news feeds listed in feeds.json and saves the recent headlines to news.json.
The web page reads news.json from the same site, so it shows fresh headlines without any server of its own."""
import json, os, re, sys, time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
FEEDS_FILE = os.environ.get("FEEDS_FILE", os.path.join(HERE, "feeds.json"))
OUT_FILE = os.environ.get("OUT_FILE", os.path.join(HERE, "news.json"))
MAX_AGE = 48 * 3600
PER_FEED = 25
SKIP = re.compile(r"\b(football|soccer|premier league|champions league|cricket|rugby|tennis|golf|nba|nfl|nhl|mlb|formula 1|f1|olympic|world cup|oscars?|grammys?|celebrity|recipe|horoscope|crossword|quiz|podcast)\b", re.I)


def local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def child(node, names):
    for c in node:
        if local(c.tag) in names:
            return c
    return None


def when(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        d = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def parse(data, feed, now):
    root = ET.fromstring(data)
    out = []
    for node in root.iter():
        if local(node.tag) not in ("item", "entry"):
            continue
        t, l, d = child(node, ("title",)), child(node, ("link",)), child(node, ("pubdate", "date", "published", "updated"))
        if t is None or l is None or d is None:
            continue
        title = " ".join("".join(t.itertext()).split())
        link = (l.get("href") or "".join(l.itertext())).strip()
        ts = when("".join(d.itertext()))
        if not title or not link.startswith(("http://", "https://")) or ts is None:
            continue
        if now - ts > MAX_AGE or ts - now > 3600:
            continue
        if feed["t"] == "politics" and SKIP.search(title):
            continue
        out.append({"k": feed["k"], "o": feed["o"], "t": feed["t"], "h": title, "u": link, "ts": int(ts * 1000)})
        if len(out) >= PER_FEED:
            break
    return out


def main():
    feeds = json.load(open(FEEDS_FILE, encoding="utf8"))
    now = time.time()
    items, ok, failed = [], 0, []
    for f in feeds:
        try:
            req = urllib.request.Request(f["u"], headers={"User-Agent": "Mozilla/5.0 (compatible; WorldPoliticsBrief)"})
            data = urllib.request.urlopen(req, timeout=20).read()
            got = parse(data, f, now)
            items.extend(got)
            ok += 1
            print("ok  %-6s %2d items" % (f["k"], len(got)))
        except Exception as e:  # one broken feed must not stop the others
            failed.append(f["k"])
            print("FAIL %-6s %s" % (f["k"], str(e)[:80]))
    if not items:
        print("No headlines were read; keeping the previous news.json")
        return 0
    items.sort(key=lambda x: -x["ts"])
    json.dump({"updated": int(now * 1000), "feeds_ok": ok, "feeds_failed": failed, "items": items}, open(OUT_FILE, "w", encoding="utf8"), ensure_ascii=False, indent=0)
    print("Saved %d headlines from %d feeds" % (len(items), ok))
    return 0


if __name__ == "__main__":
    sys.exit(main())
