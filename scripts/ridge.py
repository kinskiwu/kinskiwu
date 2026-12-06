"""Draw the last year of GitHub contributions as a mountain ridge: python ridge.py <login> <out.svg>."""
import datetime
import json
import os
import sys
import urllib.request

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

WIDTH, HEIGHT = 840, 220
BASE = 170
PEAK_HEIGHT = 120
TEAL, FLAG = "#5B8A8C", "#E0913A"
PINE, FOREST, MEADOW = "#3D6B52", "#5C8A66", "#7FA585"

Week = tuple[str, int]
Point = tuple[float, float]


def fetch_weeks(login: str) -> tuple[int, list[Week]]:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)

    user = (payload.get("data") or {}).get("user")
    if user is None:
        raise SystemExit(f"GitHub GraphQL returned no user for {login}: {payload.get('errors')}")

    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [
        (week["contributionDays"][0]["date"], sum(d["contributionCount"] for d in week["contributionDays"]))
        for week in calendar["weeks"]
    ]
    return calendar["totalContributions"], weeks


def smooth(values: list[float], passes: int) -> list[float]:
    for _ in range(passes):
        values = [
            (values[max(i - 1, 0)] + 2 * values[i] + values[min(i + 1, len(values) - 1)]) / 4
            for i in range(len(values))
        ]
    return values


def ridge_points(values: list[float]) -> list[Point]:
    top = max(values) or 1
    step = WIDTH / (len(values) - 1)
    # square root keeps one busy week from flattening the rest of the range
    return [(i * step, BASE - (v / top) ** 0.5 * PEAK_HEIGHT) for i, v in enumerate(values)]


def crags(points: list[Point]) -> str:
    return f"M0,{BASE} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y in points) + f" L{WIDTH},{BASE} Z"


def month_labels(weeks: list[Week]) -> str:
    first = datetime.date.fromisoformat(weeks[0][0])
    span = (datetime.date.fromisoformat(weeks[-1][0]) - first).days
    labels, month = [], first.replace(day=1)
    while True:
        month = (month + datetime.timedelta(days=32)).replace(day=1)
        x = (month - first).days / span * WIDTH
        if x > WIDTH - 20:
            return "".join(labels)
        name = month.strftime("%b").upper()
        labels.append(f'<text x="{x:.0f}" y="{BASE + 22}" text-anchor="middle" class="t">{name}</text>')
        labels.append(f'<line x1="{x:.0f}" y1="{BASE}" x2="{x:.0f}" y2="{BASE + 5}" stroke="#8B949E" stroke-opacity=".5"/>')


def render(total: int, weeks: list[Week]) -> str:
    counts = [count for _, count in weeks]
    front = ridge_points(smooth(counts, 1))
    # shifted so the distant range peeks out between the front peaks
    back = [(min(x + 36, WIDTH), BASE - (BASE - y) * 0.8 - 12) for x, y in ridge_points(smooth(counts, 3))]
    summit_index = max(range(len(counts)), key=counts.__getitem__)
    sx, sy = front[summit_index]
    summit_week = datetime.date.fromisoformat(weeks[summit_index][0]).strftime("%b %-d, %Y")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-12 -30 {WIDTH + 24} {HEIGHT + 30}" role="img" aria-label="{total} GitHub contributions in the last year, drawn as a mountain ridge. Busiest week: {summit_week}.">
<style>.t{{font:600 11px ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.12em;fill:#8B949E}}.b{{font:600 13px ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.12em;fill:{TEAL}}}</style>
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PINE}" stop-opacity=".95"/><stop offset=".5" stop-color="{FOREST}" stop-opacity=".8"/><stop offset="1" stop-color="{MEADOW}" stop-opacity=".25"/></linearGradient></defs>
<path d="{crags(back)}" fill="{TEAL}" opacity=".2" stroke-linejoin="round"/>
<path d="{crags(front)}" fill="url(#g)" stroke="{PINE}" stroke-width="1" stroke-linejoin="round"/>
<line x1="0" y1="{BASE}" x2="{WIDTH}" y2="{BASE}" stroke="#8B949E" stroke-opacity=".4"/>
<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{sx:.1f}" y2="{sy - 30:.1f}" stroke="#8B949E" stroke-width="1.5"/>
<path d="M{sx:.1f},{sy - 30:.1f} l17,6 l-17,6 Z" fill="{FLAG}"/>
<text x="{sx + 18 if sx < WIDTH - 260 else sx - 6:.1f}" y="{sy - 18:.1f}" text-anchor="{'start' if sx < WIDTH - 260 else 'end'}" class="t">SUMMIT · {summit_week.upper()}</text>
<text x="0" y="-10" class="b">{total:,} CONTRIBUTIONS · LAST 12 MONTHS</text>
{month_labels(weeks)}
</svg>"""


if __name__ == "__main__":
    login, out = sys.argv[1], sys.argv[2]
    with open(out, "w") as file:
        file.write(render(*fetch_weeks(login)))
