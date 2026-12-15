"""Run with Python 3.10+ to refresh the local SVG from the public GitHub calendar."""
from collections import defaultdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import urlopen

SOURCE = "https://github.com/users/Sachin844123/contributions"
TARGET = Path(__file__).resolve().parents[1] / "assets" / "contributions.svg"
COLORS = ["#4A2235", "#912747", "#D41251", "#FF6B8B", "#FFE1DF"]


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if tag == "td" and "data-date" in info:
            self.cells[info["id"]] = date.fromisoformat(info["data-date"]), int(info["data-level"])
        elif tag == "tool-tip":
            self.tooltip = info.get("for")

    def handle_data(self, data):
        if self.tooltip:
            match = re.match(r"(No|[0-9,]+) contributions? on ", data.strip())
            if match:
                self.counts[self.tooltip] = int(match[1].replace(",", "").replace("No", "0"))

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None


def read_days(html):
    parser = Calendar()
    parser.feed(html)
    days = sorted((day, level, parser.counts[key]) for key, (day, level) in parser.cells.items())
    label = re.search(r"([0-9,]+)\s+contributions?\s+in the last year", html)
    if not label or not 365 <= len(days) <= 372 or not all(
        (b[0] - a[0]).days == 1 for a, b in zip(days, days[1:])
    ):
        raise ValueError("GitHub calendar format changed or dates are incomplete.")
    if sum(n for _, _, n in days) != int(label[1].replace(",", "")) or any(
        not 0 <= level <= 4 or bool(level) != bool(n) for _, level, n in days
    ):
        raise ValueError("Daily values disagree with the public contribution calendar.")
    return days


def render(days, mobile=False):
    from itertools import groupby
    from html import escape

    first, last = days[0][0], days[-1][0]
    total = sum(n for _, _, n in days)
    active = sum(n > 0 for _, _, n in days)
    best = max((len(list(group)) for yes, group in groupby(days, lambda d: d[2] > 0) if yes), default=0)
    peak_date, _, peak = max(days, key=lambda day: day[2])
    span = f"{first:%d %b %Y} – {last:%d %b %Y}"
    left = (first.weekday() + 1) % 7
    w, h = (660, 506) if mobile else (1200, 444)
    step = 11 if mobile else 20
    x0, y0 = (55, 273) if mobile else (87, 206)
    paths = defaultdict(list)
    out = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="summary">
  <title id="summary">{total:,} contributions across {active} days, {span}.</title>
  <defs>
    <linearGradient id="wine" x2=".9" y2="1"><stop stop-color="#631531"/><stop offset=".6" stop-color="#300F20"/><stop offset="1" stop-color="#1B0D1A"/></linearGradient>
    <radialGradient id="glow"><stop stop-color="#CF034A" stop-opacity=".7"/><stop offset="1" stop-color="#A31846" stop-opacity="0"/></radialGradient>
  </defs>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" fill="url(#wine)" rx="20" stroke="#9D4763" stroke-width="2"/>
  <ellipse cx="{w*.73}" cy="90" rx="{w*.38}" ry="205" fill="url(#glow)"/>
"""]

    def label(x, y, value, size, color="#FFBDCA", kind="monospace", weight=500):
        out.append(f'<text x="{x}" y="{y}" font-family="{kind}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>')

    label(26 if mobile else 43, 45 if mobile else 63, "GITHUB  /  CONTRIBUTIONS", 19, weight=700)
    label(26 if mobile else 43, 92 if mobile else 116, span, 30 if mobile else 31, "#FFF2EF", "Georgia,serif", 700)
    for j, (caption, number) in enumerate([("TOTAL", f"{total:,}"), ("DAYS ACTIVE", active),
                                           ("BEST STREAK", f"{best} days"), ("PEAK DAY", peak)]):
        x = (26 + 154*j) if mobile else (514 + 165*j)
        label(x, 159 if mobile else 64, caption, 18, "#FFD0DB")
        label(x, 203 if mobile else 116, number, 35 if mobile else 44, "#FFF5ED", "Georgia,serif", 700)
    for i, (day, level, _) in enumerate(days, left):
        col, row = divmod(i, 7)
        x, y = x0 + col * step, y0 + row * step
        side = step - (2 if mobile else 4)
        paths[level].append(f"M{x} {y}h{side}v{side}h-{side}Z")
        if day.day <= 7 and row == 0 and x + 40 < w and (not mobile or day.month % 2):
            label(x, y0-16, day.strftime("%b"), 18)
    for r, weekday in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        label(16 if mobile else 32, y0 + r*step + (11 if mobile else 15), weekday, 16 if mobile else 19)
    for level, color in enumerate(COLORS):
        if level in paths:
            out.append(f'<path fill="{color}" d="{"".join(paths[level])}"/>')
        x, y = (256+level*28, 382) if mobile else (976+level*23, 385)
        out.append(f'<rect x="{x}" y="{y}" width="18" height="18" rx="3" fill="{color}"/>')
    label(193 if mobile else 913, 398 if mobile else 401, "Less", 19)
    label(405 if mobile else 1102, 398 if mobile else 401, "More", 19)
    label(26 if mobile else 42, 461 if mobile else 401,
          f"Peak activity  /  {peak} contributions on {peak_date:%d %b %Y}", 20, "#FFDBDD")
    return "\n".join(out + ["</svg>", ""])


def write_calendar(days):
    for mobile in (False, True):
        path = TARGET.parent / "mobile" / TARGET.name if mobile else TARGET
        path.parent.mkdir(exist_ok=True)
        path.write_text(render(days, mobile), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    with urlopen(SOURCE, timeout=25) as response:
        days = read_days(response.read().decode("utf-8"))
    write_calendar(days)
    print(f"Updated {TARGET.name} through {days[-1][0]}")
