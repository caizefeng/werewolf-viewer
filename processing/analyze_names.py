#!/usr/bin/env python3
"""Read the players' roles from the sidebar with PaddleOCR.

By day the broadcast shows six players down each edge of the picture: seat,
name, a vertical role label on a coloured ribbon, and the director's notes
next to it. This finds what the viewer has to mask (the role and note columns)
and which role sits at which seat.

1. Look at frames spread over the game and keep those that show the sidebar
   (the same pixels in each, see broadcast.sidebar_presence)
2. Read the two role columns of several such frames in one OCR call
3. Give every seat the role read most often, and its side (wolf or good)
"""

import argparse
import json
import os

# Must be set before importing paddleocr: skips PaddleX's model-source
# network check (faster init, works offline)
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

import re
from collections import Counter, deque

import cv2
import numpy as np
from paddleocr import PaddleOCR

from broadcast import role_strip, sidebar_presence
from platform_compat import WINDOWS  # importing it also gives UTF-8 output on Windows

# Local model directory (self-contained, no global cache dependency)
_MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")

# OCR models. PP-OCRv6 medium (paddleocr >= 3.7.0) replaced PP-OCRv5 server
# in 2026-10: on 72 verified vertical role labels + 18 未知 labels it scored
# 69/72 (v5 server 68/72, v5 mobile 59/72) with zero false roles, and it is
# the smaller/faster model. Apple Vision was also tried and cannot read the
# vertical labels at all (0/72).
OCR_DET_MODEL = "PP-OCRv6_medium_det"
OCR_REC_MODEL = "PP-OCRv6_medium_rec"

ROLE_NAMES = [
    "狼人", "狼王", "白狼王", "预言家", "女巫", "猎人",
    "白痴", "守卫", "村民", "平民", "通灵师", "丘比特",
    "盗贼", "长老", "骑士", "野孩子", "石像鬼", "混血儿",
    "假面", "盗宝大师", "机械狼", "黑狼王", "狼术师",
    "典狱长", "狼美人", "黑夜使者", "定序王子", "魔术师",
    "舞者", "毒师", "白神", "蒙面人", "摄梦人", "白夜使者",
    "杠精",
    # S23 configurations (added 2026-10-18 from 诡术之境 / 青丘夜影 broadcasts)
    "诡术师", "白泽", "九尾", "九尾狐",
    # 史昂撒加 configuration (the junior tournament, 2026-12)
    "史昂", "撒加", "童虎",
]
ROLE_SET = set(ROLE_NAMES)

# The broadcast sometimes annotates a role on its ribbon instead of naming it:
# a 机械狼 that has copied a role is labelled "机械通灵" / "机械守卫" / "机械平民",
# a 盗宝大师 playing with a stolen one "盗宝摄梦" / "盗宝通灵" (prefix + that role,
# abbreviated). The reveal panel calls them by their own name.
COMPOUND_ROLE_PREFIXES = {"机械": "机械狼", "盗宝": "盗宝大师"}

# What the OCR makes of some labels in every frame, because of their season's
# font (the consistent-label rule below would keep these as new roles)
ROLE_ALIASES = {"艾巫": "女巫", "文巫": "女巫", "项言家": "预言家", "川械狼": "机械狼",   # S21
                "自神": "白神"}   # S22

# Which side a role is on, where its name tells. Every name with 狼 in it is a
# wolf too. The others -- 混血儿, who takes the side of the player it chose, and
# labels ROLE_NAMES doesn't know -- go by their ribbon's colour (_side_by_ribbon).
# The colour alone doesn't do: it changes with the season (villagers green in
# S23, cream in S22, brown in S24, which counted as red) and even for one
# evening (golden wolves in S24E08's Christmas skin).
WOLF_ROLES = {"假面", "盗宝大师", "九尾", "九尾狐", "诡术师", "石像鬼", "撒加"}
GOOD_ROLES = {"预言家", "女巫", "猎人", "白痴", "白神", "守卫", "村民", "平民", "通灵师", "长老", "骑士",
              "定序王子", "魔术师", "舞者", "毒师", "蒙面人", "摄梦人", "白泽", "史昂", "童虎"}

# Standard 12-player sidebar layout: seats 1-6 top-to-bottom on the left,
# 7-12 on the right, at a fixed row pitch. A row's seat follows from its height.
SEAT_BASE = {"left": 1, "right": 7}
SEAT_ROW_SPACING = 0.162  # row pitch (fraction of frame height; 0.160-0.163)
SEAT_FIRST_ROW_Y = 0.11   # center of the first row (S21-S23 0.117, S24 0.103)

# Seat rows sit at the same places in every broadcast (S21-S24 measured:
# centres 0.103-0.117 + 0.16 * i), so seat reveal never depends on a
# label being read. The layout (first-row centre, pitch) is fitted by least
# squares to whatever rows were read and otherwise falls back to the
# constants; a seat whose label was not recognised still gets its band, with
# role "" (the viewer shows it as unrecognised and opens it like any other).
LAYOUT_PITCH_RANGE = (0.13, 0.19)
LAYOUT_FIRST_RANGE = (0.08, 0.17)
LABEL_HALF_HEIGHT = 0.04   # a 2-character ribbon label spans about yc +- 0.04

