#!/usr/bin/env python3
"""Render a Chess.com rating card (SVG) from the public PubAPI. Stdlib only."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

API = "https://api.chess.com/pub/player/{user}/stats"
OUT = Path("profile/chess.svg")
MODES = (("chess_rapid", "RAPID", "#00FF9C"), ("chess_blitz", "BLITZ", "#FFD43B"),
         ("chess_bullet", "BULLET", "#FF2A6D"), ("chess_daily", "DAILY", "#00E5FF"))


def fetch(user: str, attempts: int = 3) -> dict:
    agent = f"readme-chess-card/1.0 (+https://github.com/{os.getenv('GITHUB_REPOSITORY', 'local')})"
    url = API.format(user=urllib.parse.quote(user.lower(), safe=""))
    request = urllib.request.Request(url, headers={"User-Agent": agent})
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            # Only rate limiting and server errors are worth retrying.
            if attempt == attempts or (err.code != 429 and err.code < 500):
                raise
        except urllib.error.URLError:
            if attempt == attempts:
                raise
        time.sleep(2 ** attempt)
    raise ValueError("attempts must be at least 1")


def card(x: int, label: str, color: str, data: dict) -> str:
    record = data.get("record", {})
    wins, losses, draws = (record.get(k, 0) for k in ("win", "loss", "draw"))
    games = wins + losses + draws
    rate = wins / games if games else 0.0
    current = data.get("last", {}).get("rating", "-")
    best = data.get("best", {}).get("rating", "-")
    return f'''<g transform="translate({x} 58)">
<rect width="204" height="150" rx="10" fill="#111A22" stroke="{color}" stroke-opacity=".7"/>
<text x="16" y="28" fill="{color}" font-weight="700">{label}</text>
<text x="16" y="72" fill="#FFF" font-size="34" font-weight="800">{current}</text>
<text x="16" y="96" fill="#8B949E">best: {best}</text>
<text x="16" y="118" fill="#C9D1D9">W {wins} L {losses} D {draws}</text>
<rect x="16" y="130" width="172" height="6" rx="3" fill="#21262D"/>
<rect x="16" y="130" width="{172 * rate:.1f}" height="6" rx="3" fill="{color}">
<animate attributeName="width" from="0" to="{172 * rate:.1f}" dur="1.5s"/></rect></g>'''


def render(user: str, stats: dict) -> str:
    played = [(label, color, stats[key]) for key, label, color in MODES if key in stats]
    if not played:
        raise ValueError(f"no rated games found for {user!r}")
    left = (900 - (len(played) * 218 - 14)) // 2
    cards = "".join(card(left + i * 218, *mode) for i, mode in enumerate(played))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 228" width="900" height="228">
<style>text{{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:14px}}</style>
<rect x="1" y="1" width="898" height="226" rx="12" fill="#0D1117" stroke="#00FF9C" stroke-opacity=".4"/>
<text x="22" y="35" fill="#00FF9C" font-size="17">root@emanuel:~# ./chess --user {escape(user)}</text>
{cards}</svg>'''


def main() -> int:
    user = os.getenv("CHESS_USERNAME", "").strip()
    if not user:
        print("CHESS_USERNAME is not set", file=sys.stderr)
        return 1
    svg = render(user, fetch(user))  # A failure here keeps the previous card.
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
