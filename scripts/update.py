"""Hourly robot: reads the channel's public YouTube feed and updates videos.json.
- New public videos are added with their upload date; the newest becomes the featured story.
- Videos marked "pending" (scheduled) appear only once they are public.
- Runs every 15 minutes; view counts are refreshed once an hour for the latest 15 videos.
You can edit videos.json by hand: change "title", "hook", "series", "part", or add "poster".
"""
import json, re, urllib.request, xml.etree.ElementTree as ET, datetime
VIEWS_RUN = datetime.datetime.now(datetime.timezone.utc).minute < 15  # refresh view counts once an hour only

PATH = "videos.json"
data = json.load(open(PATH, encoding="utf-8"))
url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + data["channel_id"]
xml = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
root = ET.fromstring(xml)

RULES = [  # (series key, words in the YouTube title)
    ("td", ["తిరిగొచ్చిన దీపం"]),
    ("pc", ["వచ్చింది ఎవరు", "పెళ్ళిచూపులు"]),
    ("dp", ["దీపం"]),
    ("ep", ["ఎవరో పిలుస్తున్నారు"]),
    ("si", ["సిస్టర్"]),
    ("sh", ["శూన్యం"]),
    ("kd", ["కండక్టర్"]),
]
NOISE = re.compile(r"(#\S+|telugu horror\S*|horror shorts?|amavasya ?3|అమావాస్య ?3|shorts|pov|story)", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")

def clean(s):
    s = EMOJI.sub("", NOISE.sub("", s))
    return re.sub(r"\s{2,}", " ", s).strip(" ·-|:")

def cut(s, n):
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

def guess(title):
    segs = [p.strip() for p in title.split("|")]
    first = segs[0]
    m = EMOJI.search(first)
    if m and clean(first[:m.start()]) and clean(first[m.end():]):
        short, hook = clean(first[:m.start()]), clean(first[m.end():])
    else:
        rest = [clean(p) for p in segs[1:]]
        rest = [p for p in rest if p]
        short, hook = clean(first), (rest[0] if rest else "")
    series, part = None, None
    for key, words in RULES:
        if any(w in title for w in words):
            series = key
            m = re.search(r"(?:part|పార్ట్)\s*(\d+)", title, re.I) or re.search(r"(?:" + "|".join(map(re.escape, words)) + r")\D{0,4}(\d+)", title)
            part = int(m.group(1)) if m else None
            break
    return cut(short, 40), cut(hook, 70), series, part

by_id = {v["id"]: v for v in data["videos"]}
changed = False
for e in reversed(root.findall("a:entry", ns)):
    vid = e.find("yt:videoId", ns).text
    title = e.find("a:title", ns).text or ""
    stats = e.find("m:group/m:community/m:statistics", ns)
    views = int(stats.get("views")) if stats is not None else 0
    published = (e.find("a:published", ns).text or "")[:19] + "Z"
    if vid in by_id:
        v = by_id[vid]
        if v.get("pending"):
            v.pop("pending"); v["published"] = published; changed = True
        if VIEWS_RUN and views and v.get("views") != views:
            v["views"] = views; changed = True
    else:
        short, hook, series, part = guess(title)
        v = {"id": vid, "title": short, "hook": hook, "series": series, "part": part,
             "views": views, "long": False, "published": published, "yt_title": title}
        data["videos"].append(v); by_id[vid] = v; changed = True
        print("added", vid, short)

if changed:
    data["videos"].sort(key=lambda v: v.get("published", ""), reverse=True)
    json.dump(data, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("changed" if changed else "no change")
