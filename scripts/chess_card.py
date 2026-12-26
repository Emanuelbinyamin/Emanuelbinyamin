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
         ("chess_bullet", "BULLET", "#FF2A6D"))
PUZZLE_COLOR = "#00E5FF"

# Original 24x24 line icons.
ICONS = {
    "RAPID": "M12 8v5l3 2M9 2h6M12 5a8 8 0 1 0 .1 0",
    "BLITZ": "M13 2L4 14h7l-1 8 10-13h-7z",
    "BULLET": "M12 2c3 2 4 5 4 9v8H8v-8c0-4 1-7 4-9zM8 16h8M7 22h10",
    "PUZZLES": "M4 7h5a3 3 0 1 1 6 0h5v5a3 3 0 1 0 0 6v3H4z",
}
KNIGHT = ("M7 21h11v-2c0-7 0-13-7-15L10 2 8.500 5 4 11l1.500 3 3-1 3-1"
          "c0 3-4 4-4.500 7zM5 22h14v1H5z")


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


def frame(x: int, label: str, color: str, body: str) -> str:
    return f'''<g transform="translate({x} 86)">
<rect width="204" height="166" rx="10" fill="#111A22" stroke="{color}" stroke-width="1.5"/>
<path d="{ICONS[label]}" transform="translate(14 12) scale(1.35)" fill="none" stroke="{color}"
 stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
<text x="56" y="34" fill="{color}" font-size="17" font-weight="700">{label}</text>
{body}</g>'''


def number(value: object) -> str:
    return f'<text x="16" y="88" fill="#FFF" font-size="40" font-weight="800">{value}</text>'


def line(y: int, text: str, color: str = "#C9D1D9") -> str:
    return f'<text x="16" y="{y}" fill="{color}" font-size="14">{text}</text>'


def rating_card(x: int, label: str, color: str, data: dict) -> str:
    record = data.get("record", {})
    wins, losses, draws = (record.get(k, 0) for k in ("win", "loss", "draw"))
    games = wins + losses + draws
    width = 172 * (wins / games if games else 0.0)
    body = (number(data.get("last", {}).get("rating", "-"))
            + line(112, f"best: {data.get('best', {}).get('rating', '-')}", "#8B949E")
            + line(134, f"W {wins} L {losses} D {draws}")
            + '<rect x="16" y="146" width="172" height="6" rx="3" fill="#21262D"/>'
            + f'<rect x="16" y="146" width="{width:.1f}" height="6" rx="3" fill="{color}">'
            + f'<animate attributeName="width" from="0" to="{width:.1f}" dur="1.5s"/></rect>')
    return frame(x, label, color, body)


def puzzle_card(x: int, stats: dict) -> str:
    peak = stats.get("tactics", {}).get("highest", {}).get("rating", "-")
    rush = stats.get("puzzle_rush", {}).get("best", {}).get("score", "-")
    body = (number(peak) + line(112, "peak puzzle rating", "#8B949E")
            + line(140, f"Puzzle Rush best: {rush}"))
    return frame(x, "PUZZLES", PUZZLE_COLOR, body)


def render(user: str, stats: dict) -> str:
    played = [(label, color, stats[key]) for key, label, color in MODES if key in stats]
    has_puzzles = "tactics" in stats or "puzzle_rush" in stats
    count = len(played) + has_puzzles
    if not count:
        raise ValueError(f"no chess stats found for {user!r}")
    left = (900 - (count * 218 - 14)) // 2
    cards = "".join(rating_card(left + i * 218, *mode) for i, mode in enumerate(played))
    if has_puzzles:
        cards += puzzle_card(left + len(played) * 218, stats)
    board = "".join(
        f'<rect x="{800 + col * 16}" y="{14 + row * 16}" width="16" height="16" '
        f'fill="{"#00FF9C" if (row + col) % 2 == 0 else "#1F3D33"}"/>'
        for row in range(3) for col in range(5))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 268" width="900" height="268" role="img" aria-label="Chess.com stats">
<style>text{{font-family:ui-monospace,Menlo,Consolas,monospace}}</style>
<rect x="1" y="1" width="898" height="266" rx="12" fill="#0D1117" stroke="#00FF9C" stroke-opacity=".5"/>
<path d="{KNIGHT}" transform="translate(16 8) scale(2.8)" fill="#00FF9C"/>
<text x="92" y="42" fill="#FFF" font-size="28" font-weight="800">CHESS.COM</text>
<text x="92" y="66" fill="#00FF9C" font-size="15">root@emanuel:~# ./chess --user {escape(user)}</text>
{board}{cards}</svg>'''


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
