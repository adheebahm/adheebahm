import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OWNER = "adheebahm"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com"

def api_get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "adheebahm-profile-refresh"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def get_repositories():
    repos = api_get(f"{API}/users/{OWNER}/repos?per_page=100&type=owner&sort=updated")
    return [
        repo for repo in repos
        if not repo.get("private") and not repo.get("fork")
        and repo["name"].lower() != OWNER.lower()
        and repo.get("size", 0) > 1 and not repo.get("archived")
    ]

def language_data(repos):
    totals = {}
    techs = set()
    for repo in repos:
        try:
            langs = api_get(f"{API}/repos/{OWNER}/{repo['name']}/languages")
            for language, amount in langs.items():
                totals[language] = totals.get(language, 0) + amount
                techs.add(language)
        except Exception as error:
            print(f"Language lookup skipped for {repo['name']}: {error}")
        if repo["name"].lower() in {"studypal", "abrazo"}:
            techs.update({"React", "Next.js", "Tailwind CSS", "Supabase"})
    if not techs:
        techs = {"JavaScript", "Python", "TypeScript", "HTML", "CSS"}
    return totals, sorted(techs, key=lambda item: item.lower())

def project_section(repos):
    curated = {
        "StudyPal": "A student productivity app that turns deadlines and career goals into a clear daily study plan.",
        "Abrazo": "An interactive digital experience for a premium Mexican-fusion restaurant.",
        "UNO-Bot": "A Telegram bot for playing the classic UNO card game through inline queries.",
    }
    selected = sorted(repos, key=lambda item: item.get("pushed_at") or "", reverse=True)
    rows = []
    for index, repo in enumerate(selected[:8], start=1):
        name = repo["name"]
        description = repo.get("description") or curated.get(name) or "Explore the source code and project details."
        language = repo.get("language") or "Open source"
        homepage = repo.get("homepage")
        link = f"[{name}](https://github.com/{OWNER}/{name})"
        if homepage and name.lower() in {"abrazo", "studypal"}:
            link += f" · [Live site]({homepage})"
        rows.append(f"**{index:02d}**&nbsp;&nbsp;{link}<br><sub>{escape(description)} · {escape(language)}</sub>")
    if not rows:
        return "_Public projects will appear here automatically._"
    return "\n\n".join(rows)

def make_ticker(techs):
    labels = [item.upper() for item in techs]
    labels += ["GIT", "GITHUB"]
    text = "   ✦   ".join(labels) + "   ✦   "
    width, height = 1100, 54
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(font_path, 22)
    probe = Image.new("RGB", (1, 1))
    measure = ImageDraw.Draw(probe)
    period = int(measure.textlength(text, font=font)) + 32
    frames = []
    for frame_index in range(72):
        progress = frame_index / 72
        x = int(-period + progress * period)
        image = Image.new("RGB", (width, height), "#D7FF35")
        draw = ImageDraw.Draw(image)
        for start in (x, x + period, x + period * 2):
            draw.text((start + 16, 12), text, font=font, fill="#101211", stroke_width=0)
        frames.append(image)
    output = ROOT / "assets" / "tech-ticker.gif"
    output.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=55, loop=0, optimize=True)

def contribution_stats():
    today = date.today()
    start = today - timedelta(days=364)
    query = """query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){
        repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100){totalCount nodes{stargazerCount}}
        contributionsCollection(from:$from,to:$to){
          contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
        }
      }
    }"""
    body = json.dumps({"query": query, "variables": {
        "login": OWNER,
        "from": datetime.combine(start, datetime.min.time(), timezone.utc).isoformat(),
        "to": datetime.combine(today + timedelta(days=1), datetime.min.time(), timezone.utc).isoformat()
    }}).encode()
    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "adheebahm-profile-refresh"}
    request = urllib.request.Request("https://api.github.com/graphql", data=body, headers=headers)
    data = json.loads(urllib.request.urlopen(request, timeout=30).read().decode())
    user = data["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    counts = [day["contributionCount"] for day in days]
    current = 0
    index = len(counts) - 1
    if index >= 0 and counts[index] == 0:
        index -= 1
    while index >= 0 and counts[index] > 0:
        current += 1
        index -= 1
    longest = run = 0
    for count in counts:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    return {
        "contributions": calendar["totalContributions"],
        "current": current,
        "longest": longest,
        "stars": sum(item["stargazerCount"] for item in user["repositories"]["nodes"]),
        "repos": user["repositories"]["totalCount"]
    }

def make_stats(stats):
    width, height = 1100, 150
    image = Image.new("RGB", (width, height), "#0D1117")
    draw = ImageDraw.Draw(image)
    regular = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    labels = [
        ("CONTRIBUTIONS · 1 YEAR", f"{stats['contributions']:,}"),
        ("CURRENT STREAK", f"{stats['current']} days"),
        ("LONGEST STREAK", f"{stats['longest']} days"),
        ("STARS EARNED", str(stats["stars"])),
        ("PUBLIC REPOSITORIES", str(stats["repos"]))
    ]
    col_width = width // len(labels)
    for index, (label, value) in enumerate(labels):
        x = index * col_width + 22
        draw.text((x, 38), label, font=regular, fill="#A8B0B8")
        draw.text((x, 75), value, font=bold, fill="#D7FF35")
        if index:
            draw.line((index * col_width, 28, index * col_width, 126), fill="#30363D", width=1)
    draw.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, outline="#30363D", width=2)
    output = ROOT / "assets" / "stats.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, optimize=True)

def update_readme(repos):
    path = ROOT / "README.md"
    content = path.read_text(encoding="utf-8")
    start = "<!-- PROJECTS:START -->"
    end = "<!-- PROJECTS:END -->"
    section = project_section(repos)
    if start not in content or end not in content:
        raise RuntimeError("README project markers are missing; refusing to overwrite the file.")
    before, rest = content.split(start, 1)
    _, after = rest.split(end, 1)
    path.write_text(before + start + "\n\n" + section + "\n\n" + end + after, encoding="utf-8")

def main():
    repos = get_repositories()
    _, techs = language_data(repos)
    update_readme(repos)
    make_ticker(techs)
    try:
        stats = contribution_stats()
    except Exception as error:
        print(f"Contribution stats could not be refreshed: {error}")
        stats = {"contributions": 0, "current": 0, "longest": 0,
                 "stars": sum(repo.get("stargazers_count", 0) for repo in repos),
                 "repos": len(repos)}
    make_stats(stats)
    print(f"Updated profile from {len(repos)} public repositories. Ticker: {', '.join(techs)}")

if __name__ == "__main__":
    main()
