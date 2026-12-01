#!/usr/bin/env python3
"""Refresh the curated and recent public repository galleries without touching other README content."""

from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
USER_AGENT = "cosmic-profile-portfolio/1.0"
STARTS = ("AUTO-FEATURED", "AUTO-RECENT")

CATEGORY_RULES = {
    "Aerospace": ("aerospace", "aircraft", "propulsion", "flight", "avionics", "turbine"),
    "Space Science": ("asteroid", "orbital", "spaceflight", "nasa", "space science", "mission analysis", "satellite"),
    "Astronomy": ("astronomy", "astronomical", "cosmos", "celestial", "telescope", "astrophysics"),
    "Artificial Intelligence": ("artificial intelligence", " ai ", "neural", "llm", "agentic"),
    "Machine Learning": ("machine learning", "scikit-learn", "pytorch", "tensorflow", "prediction", "classifier"),
    "Data Science": ("data science", "analytics", "dataset", "visualization", "data analysis"),
    "Weather": ("weather", "forecast", "meteorology", "air quality", "climate", "radar"),
    "Engineering": ("engineering", "simulation", "mechanical", "cad", "finite element", "control system"),
    "Scientific Computing": ("scientific computing", "numerical", "computational", "physics", "optimization", "solver"),
    "Automation": ("automation", "workflow", "bot", "scraper", "scheduled task"),
    "Web Development": ("web app", "website", "frontend", "backend", "react", "next.js", "typescript"),
    "Software Tools": ("developer tool", "cli", "library", "utility", "tooling", "framework"),
}

PALETTES = {
    "Space Science": ("#70e1f5", "#a48bff", "#ef8fc7"),
    "Astronomy": ("#9aa7ff", "#78dff2", "#db8bdb"),
    "Aerospace": ("#72d8ef", "#92a9ff", "#c1a2ff"),
    "Artificial Intelligence": ("#8cdcff", "#a38cff", "#ef91cf"),
    "Machine Learning": ("#81e0ed", "#9b9cff", "#df8ecb"),
    "Data Science": ("#79d8ee", "#92a8ff", "#d78dc5"),
    "Weather": ("#75dff2", "#8fa9ff", "#b58cff"),
    "Engineering": ("#78dff2", "#83b7eb", "#b195ec"),
    "Scientific Computing": ("#73dff0", "#a198ff", "#dc91d2"),
    "Automation": ("#73dff0", "#8eaaff", "#b78eea"),
    "Web Development": ("#6fd8ed", "#958fff", "#d58cce"),
    "Software Tools": ("#78dff2", "#a59dff", "#dc91d2"),
    "General": ("#78dff2", "#9b8fff", "#db8fc8"),
}

