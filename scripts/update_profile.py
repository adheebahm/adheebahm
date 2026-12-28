import json
import os
import urllib.request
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
    return [r for r in repos if not r.get("private") and not r.get("fork")
            and r["name"].lower() != OWNER.lower() and r.get("size", 0) > 1
            and not r.get("archived")]

def language_data(repos):
    totals, techs = {}, set()
    for repo in repos:
        try:
            for lang, amount in api_get(f"{API}/repos/{OWNER}/{repo['name']}/languages").items():
                totals[lang] = totals.get(lang, 0) + amount
                techs.add(lang)
        except Exception as error:
            print(f"Language lookup skipped for {repo['name']}: {error}")
    # Frameworks/tools are added only where already part of the owner's known projects.
    techs.update({"Git", "GitHub", "Python", "JavaScript", "HTML", "CSS"})
    return totals, sorted(techs, key=str.lower)

def project_section(repos):
    curated = {
        "StudyPal": "A student productivity app designed to make study planning clearer.",
        "Abrazo": "An interactive digital experience for a premium Mexican-fusion restaurant.",
        "UNO-Bot": "A Python Telegram bot project built around the classic UNO card game.",
    }
    selected = sorted(repos, key=lambda r: r.get("pushed_at") or "", reverse=True)
    rows = []
    for index, repo in enumerate(selected[:8], 1):
        name = repo["name"]
        description = repo.get("description") or curated.get(name) or "Explore the source code and project details."
        language = repo.get("language") or "Open source"
        link = f"[{name}](https://github.com/{OWNER}/{name})"
        if repo.get("homepage") and name.lower() in {"abrazo", "studypal"}:
            link += f" · [Live site]({repo['homepage']})"
        rows.append(f"**{index:02d}**&nbsp;&nbsp;{link}<br><sub>{escape(description)} · {escape(language)}</sub>")
    return "\n\n".join(rows) if rows else "_Public projects will appear here automatically._"

def make_ticker(techs):
    text = "   ✦   ".join([t.upper() for t in techs] + ["BUILD", "DESIGN", "CREATE"]) + "   ✦   "
    width, height = 1100, 54
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    period = int(measure.textlength(text, font=font)) + 32
    frames = []
    for i in range(72):
        x = int(-period + i * period / 72)
        frame = Image.new("RGB", (width, height), "#D7FF35")
        draw = ImageDraw.Draw(frame)
        for start in (x, x + period, x + 2 * period):
            draw.text((start + 16, 12), text, font=font, fill="#101211")
        frames.append(frame)
    path = ROOT / "assets" / "tech-ticker.gif"
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=65, loop=0, optimize=True)

def make_stats(repos):
    # Public REST data is available to the repository-scoped Actions token.
    user = api_get(f"{API}/users/{OWNER}")
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    values = [
        ("PUBLIC REPOSITORIES", str(user.get("public_repos", len(repos)))),
        ("STARS EARNED", str(stars)),
        ("FOLLOWERS", str(user.get("followers", 0))),
        ("FOLLOWING", str(user.get("following", 0))),
        ("ACCOUNT", "ACTIVE"),
    ]
    width, height = 1100, 150
    image = Image.new("RGB", (width, height), "#0D1117")
    draw = ImageDraw.Draw(image)
    regular = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    col = width // len(values)
    for i, (label, value) in enumerate(values):
        x = i * col + 18
        draw.text((x, 39), label, font=regular, fill="#A8B0B8")
        draw.text((x, 76), value, font=bold, fill="#D7FF35")
        if i:
            draw.line((i * col, 28, i * col, 126), fill="#30363D", width=1)
    draw.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, outline="#30363D", width=2)
    image.save(ROOT / "assets" / "stats.png", optimize=True)

def update_readme(repos):
    path = ROOT / "README.md"
    content = path.read_text(encoding="utf-8")
    start, end = "<!-- PROJECTS:START -->", "<!-- PROJECTS:END -->"
    if start not in content or end not in content:
        raise RuntimeError("README project markers are missing; refusing to overwrite.")
    before, rest = content.split(start, 1)
    _, after = rest.split(end, 1)
    path.write_text(before + start + "\n\n" + project_section(repos) + "\n\n" + end + after, encoding="utf-8")

def main():
    repos = get_repositories()
    _, techs = language_data(repos)
    update_readme(repos)
    make_ticker(techs)
    make_stats(repos)
    print(f"Updated profile from {len(repos)} public repositories. Ticker: {', '.join(techs)}")

if __name__ == "__main__":
    main()
