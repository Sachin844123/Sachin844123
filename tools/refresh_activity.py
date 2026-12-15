"""Run with Python 3.10+ to refresh the local SVG from the public GitHub calendar."""
from collections import defaultdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import urlopen

SOURCE = "https://github.com/users/Sachin844123/contributions"
TARGET = Path(__file__).resolve().parents[1] / "assets" / "contributions.svg"
COLORS = ["#39202D", "#79234A", "#AE456F", "#DC83A3", "#FFDBE3"]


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


def render(days):
    first, last = days[0][0], days[-1][0]
    total = sum(n for _, _, n in days)
    active = sum(n > 0 for _, _, n in days)
    span = f"{first:%d %b %Y} – {last:%d %b %Y}"
    left = (first.weekday() + 1) % 7
    width = 140 + 20 * ((len(days) + left + 6) // 7)
    paths = defaultdict(list)
    months = []
    for i, (day, level, _) in enumerate(days, left):
        column, row = divmod(i, 7)
        x, y = 86 + column * 20, 118 + row * 20
        paths[level].append(f"M{x+3} {y}h10q3 0 3 3v10q0 3-3 3h-10q-3 0-3-3v-10q0-3 3-3Z")
        if day.day <= 7 and row == 0 and x + 45 < width:
            months.append(f'<text x="{x}" y="101">{day:%b}</text>')

    parts = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="310" viewBox="0 0 {width} 310" role="img" aria-labelledby="gh-title">
  <title id="gh-title">{total:,} contributions on {active} days, {span}. Source: GitHub.</title>
  <defs>
    <style>
      .small {{ display:none }}
      @media (max-width:540px) {{
        .small {{ display:block }}
        .large {{ display:none }}
      }}
    </style>
    <linearGradient id="gh-wine" x2="1" y2=".2"><stop stop-color="#10070C"/><stop offset="1" stop-color="#2D0D1C"/></linearGradient>
  </defs>
  <rect width="{width}" height="310" rx="20" fill="url(#gh-wine)"/>
  <g font-family="Segoe UI,Arial,sans-serif" font-size="19" fill="#E5B5C7">
    <g class="small" font-size="39">
      <text x="70" y="71" fill="#F8F0F3" font-weight="600">{total:,} contributions</text>
      <text x="{width-70}" y="71" text-anchor="end">{active} active days</text>
      <text x="{width//2}" y="294" text-anchor="middle" font-size="34">{span}</text>
    </g>
    <g class="large">
    <text x="35" y="55" fill="#F8F0F3" font-size="32" font-weight="600">{total:,} contributions</text>
    <text x="{width-40}" y="54" text-anchor="end" font-size="25">{span}</text>
    <text x="31" y="153">Mon</text><text x="31" y="193">Wed</text><text x="31" y="233">Fri</text>
    {''.join(months)}
    <text x="35" y="288">{active} active days</text>
    <text x="{width-245}" y="288">Less</text><text x="{width-87}" y="288">More</text>
    </g>
  </g>"""]
    for level, color in enumerate(COLORS):
        parts.append(f'  <rect class="large" x="{width-195+level*21}" y="274" width="16" height="16" rx="3" fill="{color}"/>')
        if level in paths:
            parts.append(f'  <path fill="{color}" d="{"".join(paths[level])}"/>')
    return "\n".join(parts + ["</svg>", ""])


if __name__ == "__main__":
    with urlopen(SOURCE, timeout=25) as response:
        days = read_days(response.read().decode("utf-8"))
    TARGET.write_text(render(days), encoding="utf-8")
    print(f"Updated {TARGET.name} through {days[-1][0]}")