MOTIFS = {
    "Space Science": '<ellipse cx="744" cy="111" rx="96" ry="35" transform="rotate(-24 744 111)"/><circle cx="744" cy="111" r="25"/><circle cx="818" cy="76" r="5"/>',
    "Astronomy": '<circle cx="770" cy="108" r="49"/><circle cx="770" cy="108" r="37"/><path d="M732 108q38-33 76 0-38 33-76 0z"/><circle cx="770" cy="108" r="12"/>',
    "Aerospace": '<path d="M755 55l18 49 55 11-55 10-18 49-11-49-52-10 52-11z"/><path d="M691 164h136M720 181h84"/>',
    "Artificial Intelligence": '<g fill="none"><path d="M714 77l44 25 50-28m-50 28 22 44-50 14m28-58 52 39"/><circle cx="714" cy="77" r="7"/><circle cx="758" cy="102" r="8"/><circle cx="808" cy="74" r="7"/><circle cx="780" cy="146" r="7"/><circle cx="730" cy="160" r="7"/><circle cx="832" cy="141" r="7"/></g>',
    "Machine Learning": '<path d="M706 145c33-56 77-76 133-60m-125 83c43-44 80-54 122-45"/><circle cx="716" cy="132" r="5"/><circle cx="752" cy="99" r="5"/><circle cx="795" cy="86" r="5"/><circle cx="831" cy="94" r="5"/><circle cx="741" cy="163" r="5"/><circle cx="803" cy="144" r="5"/>',
    "Data Science": '<path d="M704 154h143M720 145v-28h18v28m15 0V91h18v54m15 0V74h18v71m15 0v-39h18v39"/><path d="M711 102l35-22 30 11 39-34"/>',
    "Weather": '<circle cx="780" cy="78" r="24"/><path d="M729 133c-23 0-23-29-3-33 3-26 37-28 47-7 24-10 45 19 26 37-5 5-12 6-20 6h-50zM739 153l-8 16m34-16-8 16m35-16-8 16"/>',
    "Engineering": '<path d="M694 68h154v95H694zM711 82h119v67H711zM694 179h154M719 163v16m104-16v16"/><path d="M720 137l27-29 19 18 24-33 28 24"/>',
    "Scientific Computing": '<path d="M708 72h138v92H708zM725 93h104M725 111h82M725 129h92M725 147h69"/><path d="M741 180h72m-54-16v16m37-16v16"/>',
    "Automation": '<path d="M718 82h105v76H718zM741 64h59m-29 18V64"/><circle cx="752" cy="115" r="7"/><circle cx="790" cy="115" r="7"/><path d="M748 139h47m-24 19v20m-29 0h58"/>',
    "Web Development": '<rect x="700" y="67" width="148" height="97" rx="7"/><path d="M700 88h148M716 78h2m10 0h2m10 0h2M724 108l-14 11 14 11m34-22 14 11-14 11m-8-2-10 23"/>',
    "Software Tools": '<path d="M731 68h70l28 28v71H731zM801 68v30h28M747 117h62m-62 18h62m-62 18h42"/>',
    "General": '<ellipse cx="774" cy="112" rx="79" ry="31" transform="rotate(-23 774 112)"/><circle cx="774" cy="112" r="21"/><circle cx="836" cy="84" r="5"/>',
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def tidy(value: object, limit: int = 190) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip().replace("|", "¦")
    if len(text) > limit:
        text = text[: limit - 1].rsplit(" ", 1)[0] + "…"
    return text


def classify(repo: dict, overrides: dict[str, str]) -> str:
    name = str(repo.get("name", ""))
    if name in overrides:
        return overrides[name]
    blob = f" {name} {repo.get('description') or ''} {' '.join(repo.get('topics') or [])} {repo.get('language') or ''} ".lower()
    scored = []
    for category, phrases in CATEGORY_RULES.items():
        score = sum(blob.count(phrase) for phrase in phrases)
        if score:
            scored.append((score, category))
    scored.sort(reverse=True)
    if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0]):
        return "General"
    return scored[0][1]


def request(url: str, token: str | None = None, accept: str = "application/vnd.github+json", max_bytes: int = 8_000_000):
    headers = {"Accept": accept, "User-Agent": USER_AGENT, "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            if int(response.headers.get("Content-Length") or 0) > max_bytes:
                raise RuntimeError(f"Response exceeds the {max_bytes}-byte safety limit: {url}")
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise RuntimeError(f"Response exceeds the {max_bytes}-byte safety limit: {url}")
            return body, response.headers
    except urllib.error.HTTPError as exc:
        message = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"GitHub returned HTTP {exc.code} for {url}: {message}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach GitHub API for {url}: {exc}") from exc


def fetch_repositories(username: str, token: str | None, api: str) -> list[dict]:
    url = f"{api.rstrip('/')}/users/{urllib.parse.quote(username)}/repos?type=owner&sort=created&direction=desc&per_page=100"
    items: list[dict] = []
    while url:
        raw, headers = request(url, token)
        try:
            page = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("GitHub returned invalid JSON for the repository list") from exc
        if not isinstance(page, list):
            raise RuntimeError("GitHub returned an unexpected repository-list response")
        items.extend(page)
        link = headers.get("Link", "")
        match = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = match.group(1) if match else ""
    return items


def repository_preview(repo: dict, token: str | None, api: str) -> tuple[str, bytes] | None:
    """Download one README image from the repository's own raw GitHub path."""
    owner = repo.get("owner", {}).get("login") or str(repo.get("full_name", "")).split("/", 1)[0]
    name = str(repo.get("name", ""))
    if not owner or not name:
        return None
    try:
        metadata_raw, _ = request(f"{api.rstrip('/')}/repos/{owner}/{name}/readme", token, max_bytes=200_000)
        metadata = json.loads(metadata_raw)
        readme_url = str(metadata.get("download_url") or "")
        readme_parts = urllib.parse.urlsplit(readme_url)
        own_repo_prefix = f"/{owner}/{name}/"
        if readme_parts.hostname != "raw.githubusercontent.com" or not readme_parts.path.startswith(own_repo_prefix):
            return None
        readme, _ = request(readme_url, token, "application/vnd.github.raw", max_bytes=1_000_000)
    except (RuntimeError, json.JSONDecodeError, AttributeError, TypeError):
        return None
    text = readme.decode("utf-8", "replace")
    candidates = re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text)
    candidates += re.findall(r'<img\b[^>]*\bsrc=["\']([^"\']+)', text, flags=re.I)
    for candidate in candidates:
        candidate = candidate.strip().strip("<>")
        if re.search(r"(?:badge|logo|avatar|icon)", candidate, flags=re.I):
            continue
        image_url = urllib.parse.urljoin(readme_url, candidate)
        parts = urllib.parse.urlsplit(image_url)
        path = urllib.parse.unquote(parts.path)
        if parts.hostname != "raw.githubusercontent.com" or not path.startswith(own_repo_prefix):
            continue
        extension = Path(path).suffix.lower()
        if extension not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}:
            continue
        try:
            body, headers = request(image_url, token, "image/*", max_bytes=1_000_000)
        except RuntimeError:
            continue
        if str(headers.get("Content-Type", "")).lower().startswith("image/"):
            return f"assets/previews/{name.casefold()}{extension}", body
    return None