# Reveal band of a row (fraction of frame height): the role label's own box
# plus BAND_PAD, and never closer than BAND_GUARD to the midpoint toward a
# neighbouring row. Bands used to run midpoint to midpoint, but the S22
# ribbons nearly touch (a ribbon ends within ~0.005 of the midpoint and the
# next begins ~0.005 past it), so a midpoint boundary showed the neighbour's
# ribbon tip, whose colour gives away that player's faction. With these
# values a 2-character row opens yc ± 0.067 (the ribbon itself is ± ~0.075)
# and keeps 6-10px from the neighbour's ribbon at 1080p.
# The viewer recomputes the band from `label` / `span` with its own copy of
# these constants (player.js BAND_PAD / BAND_GUARD), so tuning them there
# needs no re-scan; y0/y1 are stored for older consumers.
BAND_PAD = 0.035
BAND_GUARD = 0.013

# Label the broadcast shows instead of a role in "hidden-roles" games: the
# show itself keeps roles as 未知 and reveals some as the game goes (deaths,
# claims), so the audience is already blind
UNKNOWN_LABEL = "未知"

CJK = r"[\u4e00-\u9fff]"   # a Chinese character


# Frames looked at to find those that show the sidebar (it is up for 40-70 % of
# a game) and how far the notes reach; how many of these go into one OCR call,
# and the calls made: the first number always, up to the second while some seat
# has no label
LOOK_FRAMES = 64
TILE_FRAMES = 4
TILES = (2, 4)
TILE_GAP = 24   # px of black between the columns of a tile
# The role columns, a little wider than the ribbons (0.100-0.128 and
# 0.877-0.905 of the width in every season); the notes begin right past them.
# Below FOOT the ribbon alone counts: the channel's watermark touches the last
# label on the right there, and the two would be read as one text or not at all
ROLE_COLUMNS = (("left", 0.088, 0.140), ("right", 0.865, 0.917))
RIBBON_MARGIN = 0.012
FOOT = 0.95
MIN_ROWS = 8    # seats with a label for the role columns to count as read
EDGE_FRAMES = 16   # frames read whole when the role columns show nothing


def _box_items(result, picture, origin, x_range, size, side, min_score=0.5):
    """The text boxes of an OCR result that belong to one picture in it, as
    items: text, position in the full frame (fractions), and for vertical text
    the ribbon's colour.

    x_range: where the picture lies in what was read (px). origin: its left
    edge in the full frame (px). size: the full frame's (width, height)."""
    w, h = size
    items = []
    for text, score, poly in zip(result.get("rec_texts", []), result.get("rec_scores", []),
                                 result.get("dt_polys", [])):
        poly = np.array(poly)
        x1, y1 = poly.min(axis=0)
        x2, y2 = poly.max(axis=0)
        # (the OCR can inflate boxes past the edge of a narrow picture)
        if score < min_score or not x_range[0] <= (x1 + x2) / 2 < x_range[1] or x2 > x_range[1] + TILE_GAP / 2:
            continue
        x1, x2 = x1 - x_range[0], x2 - x_range[0]
        # The sidebar's role labels are vertical text; notes, names, the
        # config line and the watermark are horizontal
        vert = bool((y2 - y1) > (x2 - x1))
        items.append({"side": side, "text": text.strip(), "score": float(score),
                      "x0": round((origin + x1) / w, 4), "x1": round((origin + x2) / w, 4),
                      "y0": round(y1 / h, 4), "y1": round(y2 / h, 4), "vert": vert,
                      "colours": _ribbon_colours(picture, x1, y1, x2, y2) if vert else None})
    return items


def _role_columns(frame):
    """The two ROLE_COLUMNS of a frame."""
    h, w = frame.shape[:2]
    columns = [frame[:, int(a * w):int(b * w)].copy() for _, a, b in ROLE_COLUMNS]
    margin = int(RIBBON_MARGIN * w)
    for column in columns:
        column[int(FOOT * h):, :margin] = column[int(FOOT * h):, -margin:] = 0
    return columns


def read_role_columns(ocr, frames, size):
    """The labels in the role columns of several frames (each _role_columns'
    result), as a list of items per frame. All the columns go into one picture
    side by side: that costs 2 s per frame, reading a frame's edges 7 s."""
    w, h = size
    gap = np.zeros((h, TILE_GAP, 3), np.uint8)
    parts, places, x = [gap], [], TILE_GAP
    for k, columns in enumerate(frames):
        for (side, a, _), column in zip(ROLE_COLUMNS, columns):
            parts += [column, gap]
            places.append((k, side, column, int(a * w), (x, x + column.shape[1])))
            x += column.shape[1] + TILE_GAP
    result = ocr.predict(np.concatenate(parts, axis=1))[0]
    out = [[] for _ in frames]
    for k, side, column, origin, x_range in places:
        # Words only: an ornament beside a ribbon can read as a digit, which
        # would pass for a seat badge (see _infer_seats)
        out[k] += [it for it in _box_items(result, column, origin, x_range, size, side)
                   if re.search(CJK, it["text"])]
    return out


def read_edges(ocr, frame, edge_ratio=0.30):
    """The text in the left and right 30 % of a frame, as items: for a sidebar
    whose columns are not where they used to be. This includes the seat badges
    outward of the role column, which then tell the seats, and the notes
    inward of it."""
    h, w = frame.shape[:2]
    edges = [("left", 0, frame[:, :int(w * edge_ratio)]),
             ("right", int(w * (1 - edge_ratio)), frame[:, int(w * (1 - edge_ratio)):])]
    results = ocr.predict([picture for _, _, picture in edges])
    return [it for (side, x, picture), result in zip(edges, results)
            for it in _box_items(result, picture, x, (0, picture.shape[1]), (w, h), side)]


