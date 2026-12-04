"""Genera las tarjetas de estadisticas del perfil (stats.svg y lenguajes.svg).

Usa solo la libreria estandar de Python y la API GraphQL de GitHub.
Variables de entorno: GH_TOKEN, USERNAME, BRAND (opcional), OUT_DIR (opcional).
"""
import json
import os
import urllib.request
from xml.sax.saxutils import escape

BG, RED, WHITE, LIGHT, GRAY = "#2B2F33", "#CC1F2F", "#FFFFFF", "#E2E4E7", "#9AA1A8"
LANG_COLORS = [RED, LIGHT, GRAY, "#8A1E29", "#5C1D24", WHITE]
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar { totalContributions }
    }
  }
}
"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(f"Error de la API: {payload['errors']}")
    return payload["data"]["user"]


def summarize(user):
    repos = user["repositories"]["nodes"]
    langs = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            langs[edge["node"]["name"]] = langs.get(edge["node"]["name"], 0) + edge["size"]
    cc = user["contributionsCollection"]
    return {
        "contribuciones": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "repos": user["repositories"]["totalCount"],
        "estrellas": sum(r["stargazerCount"] for r in repos),
        "seguidores": user["followers"]["totalCount"],
        "lenguajes": sorted(langs.items(), key=lambda kv: kv[1], reverse=True),
    }


def mark(x, y, s=1.0):
    """Logo: onda entre llaves."""
    return f"""<g transform="translate({x} {y}) scale({s})" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M-56 -42 C-66 -42 -66 -36 -66 -28 V-10 C-66 -4 -70 -2 -75 0 C-70 2 -66 4 -66 10 V28 C-66 36 -66 42 -56 42" stroke="{WHITE}" stroke-width="5"/>
    <path d="M56 -42 C66 -42 66 -36 66 -28 V-10 C66 -4 70 -2 75 0 C70 2 66 4 66 10 V28 C66 36 66 42 56 42" stroke="{WHITE}" stroke-width="5"/>
    <line x1="-46" y1="0" x2="46" y2="0" stroke="{GRAY}" stroke-width="1.8" stroke-dasharray="3 4"/>
    <path d="M-46 0 C-32 -36 -14 -36 0 0 S32 36 46 0" stroke="{RED}" stroke-width="5.5"/>
  </g>"""


def card(width, height, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{FONT}">
  <rect width="{width}" height="{height}" rx="12" fill="{BG}"/>
  <rect x="0" y="0" width="6" height="{height}" rx="3" fill="{RED}"/>
  <text x="28" y="40" font-size="19" font-weight="600" fill="{RED}">{escape(title)}</text>
{body}
</svg>
"""


def stats_svg(d, brand):
    rows = [
        ("Contribuciones este año", d["contribuciones"]),
        ("Commits este año", d["commits"]),
        ("Repositorios públicos", d["repos"]),
        ("Estrellas recibidas", d["estrellas"]),
        ("Seguidores", d["seguidores"]),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 78 + i * 28
        body.append(f'  <circle cx="34" cy="{y - 5}" r="4" fill="{RED}"/>')
        body.append(f'  <text x="48" y="{y}" font-size="14" fill="{LIGHT}">{label}</text>')
        body.append(f'  <text x="300" y="{y}" font-size="14" font-weight="700" fill="{WHITE}" text-anchor="end">{value}</text>')
    body.append(mark(400, 120, 0.62))
    return card(495, 220, f"Estadísticas de {brand}", "\n".join(body))


def langs_svg(d):
    top = d["lenguajes"][:6]
    total = sum(size for _, size in top)
    body = []
    if not total:
        body.append(f'  <text x="28" y="110" font-size="14" fill="{GRAY}">Aún no hay código en repositorios públicos.</text>')
        return card(380, 220, "Lenguajes más usados", "\n".join(body))
    x, bar_w = 28, 324
    for i, (name, size) in enumerate(top):
        w = bar_w * size / total
        body.append(f'  <rect x="{x:.2f}" y="60" width="{w:.2f}" height="12" fill="{LANG_COLORS[i]}"/>')
        x += w
    body.insert(0, f'  <clipPath id="b"><rect x="28" y="60" width="{bar_w}" height="12" rx="6"/></clipPath>')
    body = [body[0], '  <g clip-path="url(#b)">'] + body[1:] + ["  </g>"]
    for i, (name, size) in enumerate(top):
        col, row = i % 2, i // 2
        lx, ly = 28 + col * 170, 108 + row * 34
        pct = 100 * size / total
        body.append(f'  <circle cx="{lx + 6}" cy="{ly - 5}" r="6" fill="{LANG_COLORS[i]}"/>')
        body.append(f'  <text x="{lx + 20}" y="{ly}" font-size="14" fill="{LIGHT}">{escape(name)} <tspan fill="{GRAY}">{pct:.1f}%</tspan></text>')
    return card(380, 220, "Lenguajes más usados", "\n".join(body))


def main():
    login = os.environ["USERNAME"]
    brand = os.environ.get("BRAND") or login
    out = os.environ.get("OUT_DIR", "dist")
    data = summarize(fetch(login, os.environ["GH_TOKEN"]))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(data, brand))
    with open(os.path.join(out, "lenguajes.svg"), "w", encoding="utf-8") as f:
        f.write(langs_svg(data))
    print(json.dumps({k: v for k, v in data.items() if k != "lenguajes"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