def normalized_repositories(repositories: list[dict], config: dict) -> list[dict]:
    excluded = {str(x).casefold() for x in config.get("excluded_repositories", [])}
    filtered = []
    for repo in repositories:
        name = str(repo.get("name") or "")
        if not name or name.casefold() in excluded:
            continue
        if repo.get("visibility", "public") != "public" or repo.get("private") is True:
            continue
        if config.get("exclude_forks", True) and repo.get("fork"):
            continue
        if config.get("exclude_archived", True) and repo.get("archived"):
            continue
        if int(repo.get("size") or 0) <= 0:
            continue
        repo["category"] = classify(repo, config.get("category_overrides", {}))
        filtered.append(repo)
    return filtered


def stable_seed(name: str) -> int:
    return sum((i + 1) * ord(ch) for i, ch in enumerate(name))


def star_shapes(seed: int, width: int, height: int, count: int, left: int = 18, right: int | None = None) -> str:
    rng = random.Random(seed)
    right = right or width - 18
    nodes = []
    for _ in range(count):
        x, y = rng.randint(left, right), rng.randint(8, height - 8)
        radius = rng.choice((0.35, 0.45, 0.6, 0.8, 1.0, 1.35))
        opacity = round(rng.uniform(0.22, 0.8), 2)
        nodes.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="#e2efff" opacity="{opacity}"/>')
    for _ in range(max(8, count // 5)):
        x, y = rng.randint(left, right), rng.randint(8, height - 8)
        nodes.append(f'<circle cx="{x}" cy="{y}" r="2.2" fill="#91aaff" opacity=".16"/>')
    return "".join(nodes)


def texture_defs(seed: int, accents: tuple[str, str, str]) -> str:
    a, b, c = accents
    return f'''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#03050b"/><stop offset=".52" stop-color="#091322"/><stop offset="1" stop-color="#100d20"/></linearGradient>
<radialGradient id="nebulaA"><stop stop-color="{a}" stop-opacity=".42"/><stop offset=".32" stop-color="{b}" stop-opacity=".19"/><stop offset="1" stop-color="{b}" stop-opacity="0"/></radialGradient>
<radialGradient id="nebulaB"><stop stop-color="{c}" stop-opacity=".25"/><stop offset=".5" stop-color="{a}" stop-opacity=".11"/><stop offset="1" stop-color="{a}" stop-opacity="0"/></radialGradient>
<pattern id="micro" width="17" height="17" patternUnits="userSpaceOnUse"><circle cx="2" cy="5" r=".45" fill="#b9c9e4" opacity=".18"/><circle cx="12" cy="13" r=".35" fill="#a9bce0" opacity=".13"/><path d="M0 16.5H17" stroke="#98acd0" stroke-opacity=".025"/></pattern>
<pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse"><path d="M36 0H0V36" fill="none" stroke="#8ba6d4" stroke-opacity=".07" stroke-width=".7"/></pattern>
</defs>'''


def make_section_svg(label: str, seed: int, accent: str, motif: str = "") -> str:
    width, height = 1000, 96
    a = (accent, "#9e8aff", "#de8ec8")
    texture = texture_defs(seed, a)
    stars = star_shapes(seed, width, height, 72)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="96" viewBox="0 0 1000 96" role="img" aria-labelledby="t d">
<title id="t">{esc(label)} — cosmic instrument panel</title><desc id="d">A fine star field, dispersed nebula dust, faint coordinate grid and orbital route.</desc>
{texture}<rect width="1000" height="96" rx="12" fill="url(#bg)"/><ellipse cx="245" cy="64" rx="310" ry="105" fill="url(#nebulaA)"/><ellipse cx="735" cy="25" rx="245" ry="86" fill="url(#nebulaB)"/><rect width="1000" height="96" rx="12" fill="url(#micro)"/><rect width="1000" height="96" rx="12" fill="url(#grid)"/>
{stars}<path d="M18 13H982M18 82H982" stroke="#9db4d8" stroke-opacity=".2"/><path d="M26 30h86m18 0h34m-138 5h42" stroke="{accent}" stroke-opacity=".7"/><path d="M680 68C758 8 853 7 971 54" fill="none" stroke="{accent}" stroke-opacity=".42" stroke-width="1"/><circle cx="838" cy="24" r="2.5" fill="{accent}"/>{motif}
<text x="180" y="57" fill="#dbe8f7" font-family="monospace" font-size="15" letter-spacing="3">{esc(label.upper())}</text><text x="182" y="74" fill="#879bb9" font-family="monospace" font-size="8" letter-spacing="2">DEEP FIELD / FLIGHT TELEMETRY / {seed % 97:02d}</text>
</svg>'''


def make_footer_svg() -> str:
    seed = 9317
    texture = texture_defs(seed, ("#59bfe5", "#9173e9", "#ce79b6"))
    stars = star_shapes(seed, 1000, 100, 104)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="100" viewBox="0 0 1000 100" role="img" aria-labelledby="t d"><title id="t">Distant galaxy and orbital trace</title><desc id="d">A softly lit distant galaxy above a fine star field with a telemetry path.</desc>{texture}<rect width="1000" height="100" rx="12" fill="url(#bg)"/><ellipse cx="715" cy="43" rx="310" ry="100" fill="url(#nebulaA)"/><ellipse cx="723" cy="45" rx="76" ry="19" fill="none" stroke="#a38fff" stroke-opacity=".44" transform="rotate(-18 723 45)"/><ellipse cx="723" cy="45" rx="45" ry="12" fill="none" stroke="#6dd8ee" stroke-opacity=".34" transform="rotate(20 723 45)"/><circle cx="723" cy="45" r="4" fill="#e3e7ff" opacity=".65"/><rect width="1000" height="100" rx="12" fill="url(#micro)"/>{stars}<path d="M28 78H366c110 0 173-58 285-58" fill="none" stroke="#6fd9ed" stroke-opacity=".45"/><text x="34" y="38" fill="#b8cae2" font-family="monospace" font-size="9" letter-spacing="2">END OF TRANSMISSION / CONTINUE EXPLORING</text></svg>'''


def make_hero_svg() -> str:
    seed = 881
    texture = texture_defs(seed, ("#56c9ef", "#856ce0", "#d366ad"))
    stars = star_shapes(seed, 1200, 360, 210, 26, 1174)
    rng = random.Random(seed + 1)
    dust = "".join(
        f'<circle cx="{rng.randint(620, 1150)}" cy="{rng.randint(20, 335)}" r="{rng.uniform(.35, 1.25):.2f}" fill="#b8b1ff" opacity="{rng.uniform(.04, .2):.2f}"/>'
        for _ in range(120)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="360" viewBox="0 0 1200 360" role="img" aria-labelledby="t d">
<title id="t">MiliMonster — cosmic engineering and space science</title><desc id="d">A layered midnight nebula, dense stars, dust clouds, coordinate grid and small spacecraft on intersecting orbits.</desc>{texture}
<rect width="1200" height="360" rx="18" fill="url(#bg)"/><ellipse cx="860" cy="70" rx="460" ry="205" fill="url(#nebulaA)"/><ellipse cx="1002" cy="280" rx="405" ry="176" fill="url(#nebulaB)"/><ellipse cx="738" cy="185" rx="260" ry="125" fill="url(#nebulaA)" opacity=".53"/><rect width="1200" height="360" rx="18" fill="url(#micro)"/><rect width="1200" height="360" rx="18" fill="url(#grid)"/>{dust}{stars}
<path d="M24 78H1176M24 286H1176" stroke="#9eb1d2" stroke-opacity=".23"/><path d="M38 94v10m8-10v6m8-6v10m8-10v6m8-6v10m8-10v6" stroke="#6dd9ef" stroke-opacity=".65"/><text x="44" y="61" fill="#a9bdd7" font-family="monospace" font-size="11" letter-spacing="2.5">ENGINEERING / COMPUTATION / SPACE SCIENCE</text>
<text x="68" y="174" fill="#f0f5fb" font-family="Arial,Helvetica,sans-serif" font-size="58" font-weight="700">MiliMonster</text><text x="70" y="214" fill="#b1c5dc" font-family="monospace" font-size="15" letter-spacing="1.5">MECHANICAL ENGINEERING STUDENT</text><text x="70" y="248" fill="#73dff2" font-family="monospace" font-size="12" letter-spacing="2">LEARN / BUILD / ITERATE</text>
<ellipse cx="1002" cy="186" rx="168" ry="61" fill="none" stroke="#74d9ed" stroke-opacity=".72" stroke-width="1.4" transform="rotate(-22 1002 186)"/><ellipse cx="1002" cy="186" rx="111" ry="40" fill="none" stroke="#b19cff" stroke-opacity=".45" transform="rotate(32 1002 186)"/><circle cx="1002" cy="186" r="28" fill="#0e2438" stroke="#79dff1" stroke-opacity=".8"/><circle cx="1002" cy="186" r="19" fill="#17334a"/><path d="M991 188l11-17 11 17-11 12z" fill="#d9efff"/><path d="M995 184l-13-5 5 12m26-7 13-5-5 12" fill="#75d9f4"/><path d="M1002 199v10" stroke="#bbaaff" stroke-width="2"/><circle cx="1121" cy="133" r="4" fill="#e1c4fa"/><text x="1059" y="306" fill="#a0b3ce" font-family="monospace" font-size="10" letter-spacing="1.8">ORBITAL SYSTEMS // 01</text><text x="44" y="328" fill="#a2b3ce" font-family="monospace" font-size="10" letter-spacing="1.4">ENGINEERING · RESEARCH · EXPLORATION</text><path d="M1108 328h48m-48 5h28" stroke="#75d9f4" stroke-opacity=".72"/>
</svg>'''


def make_backgrounds() -> dict[str, str]:
    shared = texture_defs(777, ("#62cde9", "#9177e5", "#d279ba"))
    return {
        "deep-space.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="600" viewBox="0 0 1200 600">{shared}<rect width="1200" height="600" fill="url(#bg)"/><ellipse cx="790" cy="210" rx="480" ry="245" fill="url(#nebulaA)"/><ellipse cx="375" cy="430" rx="405" ry="205" fill="url(#nebulaB)"/><rect width="1200" height="600" fill="url(#micro)"/><rect width="1200" height="600" fill="url(#grid)"/>{star_shapes(777, 1200, 600, 460)}</svg>''',
        "nebula-texture.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">{shared}<rect width="640" height="360" fill="#040711"/><ellipse cx="185" cy="205" rx="285" ry="155" fill="url(#nebulaA)"/><ellipse cx="470" cy="85" rx="230" ry="170" fill="url(#nebulaB)"/><rect width="640" height="360" fill="url(#micro)"/>{star_shapes(632, 640, 360, 180)}</svg>''',
        "starfield.svg": f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="320" viewBox="0 0 512 320">{shared}<rect width="512" height="320" fill="#03060d"/><rect width="512" height="320" fill="url(#micro)"/><rect width="512" height="320" fill="url(#grid)"/>{star_shapes(512, 512, 320, 220)}</svg>''',
    }


def make_stats_svg(repositories: list[dict]) -> str:
    public = [r for r in repositories if r.get("visibility", "public") == "public" and not r.get("private", False)]
    stars = sum(int(r.get("stargazers_count") or 0) for r in public)
    forks = sum(int(r.get("forks_count") or 0) for r in public)
    languages: dict[str, int] = {}
    for repo in public:
        if repo.get("language"):
            lang = str(repo["language"])
            languages[lang] = languages.get(lang, 0) + 1
    top = " · ".join(f"{esc(k)} {v}" for k, v in sorted(languages.items(), key=lambda x: (-x[1], x[0]))[:4]) or "Awaiting public projects"
    texture = texture_defs(124, ("#60c8e9", "#8d78df", "#d17ab7"))
    starscape = star_shapes(124, 900, 170, 90)
    tiles = [("PORTFOLIO REPOSITORIES", str(len(public))), ("STARS", str(stars)), ("FORKS", str(forks))]
    stats = "".join(f'<rect x="{34 + i*280}" y="45" width="254" height="70" rx="10" fill="#07101d" fill-opacity=".82" stroke="#6dbbd5" stroke-opacity=".23"/><text x="{52 + i*280}" y="70" fill="#95abc8" font-family="monospace" font-size="9" letter-spacing="1.4">{label}</text><text x="{52 + i*280}" y="101" fill="#eef5ff" font-family="Arial,sans-serif" font-size="25" font-weight="700">{value}</text>' for i, (label, value) in enumerate(tiles))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="170" viewBox="0 0 900 170" role="img" aria-labelledby="t d"><title id="t">Public repository telemetry dashboard</title><desc id="d">Daily refreshed repository, star, fork, and language counts from public GitHub repositories.</desc>{texture}<rect width="900" height="170" rx="15" fill="url(#bg)"/><ellipse cx="120" cy="166" rx="320" ry="115" fill="url(#nebulaA)"/><ellipse cx="810" cy="10" rx="235" ry="110" fill="url(#nebulaB)"/><rect width="900" height="170" fill="url(#micro)"/><rect width="900" height="170" fill="url(#grid)"/>{starscape}{stats}<text x="38" y="140" fill="#9db2cc" font-family="monospace" font-size="9" letter-spacing="1.2">LANGUAGE SIGNAL / {top}</text><text x="735" y="156" fill="#6fd8ed" font-family="monospace" font-size="8" letter-spacing="1">UPDATED DAILY</text></svg>'''


def card_svg(repo: dict, category: str, language: str) -> str:
    name = str(repo.get("name", "Project"))
    description = tidy(repo.get("description") or "Public project; open the repository for details.", 120)
    accents = PALETTES.get(category, PALETTES["General"])
    texture = texture_defs(stable_seed(name), accents)
    stars = star_shapes(stable_seed(name), 900, 232, 108, 16, 884)
    motif = MOTIFS.get(category, MOTIFS["General"])
    safe_name, safe_category = esc(name), esc(category.upper())
    short_desc = esc(description)
    lang = esc(language or "PUBLIC REPOSITORY")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="232" viewBox="0 0 900 232" role="img" aria-labelledby="t d">
<title id="t">{safe_name} — {safe_category} mission card</title><desc id="d">A textured midnight star field with nebula dust, technical plotting marks and category artwork.</desc>{texture}
<rect width="900" height="232" rx="16" fill="url(#bg)"/><ellipse cx="218" cy="215" rx="310" ry="130" fill="url(#nebulaA)"/><ellipse cx="770" cy="14" rx="200" ry="105" fill="url(#nebulaB)"/><rect width="900" height="232" rx="16" fill="url(#micro)"/><rect width="900" height="232" rx="16" fill="url(#grid)"/>{stars}
<path d="M20 48H880M20 207H880" stroke="#a9bbd6" stroke-opacity=".23"/><path d="M26 62h64m12 0h26m-102 5h38" stroke="{accents[0]}" stroke-opacity=".65"/><text x="32" y="34" fill="{accents[0]}" font-family="monospace" font-size="10" letter-spacing="2.2">MISSION FILE / {safe_category}</text>
<text x="34" y="112" fill="#f0f5fb" font-family="Arial,Helvetica,sans-serif" font-size="34" font-weight="700">{safe_name}</text><text x="36" y="141" fill="#b7c8dd" font-family="Arial,Helvetica,sans-serif" font-size="13">{short_desc}</text><text x="36" y="182" fill="#9db0c9" font-family="monospace" font-size="10" letter-spacing="1.2">{lang}</text>
<g fill="none" stroke="{accents[0]}" stroke-opacity=".76" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{motif}</g><text x="754" y="221" fill="#8195b2" font-family="monospace" font-size="8" letter-spacing="1.3">DEEP FIELD // {stable_seed(name) % 999:03d}</text></svg>'''


def update_marked_section(readme: str, name: str, content: str) -> str:
    start_marker = f"<!-- {name}-START -->"
    end_marker = f"<!-- {name}-END -->"
    if readme.count(start_marker) != 1 or readme.count(end_marker) != 1:
        raise RuntimeError(f"README must contain exactly one pair of {name} markers")
    start = readme.index(start_marker) + len(start_marker)
    end = readme.index(end_marker)
    if end < start:
        raise RuntimeError(f"README marker order is invalid for {name}")
    return readme[:start] + "\n" + content.rstrip() + "\n" + readme[end:]


def project_card(repo: dict, config: dict, index: int, kind: str) -> str:
    name = repo["name"]
    key = name.casefold()
    overrides = config.get("description_overrides", {})
    description = tidy(overrides.get(name, repo.get("description") or "Public repository; see the project README for details."), 210 if kind == "featured" else 150)
    category = (config.get("featured_details", {}).get(name, {}).get("category") if kind == "featured" else None) or repo.get("category", "General")
    language = repo.get("language") or ""
    details = config.get("featured_details", {}).get(name, {}) if kind == "featured" else {}
    display = config.get("display", {})
    topics = (repo.get("topics") or [])[: int(display.get("max_topics", 3))]
    pill_values = list(details.get("technologies") or [])
    if display.get("show_language", True) and language:
        pill_values.append(language)
    if display.get("show_topics", True):
        pill_values.extend(topics)
    pill_values = list(dict.fromkeys(value for value in pill_values if value))
    pills = " ".join(f"`{esc(topic)}`" for topic in pill_values) or f"`{esc(category)}`"
    image_overrides = config.get("preview_image_overrides", {})
    preview_path = str(image_overrides.get(name) or "")
    if preview_path and (preview_path.startswith("/") or ".." in Path(preview_path).parts or not preview_path.startswith("assets/")):
        preview_path = ""
    preview_path = preview_path or str(repo.get("_owned_preview", ""))
    asset_name = f"{kind}-{key}.svg"
    art = f"assets/cards/{asset_name}"
    links = [f"[Repository ↗]({repo.get('html_url', '')})"]
    homepage = config.get("homepage_overrides", {}).get(name) or repo.get("homepage")
    if homepage:
        url = str(homepage).strip()
        if url and not url.startswith(("https://", "http://")):
            url = "https://" + url
        links.append(f"[Live site ↗]({url})")
    if preview_path:
        links.append(f"[Repository preview ↗](./{preview_path})")
    star = f" · `★ {int(repo.get('stargazers_count') or 0)}` · `⑂ {int(repo.get('forks_count') or 0)}`" if display.get("show_stars", True) else ""
    recent = " · `NEW`" if kind == "recent" else ""
    created = str(repo.get("created_at", ""))[:10]
    updated = str(repo.get("updated_at", ""))[:10]
    dates = " · ".join(f"{label} {value}" for label, value in (("created", created), ("updated", updated)) if value)
    width = "100%" if kind == "featured" else "50%"
    return f'''<td width="{width}" valign="top">

<a href="{esc(repo.get('html_url', ''))}"><img src="./{art}" alt="{esc(name)} {esc(category)} project artwork" width="100%" /></a>
{f'<br /><a href="./{esc(preview_path)}"><img src="./{esc(preview_path)}" alt="Locally stored README preview for {esc(name)}" width="68%" /></a>' if preview_path else ''}

**{esc(name)}** · `{esc(category.upper())}`{recent}{star}  
{esc(description)}

{pills}

`{esc(dates or 'PUBLIC REPOSITORY')}`

{' · '.join(links)}

</td>'''


def render_gallery(items: list[dict], config: dict, kind: str) -> str:
    if not items:
        return "_No matching public projects are available yet._"
    rows = []
    if kind == "featured":
        for index, repo in enumerate(items):
            card = project_card(repo, config, index + 1, kind).replace('width="50%"', 'width="100%"')
            rows.append(f"<tr>\n{card}\n</tr>")
        return "<table>\n" + "\n".join(rows) + "\n</table>"
    for start in range(0, len(items), 2):
        left = project_card(items[start], config, start + 1, kind)
        right = project_card(items[start + 1], config, start + 2, kind) if start + 1 < len(items) else '<td width="50%"></td>'
        rows.append(f"<tr>\n{left}\n{right}\n</tr>")
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def load_config(root: Path) -> dict:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("Install the dependencies in requirements.txt before running the gallery updater") from exc
    try:
        config = yaml.safe_load((root / "config" / "projects.yml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError(f"Could not read config/projects.yml: {exc}") from exc
    if not isinstance(config, dict):
        raise RuntimeError("config/projects.yml must contain a YAML mapping")
    if not isinstance(config.get("username"), str) or not config["username"].strip():
        raise RuntimeError("config/projects.yml needs a non-empty username")
    if not isinstance(config.get("featured_repositories", []), list):
        raise RuntimeError("featured_repositories must be a list")
    return config


def update(root: Path, config: dict, repositories: list[dict], token: str | None, api: str, discover_previews: bool = False) -> None:
    readme_path = root / "README.md"
    original = readme_path.read_text(encoding="utf-8")
    repos = normalized_repositories(repositories, config)
    by_name = {r["name"]: r for r in repos}
    featured_names = config.get("featured_repositories", [])
    featured = [by_name[name] for name in featured_names if name in by_name]
    featured_keys = {r["name"].casefold() for r in featured}
    recent_limit = max(0, min(int(config.get("recent_limit", 4)), 12))
    recent = sorted((r for r in repos if r["name"].casefold() not in featured_keys),
                    key=lambda r: (r.get("created_at") or "", r.get("updated_at") or ""), reverse=True)[:recent_limit]

    preview_files: dict[Path, bytes] = {}
    if discover_previews:
        for repo in featured + recent:
            if config.get("preview_image_overrides", {}).get(repo["name"]):
                continue
            preview = repository_preview(repo, token, api)
            if preview:
                repo["_owned_preview"] = preview[0]
                preview_files[root / preview[0]] = preview[1]

    cards = root / "assets" / "cards"
    artwork: dict[Path, str] = {}
    for label, seed, color in [
        ("01 / Profile telemetry", 101, "#63cce9"),
        ("02 / Mission status", 211, "#71cde4"),
        ("03 / Featured missions", 307, "#a58df0"),
        ("04 / Engineering toolkit", 401, "#73c6e7"),
        ("05 / Activity telemetry", 503, "#73d7ec"),
        ("06 / Research interests", 601, "#ad8ee8"),
        ("07 / Recent public projects", 701, "#d187c7"),
    ]:
        slug = label.split("/", 1)[1].strip().split(" ", 1)[0].lower()
        if slug == "profile": filename = "section-profile.svg"
        elif slug == "mission": filename = "section-mission.svg"
        elif slug == "featured": filename = "section-missions.svg"
        elif slug == "engineering": filename = "section-toolkit.svg"
        elif slug == "activity": filename = "section-telemetry.svg"
        elif slug == "research": filename = "section-research.svg"
        else: filename = "section-recent.svg"
        artwork[root / "assets" / "dividers" / filename] = make_section_svg(label, seed, color)
    artwork[root / "assets" / "dividers" / "footer-orbit.svg"] = make_footer_svg()
    artwork[root / "assets" / "banners" / "cosmic-header.svg"] = make_hero_svg()
    artwork[cards / "stats-dashboard.svg"] = make_stats_svg(repos)
    artwork[cards / "project-card-template.svg"] = card_svg({"name": "PROJECT TITLE", "description": "A category-specific card from public repository metadata."}, "General", "TECHNOLOGY / DATA")
    for name, content in make_backgrounds().items():
        artwork[root / "assets" / "backgrounds" / name] = content
    artwork[root / "assets" / "icons" / "telemetry.svg"] = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><circle cx="16" cy="16" r="12" fill="none" stroke="#75d9f4" stroke-opacity=".7"/><path d="M5 16h7l3-6 4 12 3-6h5" fill="none" stroke="#b3a1ff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'

    for kind, items in (("featured", featured), ("recent", recent)):
        for repo in items:
            category = (config.get("featured_details", {}).get(repo["name"], {}).get("category") if kind == "featured" else None) or repo["category"]
            language = repo.get("language") or "Public repository"
            filename = f"{kind}-{repo['name'].casefold()}.svg"
            artwork[cards / filename] = card_svg(repo, category, language)

    new_readme = update_marked_section(original, "AUTO-FEATURED", render_gallery(featured, config, "featured"))
    new_readme = update_marked_section(new_readme, "AUTO-RECENT", render_gallery(recent, config, "recent"))
    # All network reads and README validation finish before any output file changes.
    for path, content in preview_files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(path)
    for path, content in artwork.items():
        atomic_write(path, content)
    if new_readme != original:
        atomic_write(readme_path, new_readme)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="portfolio directory (defaults to this checkout)")
    parser.add_argument("--api", default=os.environ.get("GITHUB_API_URL", API), help=argparse.SUPPRESS)
    parser.add_argument("--repositories-file", type=Path, help="offline repository JSON for previews and tests")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        config = load_config(root)
        if args.repositories_file:
            data = json.loads(args.repositories_file.read_text(encoding="utf-8"))
            repositories = data.get("repositories", data) if isinstance(data, dict) else data
            if not isinstance(repositories, list):
                raise RuntimeError("offline repository data must be a JSON list or {\"repositories\": [...]}")
        else:
            repositories = fetch_repositories(config["username"], os.environ.get("GITHUB_TOKEN"), args.api)
        update(root, config, repositories, os.environ.get("GITHUB_TOKEN"), args.api, discover_previews=not bool(args.repositories_file))
    except (OSError, json.JSONDecodeError, RuntimeError, ValueError) as exc:
        print(f"Portfolio update stopped safely: {exc}", file=sys.stderr)
        return 1
    print(f"Updated portfolio markers and artwork from {len(repositories)} public repository records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