def _ribbon_colours(picture, x0, y0, x1, y1):
    """The colours of the ribbon behind a label, lettering included: the share
    of its pixels in each of 16 levels of B x G x R. Only the upper half, from
    above the first character to the middle: S24's ribbons all fade to gold
    towards the tip."""
    half, yc = 1.45 * (x1 - x0), (y0 + y1) / 2
    box = picture[max(0, int(yc - half)):int(yc), max(0, int(x0)):int(x1)].reshape(-1, 3)
    if not len(box):
        return None
    return np.bincount((box >> 4).astype(int) @ (256, 16, 1), minlength=4096) / len(box)


# ── The director's notes ──

# They run from the role column towards the middle: orange letters with a dark
# outline that stay in place for minutes while the picture behind them changes.
# Lines have 13 characters at most (0.18 of the width). Per side: from, to
# (fractions of the width), and how far down: the plate with the board's name is
# at the bottom left, the watermark at the bottom right
NOTE_COLUMNS = (("left", 0.140, 0.335, 0.895), ("right", 0.865, 0.670, 0.975))
NOTE_TOP = 0.075     # below the plate with the day
NOTE_PAIRS = 3       # each look is compared with the next ... looks


def _note_columns(frame):
    """Per side, the NOTE_COLUMNS of a frame running away from the role
    column, as (picture at 1/4 size, is it a letter's colour?, is it dark?)."""
    h, w = frame.shape[:2]
    out = []
    for _, a, b, bottom in NOTE_COLUMNS:
        part = frame[:int(bottom * h)]
        part = part[:, int(a * w):int(b * w)] if a < b else part[:, int(b * w):int(a * w)][:, ::-1]
        blue, green, red = np.moveaxis(part.astype(np.int16), 2, 0)
        letter = (red > 185) & (green > 105) & (red - blue > 70) & (red - green < 125) & (green - blue > 10)
        out.append((part[::4, ::4].astype(np.int16), letter, part.max(axis=2) < 120))
    return out


