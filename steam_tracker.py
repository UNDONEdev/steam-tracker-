#!/usr/bin/env python3

from typing import Optional, Any
from pathlib import Path
import argparse
import datetime as dt
import time
import json
import html
import subprocess
import copy


# ---------- DEFAULT CONFIG ----------
DEFAULT_CONFIG: dict[str, list[dict[str, Any]]] = {
    "tracked_games": [
        {"title": "Hades", "min_percentage_off": 40},
        {"title": "RimWorld", "min_percentage_off": 30},
    ],
    "recommended_4star_games": [
        {"title": "Slay the Spire", "min_percentage_off": 50},
        {"title": "Darkest Dungeon", "min_percentage_off": 60},
        {"title": "Inscryption", "min_percentage_off": 40},
        {"title": "Terraria", "min_percentage_off": 50},
        {"title": "Disco Elysium", "min_percentage_off": 50},
        {"title": "Ori and the Will of the Wisps", "min_percentage_off": 50},
        {"title": "GRIS", "min_percentage_off": 50},
    ],
}


# ---------- CONFIG ----------
def merge_config_with_defaults(config: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    changed = False

    for section, default_games in DEFAULT_CONFIG.items():
        if section not in config or not isinstance(config[section], list):
            config[section] = copy.deepcopy(default_games)
            changed = True

    return config, changed


def load_config(config_path: Path) -> dict[str, Any]:
    if not config_path.exists():
        config = copy.deepcopy(DEFAULT_CONFIG)
        save_config(config_path, config)
        return config

    with config_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    data, changed = merge_config_with_defaults(data)

    if changed:
        save_config(config_path, data)

    return data


def save_config(config_path: Path, config: dict[str, Any]) -> None:
    with config_path.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
        f.write("\n")


# ---------- DATA ----------
def build_upcoming_sales(now: dt.datetime):
    return [
        {"sale_name": "Steam Summer Sale", "start": "2026-06-25", "end": "2026-07-09"},
        {"sale_name": "Steam Winter Sale", "start": "2026-12-17", "end": "2027-01-04"},
    ]


def make_fake_game_data(config):
    result = {}
    discounts = [15, 35, 50, 75, 90]

    for category, games in config.items():
        built = []
        for i, g in enumerate(games):
            d = discounts[i % len(discounts)]
            price = 20 + i * 5
            built.append({
                "title": g["title"],
                "store_name": g["title"],
                "discount_percent": d,
                "current_price": f"${price*(1-d/100):.2f}",
                "original_price": f"${price:.2f}",
                "min_percentage_off": g["min_percentage_off"],
                "meets_target": d >= g["min_percentage_off"],
                "store_url": "https://store.steampowered.com",
            })
        result[category] = built

    return result


def flatten_games(categories):
    out = []
    for c, games in categories.items():
        for g in games:
            x = dict(g)
            x["category"] = c
            out.append(x)
    return out


# ---------- CORE ----------
def run_once(config_path, out_dir, country, language, auto_open=True):
    config = load_config(config_path)

    categories = make_fake_game_data(config)
    all_games = flatten_games(categories)

    best = sorted(all_games, key=lambda g: g["discount_percent"], reverse=True)[:5]

    dashboard = {
        "generated_at": dt.datetime.now().isoformat(),
        "categories": categories,
        "best_deals": best,
        "upcoming_sales": build_upcoming_sales(dt.datetime.now()),
    }

    out_dir.mkdir(exist_ok=True)

    with open(out_dir / "dashboard.json", "w") as f:
        json.dump(dashboard, f, indent=2)

    render_html(dashboard, out_dir / "dashboard.html")

    if any(g["meets_target"] for g in all_games):
        print("\a🔥 Deal hit!")

    print("✅ Dashboard updated")

    if auto_open:
        subprocess.run(["xdg-open", str(out_dir / "dashboard.html")])


# ---------- HTML ----------
def render_html(dashboard, path):
    rows = []
    for c, games in dashboard["categories"].items():
        for g in games:
            rows.append(
                f"<tr><td>{c}</td><td>{g['title']}</td><td>{g['discount_percent']}%</td>"
                f"<td>{g['current_price']}</td><td>{g['original_price']}</td>"
                f"<td>{g['min_percentage_off']}%</td><td>{'✅' if g['meets_target'] else '❌'}</td></tr>"
            )

    html_doc = f"""
    <html><body>
    <h1>Steam Tracker</h1>
    <table border="1">
    <tr><th>Cat</th><th>Game</th><th>Disc</th><th>Now</th><th>Was</th><th>Target</th><th>Status</th></tr>
    {''.join(rows)}
    </table>
    </body></html>
    """

    path.write_text(html_doc)


# ---------- MENU ----------
def interactive_menu():
    print("\n1 Run\n2 Loop\n3 Open\n4 Sales\n5 Add\n6 Exit")
    return input("> ")


def add_new_game(config_path):
    config = load_config(config_path)

    title = input("Game: ")
    target = int(input("Min %: "))

    section = list(config.keys())[0]
    config[section].append({"title": title, "min_percentage_off": target})

    save_config(config_path, config)
    print("Added.")


def show_upcoming_sales():
    for s in build_upcoming_sales(dt.datetime.now()):
        print(s["sale_name"], s["start"], s["end"])


# ---------- MAIN ----------
def main(argv: Optional[list[str]] = None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--out-dir", default="./output")
    parser.add_argument("--interval-minutes", type=int, default=30)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    out_dir = Path(args.out_dir)  # ✅ FIXED

    load_config(config_path)

    if args.once:
        run_once(config_path, out_dir, "us", "english")
        return

    while True:
        c = interactive_menu()

        if c == "1":
            run_once(config_path, out_dir, "us", "english")

        elif c == "2":
            try:
                while True:
                    run_once(config_path, out_dir, "us", "english")
                    time.sleep(args.interval_minutes * 60)
            except KeyboardInterrupt:
                pass

        elif c == "3":
            subprocess.run(["xdg-open", str(out_dir / "dashboard.html")])

        elif c == "4":
            show_upcoming_sales()

        elif c == "5":
            add_new_game(config_path)

        elif c == "6":
            break


if __name__ == "__main__":
    main()
