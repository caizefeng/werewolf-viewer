#!/usr/bin/env python3
"""Check the analysis against the ground truth (ground_truth.py): nights, card
viewings (看牌) and early role boards; with --roles also the role and the side
of every seat.

    benchmark.py [ID ...]        the given games, or every one on disk
    benchmark.py --roles         read the roles too (about 30 s more per game)
    benchmark.py --sequential    scan with one worker too: the results must be equal

For an ID that starts with a dash put -- before the IDs.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analyze_names import _side_by_name, _snap_role, analyze_name_regions_full
from analyze_night import ENTRY_BUFFER, EXIT_BUFFER, _fmt, analyze_phases
from ground_truth import GAMES, spans

TOLERANCE = 3    # seconds, besides the buffers a night gets around its red light
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The production library, then the dev instance's (scripts/dev-library.sh)
LIBRARIES = [os.environ.get("WEREWOLF_VIDEOS_DIR") or os.path.join(ROOT, "videos"),
             os.path.join(ROOT, "videos-dev")]


def video_path(video_id):
    paths = [os.path.join(library, video_id, "video.mp4") for library in LIBRARIES]
    return next((p for p in paths if os.path.exists(p)), None)


def show(span):
    return "-".join(map(_fmt, span))


def matches(got, want, late=0):
    """Do two spans agree? The end of `got` may be `late` seconds late."""
    return abs(got[0] - want[0]) <= TOLERANCE and -TOLERANCE <= got[1] - want[1] <= TOLERANCE + late


def compare(what, got, want, also=None, late=None):
    """Differences between the detected spans and the expected ones, as text."""
    also, late = also or {}, late or {}
    if len(got) == len(want) and all(
            matches(g, w, late.get(i, 0)) or i in also and matches(g, also[i])
            for i, (g, w) in enumerate(zip(got, want))):
        return []
    return [f"{what}: got {' '.join(map(show, got)) or 'none'}, expected {' '.join(map(show, want)) or 'none'}"]


def found_spans(result, key):
    return [(p["start"], p["end"]) for p in result[key]]


def found_nights(result):
    """The nights without the buffers the overlay gets around the red light (a
    night after a card viewing has none at its start)."""
    starts = [end for _, end in found_spans(result, "card_phases")]
    return [(s if s in starts else s + ENTRY_BUFFER, e - EXIT_BUFFER)
            for s, e in found_spans(result, "night_phases")]


def check_phases(result, game):
    """What is wrong with analyze_phases()' result, as a list of texts."""
    nights = found_nights(result)
    also = {i: spans(text)[0] for i, text in game.get("also", {}).items()}
    if "nights" in game:
        wrong = compare("nights", nights, spans(game["nights"]), also, game.get("late"))
    else:
        wrong = compare("first night", nights[:1], spans(game["first"]), also, game.get("late"))
    wrong += compare("card viewing", found_spans(result, "card_phases"), spans(game["cards"]))
    wrong += compare("early role boards", found_spans(result, "board_phases"), spans(game.get("boards", "")))
    return wrong


def night_errors(result, game):
    """Seconds between each end of every night and its mark (what TOLERANCE lets pass)."""
    want = spans(game.get("nights", ""))
    nights = found_nights(result)
    return [abs(g - w) for got, mark in zip(nights, want) for g, w in zip(got, mark)] if len(nights) == len(want) else []


def check_roles(result, game):
    """What is wrong with analyze_name_regions_full()'s result."""
    if result["hidden_roles"] != game.get("hidden", False):
        return [f"hidden roles: {result['hidden_roles']}"]
    if "roles" not in game or game.get("hidden"):
        return []
    seats = [p for side in ("left", "right") for p in result["role_map"][side]]
    wrong = []
    for seat, label in zip(seats, game["roles"].split()):
        role = _snap_role(label.rstrip("*"))
        side = "wolf" if label.endswith("*") else _side_by_name(role) or "good"
        if (seat["role"], seat["faction"]) != (role, side):
            wrong.append(f"seat {seat['number']}: got {seat['role'] or '?'} ({seat['faction'] or '?'}), "
                         f"expected {role} ({side})")
    return wrong


def main():
    parser = argparse.ArgumentParser(description="Check the analysis against the ground truth")
    parser.add_argument("ids", nargs="*", help="video IDs (default: every ground truth game on disk)")
    parser.add_argument("--roles", action="store_true", help="read and check the roles too")
    parser.add_argument("--sequential", action="store_true",
                        help="also scan with one worker and compare the results")
    args = parser.parse_args()

    rows, errors = [], []
    for video_id in args.ids or GAMES:
        game, path = GAMES.get(video_id), video_path(video_id)
        if game is None or path is None:
            if args.ids:
                print(f"Skipping {video_id}: {'no ground truth' if game is None else 'video not found'}")
            continue
        print(f"\n=== {video_id} ({game['game']}) ===")
        t0 = time.time()
        result = analyze_phases(path)
        seconds = time.time() - t0
        wrong = check_phases(result, game)
        errors += night_errors(result, game)
        if args.sequential and analyze_phases(path, num_workers=1) != result:
            wrong.append("a scan with one worker gives another result")
        if args.roles:
            wrong += check_roles(analyze_name_regions_full(path), game)
        for text in wrong:
            print(f"  WRONG {text}")
        rows.append((video_id, game["game"], seconds, wrong))

    print("\n=== Summary ===")
    for video_id, name, seconds, wrong in rows:
        print(f"{'WRONG' if wrong else 'ok':<6}{video_id:<13}{name:<11}{seconds:5.0f} s")
        for text in wrong:
            print(f"      {text}")
    if errors:
        print(f"{len(errors)} night boundaries: " + ", ".join(
            f"{sum(e <= limit for e in errors) / len(errors):.0%} within {limit} s" for limit in (0.5, 1, 3)))
    bad = sum(bool(wrong) for *_, wrong in rows)
    print(f"{len(rows) - bad} of {len(rows)} games right")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