def _note_reach(one, other, size):
    """How many pixels the longest line of notes covers in a side's column
    (_note_columns) of two looks: what is a letter in both although the picture
    changed. 0 without such a line, or when the picture is the same."""
    (picture1, letter1, dark1), (picture2, letter2, dark2) = one, other
    unit = size[1] / 1080
    near = cv2.dilate((letter1 | letter2).astype(np.uint8), np.ones((9, 9), np.uint8))[::4, ::4] > 0
    change = np.abs(picture1 - picture2).mean(axis=2)[~near]
    if change.size < 500 or change.mean() < 18:
        return 0
    outline = cv2.dilate((dark1 & dark2).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    steady = letter1 & letter2 & outline
    line = int(27 * unit)
    reach = 0
    for y in range(int(NOTE_TOP * size[1]), steady.shape[0] - line + 1, max(1, line // 3)):
        cols = np.flatnonzero(steady[y:y + line].sum(axis=0) >= 3)
        # A line starts at the role column; its characters are 28 px apart
        if len(cols) < 20 * unit or cols[0] > 65 * unit:
            continue
        gaps = np.flatnonzero(np.diff(cols) > 30 * unit)
        n = gaps[0] + 1 if len(gaps) else len(cols)
        if n >= 0.35 * (cols[n - 1] - cols[0]):
            reach = max(reach, int(cols[n - 1]))
    return reach


def _side_by_name(role):
    """"wolf", "good", or "" when the name doesn't tell."""
    if "狼" in role or role in WOLF_ROLES:
        return "wolf"
    return "good" if role in GOOD_ROLES else ""


def _side_by_ribbon(colours, known):
    """The side of a role by its ribbon: that of the ribbon most like it among
    `known`, the (colours, side) of the same broadcast's roles whose names tell.
    "" when there is nothing to compare with on either side.

    Compared as wholes (_ribbon_colours), as no single colour of a ribbon can
    be measured in every season: S22's light ones are mostly covered by the
    dark outlines of a three-character label. Of 264 ribbons in 22 games each
    was closest to one of its own side."""
    if colours is None or {side for _, side in known} != {"wolf", "good"}:
        return ""
    return max(known, key=lambda k: np.minimum(k[0], colours).sum())[1]


def _roles_from_items(items):
    """Exact role-name boxes from OCR items.

    Exact match only (notes and the watermark contain role words too), and
    only vertical boxes: the sidebar's role labels are the only vertical
    role text. Horizontal exact matches do occur -- the edge crop cuts the
    bottom "配置: 机械狼通灵师" config line to a bare "机械狼" -- and one such
    box adds a phantom seat and stretches the role column over the note
    column, where "验7平民" then snaps to 平民 (S23E26 G4).
    """
    return [_region(it, it["text"]) for it in items if it["vert"] and it["text"] in ROLE_SET]


def _region(it, role, **extra):
    return {"x": it["x0"], "y": it["y0"], "w": round(it["x1"] - it["x0"], 4), "h": round(it["y1"] - it["y0"], 4),
            "text": role, "side": it["side"], "colours": it["colours"], **extra}


def _levenshtein(a, b):
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _snap_role(text):
    """Map an OCR'd role-column label to the role it most likely is (see
    _snap_role_kind)."""
    return _snap_role_kind(text)[0]


def _snap_role_kind(text):
    """(role, how) for an OCR'd role-column label.

    OCR of the vertical labels occasionally drops or adds a character
    ("械狼" for 机械狼, "狼人学" for 狼人, "自神" for 白神). An exact name
    wins ("exact"), then an annotated role ("prefix"), then containment in
    either direction ("contain"), then edit distance 1 ("edit"); anything
    further apart (including 未知) stays unmatched (None, None). "edit" is
    the fallible one: a real role one character away from a known name
    (诡术师 vs 狼术师, 白泽 vs 白痴) looks like a misread of it, which is why
    _recover_misread_roles refuses "edit" for short labels read the same way
    in several frames.
    """
    if text in ROLE_SET:
        return text, "exact"
    if text in ROLE_ALIASES:
        return ROLE_ALIASES[text], "alias"
    if len(text) < 2:
        return None, None
    for prefix, role in COMPOUND_ROLE_PREFIXES.items():
        if text.startswith(prefix) and len(text) > len(prefix):
            return role, "prefix"
    best = None
    for role in ROLE_NAMES:
        if role in text or text in role:
            cand = (0, abs(len(role) - len(text)), role)
        elif _levenshtein(text, role) <= 1:
            cand = (1, 1, role)
        else:
            continue
        if best is None or cand < best:
            best = cand
    if best is None:
        return None, None
    return best[2], ("contain" if best[0] == 0 else "edit")


# A role-column label read identically in at least this many frames is a
# consistent reading, not a misread: it is kept as the role name even when
# no known role matches (a role the list does not know yet -- 九尾 in 青丘夜影
# before it was added) and it is never bent to a known name by edit
# distance (诡术师 would become 狼术师, 白泽 would become 白痴). Containment
# and the prefixes still apply (械狼 -> 机械狼, 狼人学 -> 狼人), and so does edit
# distance for a label of LONG_LABEL characters: with all but one of them
# those of a known role it is that role, whatever the font makes of the last
# (定序王丽 and 定序王景 for 定序王子, S22E49 G2).
CONSISTENT_LABEL_FRAMES = 3
LONG_LABEL = 4


def _recover_misread_roles(all_regions, all_items):
    """Add role boxes for role-column labels the OCR misread or does not know.

    The role column's x-range is known from the exact matches. Any short CJK
    box centered in that column that isn't an exact role is either a misread
    role label (notes sit inward of the column, numbers outward) -- snapped
    to the nearest role name -- or, when the same text comes back frame
    after frame, a role name the list does not know, kept as read. Without
    this such a row vanishes from the role map and can't be revealed.
    """
    recovered = list(all_regions)
    seen = Counter(it["text"] for it in all_items if it["vert"])
    kept_unknown = set()
    for side in ("left", "right"):
        regs = [r for r in all_regions if r["side"] == side]
        if not regs:
            continue
        cx = float(np.median([r["x"] + r["w"] / 2 for r in regs]))
        col_w = max(float(np.median([r["w"] for r in regs])), 0.01)
        for it in all_items:
            t = it["text"]
            if it["side"] != side or t in ROLE_SET or not it["vert"]:
                continue
            if not (2 <= len(t) <= 5) or not re.search(CJK, t):
                continue
            xc = (it["x0"] + it["x1"]) / 2
            if abs(xc - cx) > col_w * 0.6 or (it["x1"] - it["x0"]) > col_w * 1.6:
                continue
            role, how = _snap_role_kind(t)
            consistent = seen[t] >= CONSISTENT_LABEL_FRAMES and t != UNKNOWN_LABEL
            if consistent and (how is None or how == "edit" and len(t) < LONG_LABEL):
                role = t            # a label the list does not know, read the same way every time
                kept_unknown.add(t)
            elif role is None:
                continue
            recovered.append(_region(it, role, recovered=True))
    if kept_unknown:
        print(f"  Labels kept as read (not in ROLE_NAMES, consistent across frames): {sorted(kept_unknown)}")
    return recovered


def _cluster_rows(regs, tol=0.05):
    """Group role boxes into player rows by vertical position (majority role
    per row tolerates per-frame OCR noise). Each row carries the median
    label box (ty0..ty1) for its reveal band and the ribbon's mean colours."""
    clusters = []
    for r in sorted(regs, key=lambda r: r["y"] + r["h"] / 2):
        yc = r["y"] + r["h"] / 2
        if clusters and yc - clusters[-1][-1][0] <= tol:
            clusters[-1].append((yc, r))
        else:
            clusters.append([(yc, r)])
    out = []
    for c in clusters:
        votes = Counter()
        for _, r in c:
            votes[r["text"]] += 0.5 if r.get("recovered") else 1.0
        colours = [r["colours"] for _, r in c if r["colours"] is not None]
        out.append({"role": votes.most_common(1)[0][0],
                    "yc": float(np.median([yc for yc, _ in c])),
                    "ty0": float(np.median([r["y"] for _, r in c])),
                    "ty1": float(np.median([r["y"] + r["h"] for _, r in c])),
                    "colours": np.mean(colours, axis=0) if colours else None})
    return out


def _bands_from_centers(cs):
    """Vertical extent of each row: midpoints to the adjacent rows (used to
    attach seat badges to rows and as the outer limit of reveal bands)."""
    n = len(cs)
    bands = []
    for i, c in enumerate(cs):
        up = (cs[i - 1] + c) / 2 if i > 0 else (c - (cs[i + 1] - c) / 2 if n > 1 else c - 0.08)
        dn = (cs[i + 1] + c) / 2 if i < n - 1 else (c + (c - cs[i - 1]) / 2 if n > 1 else c + 0.08)
        bands.append((max(0.0, up), min(1.0, dn)))
    return bands


def _standard_row(yc):
    """Which of a side's six rows (0-5) a height belongs to in the standard
    layout, or None when it lies between two."""
    row = (yc - SEAT_FIRST_ROW_Y) / SEAT_ROW_SPACING
    return round(row) if abs(row - round(row)) < 0.3 and 0 <= round(row) <= 5 else None


def _infer_seats(rows, ocr_nums, side):
    """Seat number for every row from its vertical position.

    Seats run top-to-bottom (1-6 left, 7-12 right) at a fixed pitch and at the
    same heights in every season so far. Only when some row is not at one of
    those do the badges the OCR read count: for an anchored row the seat of row
    i is anchor_seat + round(dy / pitch), and the majority over all anchored
    rows wins. (Badges first, one ornament read as "9" next to seat 1 moved the
    whole side of S24E11 G1 to 9-14.)
    """
    n = len(rows)
    ys = [r["yc"] for r in rows]
    standard = [_standard_row(y) for y in ys]
    if None not in standard and len(set(standard)) == n:
        return [SEAT_BASE[side] + row for row in standard]
    diffs = [b - a for a, b in zip(ys, ys[1:]) if b - a > 0.05]
    pitch = float(np.median(diffs)) if diffs else SEAT_ROW_SPACING
    anchors = [(ys[i], Counter(v).most_common(1)[0][0])
               for i, v in enumerate(ocr_nums) if v]

    def positional():
        seats = [SEAT_BASE[side] + int(round((y - SEAT_FIRST_ROW_Y) / pitch)) for y in ys]
        return seats if len(set(seats)) == n else [SEAT_BASE[side] + i for i in range(n)]

    if not anchors:
        return positional()
    seats = []
    for i in range(n):
        votes = Counter(a_seat + int(round((ys[i] - a_y) / pitch)) for a_y, a_seat in anchors)
        seats.append(votes.most_common(1)[0][0])
    if len(set(seats)) != n or min(seats) < 1 or max(seats) > 20:
        return positional()
    return seats


def _fit_layout(points):
    """(row index 0-5, yc) pairs -> (first-row centre, pitch), least squares
    when at least two distinct rows were read, else the standard layout."""
    idx = sorted(set(i for i, _ in points))
    if len(idx) >= 2:
        xs = np.array([i for i, _ in points], dtype=float)
        ys = np.array([y for _, y in points], dtype=float)
        pitch, first = np.polyfit(xs, ys, 1)
        if LAYOUT_PITCH_RANGE[0] <= pitch <= LAYOUT_PITCH_RANGE[1] and LAYOUT_FIRST_RANGE[0] <= first <= LAYOUT_FIRST_RANGE[1]:
            return float(first), float(pitch)
    elif len(idx) == 1:
        i, y = points[0]
        first = y - i * SEAT_ROW_SPACING
        if LAYOUT_FIRST_RANGE[0] <= first <= LAYOUT_FIRST_RANGE[1]:
            return float(first), SEAT_ROW_SPACING
    return SEAT_FIRST_ROW_Y, SEAT_ROW_SPACING


def build_role_map(all_items, all_regions):
    """Map every seat (1-6 left, 7-12 right) to its role and reveal y-band.

    Used by the viewer's role-reveal panel. Only the seat ID identifies a
    player: names are not extracted (OCR of the stylized name tags was
    unreliable). The role string is only a menu label -- the viewer reveals
    the real pixels -- so OCR noise in it is harmless, and a seat whose
    label could not be read keeps role "" with a band from the fitted
    layout, so seat reveal works regardless of recognition.
    """
    found = {}   # seat -> {"role", "label": (ty0, ty1), "yc"}
    for side in ("left", "right"):
        regs = [r for r in all_regions if r["side"] == side]
        if not regs:
            continue
        rows = _cluster_rows(regs)
        if not rows:
            continue
        rows.sort(key=lambda r: r["yc"])
        bands = _bands_from_centers([r["yc"] for r in rows])
        sit = [it for it in all_items if it["side"] == side]
        rx0 = float(np.percentile([r["x"] for r in regs], 10))
        rx1 = float(np.percentile([r["x"] + r["w"] for r in regs], 90))

        # Seat badges OCR'd per row: 1-2 digit numbers outward of the role column
        nums = [[] for _ in rows]
        for it in sit:
            t = it["text"]
            if not re.fullmatch(r"\d{1,2}", t):
                continue
            v = int(t)
            if not 1 <= v <= 20:
                continue
            xc = (it["x0"] + it["x1"]) / 2
            outward = xc < rx0 if side == "left" else xc > rx1
            if not outward:
                continue
            yc = (it["y0"] + it["y1"]) / 2
            bi = next((i for i, (a, b) in enumerate(bands) if a <= yc < b), None)
            if bi is not None:
                nums[bi].append(v)
        seats = _infer_seats(rows, nums, side)

        lo, hi = SEAT_BASE[side], SEAT_BASE[side] + 5
        for i, row in enumerate(rows):
            if not lo <= seats[i] <= hi or seats[i] in found:
                why = "taken" if seats[i] in found else f"outside {lo}-{hi}"
                print(f"  Dropping {side} row '{row['role']}' at y={row['yc']:.2f}: seat {seats[i]} is {why}")
                continue
            found[seats[i]] = {"role": row["role"], "label": (row["ty0"], row["ty1"]), "yc": row["yc"],
                               "colours": row["colours"], "faction": _side_by_name(row["role"])}

    known = [(f["colours"], f["faction"]) for f in found.values() if f["faction"] and f["colours"] is not None]
    for f in found.values():
        f["faction"] = f["faction"] or _side_by_ribbon(f["colours"], known)

    first, pitch = _fit_layout([((seat - 1) % 6, f["yc"]) for seat, f in found.items()])
    role_map = {"left": [], "right": []}
    for seat in range(1, 13):
        side = "left" if seat <= 6 else "right"
        yc = first + ((seat - 1) % 6) * pitch
        mu, md = max(0.0, yc - pitch / 2), min(1.0, yc + pitch / 2)
        f = found.get(seat)
        ty0, ty1 = f["label"] if f else (yc - LABEL_HALF_HEIGHT, yc + LABEL_HALF_HEIGHT)
        y0 = max(ty0 - BAND_PAD, mu + BAND_GUARD)
        y1 = min(ty1 + BAND_PAD, md - BAND_GUARD)
        if y1 - y0 < 0.03:  # rows too close for a label-based band: guarded midpoints
            y0, y1 = mu + BAND_GUARD, md - BAND_GUARD
        role_map[side].append({"number": seat, "role": f["role"] if f else "",
                               "faction": f["faction"] if f else "",
                               "y0": round(y0, 4), "y1": round(y1, 4),
                               "label": [round(ty0, 4), round(ty1, 4)],
                               "span": [round(mu, 4), round(md, 4)]})
    missing = [seat for seat in range(1, 13) if seat not in found]
    if missing:
        print(f"  Seats without a recognised role label (positional band only): {missing}")
    return role_map


# The masks also cover the director's running notes next to each role ("验9查杀",
# "觉得1不是狼"): those give the role away as much as the label. NOTE_EXTEND
# (fraction of the width past the role label) covers lines of 11 characters;
# where longer ones were seen (_note_reach) the mask follows them, up to
# MASK_LIMIT, where the stage begins. With 0.12 the last character of a full line
# showed, and the user widened S22E47 G1's masks by hand to 0.172 (2026-10-23).
NOTE_EXTEND = 0.175
NOTE_MARGIN = 0.012   # past the last letter found, whose far strokes can be missed
MASK_LIMIT = 0.32     # and 1 - that on the right


def build_masks(all_regions, notes=None):
    """Mask each side's role column plus the notes next to it.

    Outer edge = role column edge (10th/90th percentile, so a stray box can't
    widen it); inner edge = role edge + NOTE_EXTEND towards the middle, or
    past the longest note seen (`notes`, {side: x} from read_labels).
    """
    masks = []
    pad = 0.015
    for side in ("left", "right"):
        regs = [r for r in all_regions if r["side"] == side]
        if not regs:
            continue
        rx0 = float(np.percentile([r["x"] for r in regs], 10))
        rx1 = float(np.percentile([r["x"] + r["w"] for r in regs], 90))
        far = (notes or {}).get(side)
        if side == "left":
            x_min = max(0.0, rx0 - pad)
            x_max = min(MASK_LIMIT, max(rx1 + NOTE_EXTEND, far + NOTE_MARGIN if far else 0))
        else:
            x_min = max(1 - MASK_LIMIT, min(rx0 - NOTE_EXTEND, far - NOTE_MARGIN if far else 1))
            x_max = min(1.0, rx1 + pad)
        masks.append({"x": round(float(x_min), 4), "y": 0,
                      "w": round(float(x_max - x_min), 4), "h": 1.0})
    return masks


# No labels read: the standard layout (role columns at 0.10-0.13 / 0.87-0.90
# of the width) plus the note columns
DEFAULT_MASKS = [
    {"x": 0.05, "y": 0, "w": 0.25, "h": 1.0},
    {"x": 0.70, "y": 0, "w": 0.25, "h": 1.0},
]


def _spread(n):
    """0..n-1 in an order whose every beginning is spread over the range."""
    order, step = [], n
    while len(order) < n:
        order += [i for i in range(step // 2, n, step) if i not in order]
        step = max(1, step // 2)
        if step == 1:
            order += [i for i in range(n) if i not in order]
    return order


def _rows_read(read):
    """Number of seats with a role or 未知 label at one of the standard rows."""
    seats = {(it["side"], _standard_row((it["y0"] + it["y1"]) / 2)) for items in read for it in items
             if it["vert"] and (it["text"] == UNKNOWN_LABEL or _snap_role(it["text"]))}
    return len([row for _, row in seats if row is not None])


def _unknown_frames(read):
    """Number of frames with two 未知 labels or more."""
    return sum(1 for items in read if sum(it["text"] == UNKNOWN_LABEL for it in items) >= 2)


def read_labels(ocr, video_path):
    """(labels, notes): the sidebar's labels in several frames spread over the
    game, a list of items per frame, and how far the notes reach towards the
    middle ({side: x}, without a side where that was not measured).

    No single stretch would do: the sidebar can be away for minutes, and a
    label may be covered for a while or change (a 机械狼 is relabelled once it
    has learned a role)."""
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    size = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def frame_at(t):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * fps)))
        ok, frame = cap.read()
        return frame if ok else None

    try:
        looks, recent, reach = [], deque(maxlen=NOTE_PAIRS), {}
        for t in np.linspace(0.16, 0.94, LOOK_FRAMES) * duration:
            frame = frame_at(t)
            if frame is None:
                continue
            i, notes = len(looks), _note_columns(frame)
            for j, before in recent:
                reach[j, i] = [_note_reach(a, b, size) for a, b in zip(before, notes)]
            recent.append((i, notes))
            looks.append((t, role_strip(frame), _role_columns(frame)))
        if not looks:
            return [], {}
        times, strips = np.array([look[0] for look in looks]), np.array([look[1] for look in looks])
        on = sidebar_presence(times, strips, duration, least=8)
        if on is not None:
            shown = [looks[i][2] for i in np.flatnonzero(on)]
            shown = [shown[i] for i in _spread(len(shown))]
            print(f"  Sidebar up in {len(shown)} of {len(looks)} frames")
            read = []
            for k in range(TILES[1]):
                tile = shown[k * TILE_FRAMES:(k + 1) * TILE_FRAMES]
                if not tile or k >= TILES[0] and (_rows_read(read) == 12 or _unknown_frames(read) >= 2):
                    break
                read += read_role_columns(ocr, tile, size)
            if _rows_read(read) >= MIN_ROWS:
                far = np.max([px for (j, i), px in reach.items() if on[j] and on[i]] + [[0, 0]], axis=0)
                return read, {side: a + np.sign(b - a) * px / size[0]
                              for (side, a, b, _), px in zip(NOTE_COLUMNS, far) if px}
        # Another layout, or a sidebar that is hardly ever up
        print("  No role labels where they used to be; reading the edges of whole frames")
        read = []
        for i in _spread(len(looks))[:EDGE_FRAMES]:
            items = read_edges(ocr, frame_at(looks[i][0]))
            if _roles_from_items(items) or _unknown_frames([items]):
                read.append(items)
                if len(read) >= TILES[0] * TILE_FRAMES:
                    break
        return read, {}
    finally:
        cap.release()


def _analyze(ocr, video_path):
    """Core analysis logic shared by the public entry points.

    Returns (masks, role_map, unique_texts, hidden_roles)."""
    print("Reading the sidebar...")
    read, notes = read_labels(ocr, video_path)
    unknown = _unknown_frames(read)
    print("  Role labels per frame: " + ", ".join(str(len(_roles_from_items(items))) for items in read))
    if unknown >= 2:
        print(f"  Hidden-roles broadcast ({UNKNOWN_LABEL} in {unknown} of {len(read)} frames); "
              "masks and role map are not applicable")
        return DEFAULT_MASKS, {}, set(), True

    items = [it for frame_items in read for it in frame_items]
    regions = _roles_from_items(items)
    if not regions:
        print("No role names detected. Using default mask positions and the standard seat layout.")
        return DEFAULT_MASKS, build_role_map([], []), set(), False

    # Recover rows whose role label the OCR misread (械狼, 狼人学, 自神)
    before = len(regions)
    regions = _recover_misread_roles(regions, items)
    if len(regions) > before:
        print(f"  {len(regions) - before} label(s) mapped to a role")

    unique_texts = set(r["text"] for r in regions)
    print(f"Detected texts: {', '.join(sorted(unique_texts))}")

    print("  Notes reach to " + (", ".join(f"x={x:.3f} ({side})" for side, x in notes.items()) or "an unknown width"))
    masks = build_masks(regions, notes)
    role_map = build_role_map(items, regions)
    print(f"Merged into {len(masks)} mask region(s)")
    for m in masks:
        print(f"  x={m['x']:.3f} y={m['y']:.3f} w={m['w']:.3f} h={m['h']:.3f}")
    for sd, players in role_map.items():
        print(f"  role_map[{sd}]: " + ", ".join(
            f"{p['number']}={p['role']}{'*' if p['faction'] == 'wolf' else ''}" for p in players))
    return masks, role_map, unique_texts, False


def sidebar_visible(ocr, frame):
    """True if the player sidebar (role / 未知 labels) is on screen.

    It is shown throughout the day and never during a night. The night search
    recognises it by its pixels (broadcast.sidebar_presence) and asks here
    only to confirm that these are a sidebar's, or when that failed.
    """
    h, w = frame.shape[:2]
    strips = [frame[:, int(0.06 * w):int(0.18 * w)], frame[:, int(0.82 * w):int(0.94 * w)]]
    n = 0
    for r in ocr.predict(strips):
        for text, score in zip(r.get("rec_texts", []), r.get("rec_scores", [])):
            t = text.strip()
            if score >= 0.5 and (t == UNKNOWN_LABEL or _snap_role(t) is not None):
                n += 1
    return n >= 3


BOARD_ROLES = 8   # role labels in the middle of the picture that make it a role board (it shows twelve)


def role_board_visible(ocr, frame):
    """Does the frame show the full-screen role board: twelve players in a 4x3
    grid, each with a vertical role label? The sidebar's labels are at the
    edges, outside the part read here."""
    h, w = frame.shape[:2]
    crop = frame[int(0.05 * h):int(0.95 * h), int(0.15 * w):int(0.85 * w)]
    result = ocr.predict(crop)[0]
    return sum(1 for text, score in zip(result.get("rec_texts", []), result.get("rec_scores", []))
               if score >= 0.5 and _snap_role(text.strip()) is not None) >= BOARD_ROLES


# What the studio screen above the table says, since S23E26: a vertical
# "天黑请闭眼" at every nightfall (from up to ~8 s before the light turns red)
# and a horizontal "天亮请睁眼" at every dawn (2-16 s after it goes off), for a few
# seconds each. Older seasons show neither.
NIGHT_BANNER = "天黑请闭眼"
DAWN_BANNER = "天亮请睁眼"


def _banner_match(text, banner):
    """True if an OCR text is (most of) the banner: the stylised glyphs
    occasionally lose the first character ("亮请睁眼")."""
    text = text.strip()
    if len(text) < 4:
        return False
    return text in banner or banner in text or _levenshtein(text, banner) <= 1


def banner_in_frame(ocr, frame):
    """Which phase banner the frame shows: "night", "dawn" or None."""
    h, w = frame.shape[:2]
    crop = frame[0:int(h * 0.5), int(w * 0.28):int(w * 0.72)]
    result = ocr.predict(crop)[0]
    for text, score in zip(result.get("rec_texts", []), result.get("rec_scores", [])):
        if score < 0.5:
            continue
        if _banner_match(text, NIGHT_BANNER):
            return "night"
        if _banner_match(text, DAWN_BANNER):
            return "dawn"
    return None


def _ensure_models():
    """Local copies of the OCR models, downloaded through PaddleOCR's hub
    resolution on first use and copied into processing/models/ so the
    pipeline has no dependency on the global cache afterwards.

    Returns (det_dir, rec_dir), or (None, None) if the local copy failed
    (then the models are used straight from PaddleOCR's cache).
    """
    dirs = {n: os.path.join(_MODELS_DIR, n) for n in (OCR_DET_MODEL, OCR_REC_MODEL)}

    def ok(d):
        return os.path.isdir(d) and os.path.exists(os.path.join(d, "inference.pdiparams"))

    if all(ok(d) for d in dirs.values()):
        return dirs[OCR_DET_MODEL], dirs[OCR_REC_MODEL]

    os.makedirs(_MODELS_DIR, exist_ok=True)
    import shutil
    from filelock import FileLock  # comes with paddlex

    # On a first run both of the analysis's processes can get here together, and
    # their copies collided: on Windows one of them failed every time, sometimes
    # leaving a model without a file. So one works while the other waits, and a
    # model appears whole, by rename.
    with FileLock(os.path.join(_MODELS_DIR, ".setup.lock")):
        if all(ok(d) for d in dirs.values()):
            return dirs[OCR_DET_MODEL], dirs[OCR_REC_MODEL]

        print(f"  OCR models {OCR_DET_MODEL} / {OCR_REC_MODEL} not found locally. Downloading...")
        if WINDOWS:
            # Download only: loading them from the cache would fail for a user
            # name with non-ASCII characters (see _init_ocr)
            from paddlex.inference.utils.official_models import official_models
            for name in dirs:
                official_models[name]
        else:
            tmp_ocr = PaddleOCR(
                lang="ch",
                text_detection_model_name=OCR_DET_MODEL,
                text_recognition_model_name=OCR_REC_MODEL,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
            del tmp_ocr

        cache_base = os.path.expanduser("~/.paddlex/official_models")
        for name, dst in dirs.items():
            src = os.path.join(cache_base, name)
            if ok(src):
                tmp = dst + ".copying"
                for d in (tmp, dst):
                    if os.path.isdir(d):
                        shutil.rmtree(d)
                shutil.copytree(src, tmp)
                os.replace(tmp, dst)
                print(f"  Copied {name} to local models/")
        if not all(ok(d) for d in dirs.values()):
            print("  Could not copy the models locally; using PaddleOCR's cache directly")
            return None, None
    return dirs[OCR_DET_MODEL], dirs[OCR_REC_MODEL]


def _init_ocr():
    """Initialize PaddleOCR with the local models and the best device."""
    det_dir, rec_dir = _ensure_models()

    # CUDA only; PaddlePaddle has no Apple MPS support
    device = "cpu"
    onednn_broken = False
    try:
        import paddle
        if paddle.device.is_compiled_with_cuda():
            device = "gpu:0"
            print("  Using GPU (CUDA)")
        # Paddle 3.3's oneDNN executor crashes on the detection model
        # (ConvertPirAttribute2RuntimeAttribute not support ...). Without oneDNN
        # OCR works, 8x slower, which is why requirements.txt pins 3.2.2 on
        # Windows; this is for a build that has it anyway. Apple builds have none.
        onednn_broken = paddle.__version__.startswith("3.3.") and paddle.base.core.is_compiled_with_onednn()
    except Exception:
        pass
    if device == "cpu":
        print("  Using CPU")

    kw = dict(use_doc_orientation_classify=False, use_doc_unwarping=False,
              use_textline_orientation=False, device=device)
    if onednn_broken:
        kw["enable_mkldnn"] = False
    if det_dir and rec_dir and WINDOWS and not _MODELS_DIR.isascii():
        # Paddle's C++ on Windows can't open a path with non-ASCII characters
        # (a Chinese user or folder name); a relative one is plain ASCII. The
        # models are read here, once; nothing else depends on the directory at
        # this point (the scan's threads have finished, and the ffmpeg that
        # may still be decoding the sound got an absolute path)
        cwd = os.getcwd()
        os.chdir(_MODELS_DIR)
        try:
            return PaddleOCR(text_detection_model_dir=OCR_DET_MODEL,
                             text_recognition_model_dir=OCR_REC_MODEL, **kw)
        finally:
            os.chdir(cwd)
    if det_dir and rec_dir:
        return PaddleOCR(text_detection_model_dir=det_dir,
                         text_recognition_model_dir=rec_dir, **kw)
    return PaddleOCR(text_detection_model_name=OCR_DET_MODEL,
                     text_recognition_model_name=OCR_REC_MODEL, **kw)


def analyze_name_regions_with_ocr(ocr, video_path):
    """Masks and the texts read, with a pre-initialized OCR (benchmark_ocr.py)."""
    masks, _role_map, texts, _hidden_roles = _analyze(ocr, video_path)
    return masks, texts


def analyze_name_regions(video_path):
    """Main entry point: masks only (backward-compatible)."""
    return analyze_name_regions_full(video_path)["name_masks"]


def analyze_name_regions_full(video_path):
    """Full name-detection result: {name_masks, role_map, hidden_roles}."""
    print("Initializing PaddleOCR...")
    ocr = _init_ocr()
    masks, role_map, _texts, hidden_roles = _analyze(ocr, video_path)
    return {"name_masks": masks, "role_map": role_map, "hidden_roles": hidden_roles}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Detect character name regions")
    parser.add_argument("video_path", help="Path to video file")
    args = parser.parse_args()

    result = analyze_name_regions_full(args.video_path)
    print(json.dumps(result, indent=2, ensure_ascii=False))
