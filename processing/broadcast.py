#!/usr/bin/env python3
"""What the scan's cheap samples say about the broadcast, learned from each
video itself.

The night scan (analyze_night) stores two small pictures of every 2 s sample:
the two role columns (role_strip) and a 32x18 thumbnail of the whole frame.
Some things repeat pixel for pixel through a broadcast, so one look at them is
enough to recognise them everywhere else, without OCR:

- the player sidebar, on screen through every day and never in a night
  (sidebar_presence);
- the studio screen's "天黑请闭眼" picture at nightfall and its "天亮请睁眼"
  one at dawn, shown since S23E26 (PhaseScreens): OCR reads each once, at a
  change of the red light;
- what fills the time before the game and its breaks: the commentators' set,
  title cards (off_game);
- the role board, all twelve roles full screen. It belongs to the end of the
  game, but an operator can put it up early: S24E03 G2 showed it for 2 s right
  after the first night (early_boards).

Colours, skins and layouts change from season to season (even for one evening:
S24E08's Christmas set), which is why nothing here is a stored template.
"""

import cv2
import numpy as np

# The role columns: the ribbons sit at 0.100-0.128 and 0.877-0.905 of the
# width in every season (S21-S24)
STRIP_X = ((0.09, 0.14), (0.86, 0.915))
STRIP_W, STRIP_H = 10, 90

# Sidebar
SIDEBAR_SPAN = (0.15, 0.95)   # share of the video the usual picture is learned from
SIDEBAR_TOL = 14              # colour difference that still counts as the same picture (0-255) while learning
SIDEBAR_MATCH_TOL = 22        # ... and when comparing with the learned picture
SIDEBAR_ON = 0.6              # share of the sidebar's steady pixels that must match (seen: 0 or 1, nothing between)
SIDEBAR_MIN_SAMPLES = 15      # fewer samples showing it than this: not learned

# Camera cuts: rows of the thumbnail compared (below the studio screen, whose
# picture changes with the light), and the correlation between two samples
# under which they are different shots. At 100 real changes of the light over
# the table it was 0.69-0.98, at cuts mostly under 0.5 (S22-S24)
CUT_ROWS = slice(6, 18)
CUT_LIKENESS = 0.62

# Studio screen: rows and columns of the 32x18 thumbnail it covers in the
# table shot (x 0.22-0.78, y 0-0.33)
SCREEN_ROWS, SCREEN_COLS = slice(0, 6), slice(7, 25)
SCREEN_SAME = 30              # mean colour difference: the same screen picture (seen 0-28, others 42 or more)
SCREEN_CHANGED = 20           # it must differ this much from the ordinary table shot to be worth reading
SCREEN_GAP = 10               # s; samples of one showing are at most this far apart (the camera cuts to a player and back)
SCREEN_READS = 4              # OCR readings per change of the light while looking for it
SCREEN_BOUNDARIES = 3         # changes of the light tried before concluding there are none

# The commentators' set and the like (see off_game). Seen in 61 games: sets show
# in 0% of the night and day samples, the table in 43-66% of the night's, a
# player's close-up in 1% and more of the day's
SET_SAME = 20                 # mean colour difference that still counts as the same picture (breaks: 4-18)
SET_MIN_SAMPLES = 10          # fewer samples before the game than this: not one of these pictures
SET_AT_NIGHT = 0.05           # share of the known nights' samples it may be shown in at most
SET_BY_DAY = 0.01             # ... and of the days'

# Role board
BOARD_TAIL = 300              # s before the end of the video in which the final board is looked for
BOARD_STEP = 10               # mean thumbnail change between samples of one picture (the board floats: 6-9)
BOARD_MIN_RUN = 8             # s the final board stays up at least
BOARD_SAME = 30               # mean colour difference: the board (a sample of a fade 19, other pictures 48 or more)
BOARD_EARLY_MAX = 30          # s; what shows longer than this in all before the end is no board


def role_strip(frame):
    """The two role columns side by side, STRIP_H x 2*STRIP_W BGR (uint8)."""
    w = frame.shape[1]
    return np.concatenate([cv2.resize(frame[:, int(a * w):int(b * w)], (STRIP_W, STRIP_H),
                                      interpolation=cv2.INTER_AREA) for a, b in STRIP_X], axis=1)


def _runs(on, t, gap):
    """[(first, last)] sample indices of the runs of `on`, bridging gaps of up
    to `gap` s between samples that are on."""
    idx = np.flatnonzero(on)
    if not len(idx):
        return []
    cut = np.flatnonzero(np.diff(t[idx]) > gap)
    starts = np.concatenate([[0], cut + 1])
    ends = np.concatenate([cut, [len(idx) - 1]])
    return [(int(idx[a]), int(idx[b])) for a, b in zip(starts, ends)]


def _structure(thumbs):
    """What camera_cuts compares, a row per thumbnail: the product of two rows
    is the correlation of their pictures."""
    g = np.stack([cv2.cvtColor(th, cv2.COLOR_BGR2GRAY)[CUT_ROWS] for th in thumbs]).astype(np.float32)
    g = g.reshape(len(g), -1)
    g -= g.mean(axis=1, keepdims=True)
    return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-3)


def camera_cuts(thumbs):
    """Per sample, does it show another shot than the sample before it?

    Compares the structure of the two pictures (the correlation of their
    grey thumbnails), not their brightness or colour: when the studio's light
    turns red or back over the table shot, every pixel changes, by up to 66 of
    255 in the mean, while a cut between two shots may change them by 50."""
    g = _structure(thumbs)
    return np.concatenate([[False], (g[1:] * g[:-1]).sum(axis=1) < CUT_LIKENESS])


# ── Player sidebar ──

def _usual_picture(strips, refs=160):
    """Per strip pixel, the colour that recurs most over the samples and the
    share of samples showing it (within SIDEBAR_TOL)."""
    c = strips[np.linspace(0, len(strips) - 1, min(len(strips), refs)).astype(int)].astype(np.int16)
    share = np.zeros(c.shape[1:3])
    best = np.zeros(c.shape[1:3], dtype=int)
    for k in range(len(c)):
        s = (np.abs(c - c[k]).max(axis=-1) <= SIDEBAR_TOL).mean(axis=0)
        up = s > share
        share[up] = s[up]
        best[up] = k
    return np.take_along_axis(c, best[None, ..., None], axis=0)[0], share


def sidebar_presence(t, strips, duration, least=SIDEBAR_MIN_SAMPLES):
    """Per sample, does it show the player sidebar? A bool array, or None when
    no steady picture could be learned from the role columns (it needs `least`
    samples showing it).

    The ribbons, their frames and the ornaments between them are the same
    pixels in every sample that shows the sidebar, while the studio behind
    changes with every cut: the steadiest pixels give a first picture, the
    samples matching it refine it, and a sample shows the sidebar when most of
    those pixels match. Whether the picture is a sidebar at all is for the
    caller to confirm with one OCR reading.
    """
    mid = (t > SIDEBAR_SPAN[0] * duration) & (t < SIDEBAR_SPAN[1] * duration)
    if mid.sum() < least:
        return None
    ref, share = _usual_picture(strips[mid])
    steady = share >= max(0.3, np.percentile(share, 60))
    if not steady.any():
        return None
    s16 = strips.astype(np.int16)
    score = None
    for _ in range(3):
        score = (np.abs(s16 - ref).max(axis=-1) <= SIDEBAR_MATCH_TOL)[:, steady].mean(axis=1)
        near = mid & (score > SIDEBAR_ON)
        if near.sum() < least:
            return None
        ref = np.median(s16[near], axis=0).astype(np.int16)
        steady = (np.abs(s16[near] - ref).max(axis=-1) <= SIDEBAR_MATCH_TOL).mean(axis=0) >= 0.85
        if not steady.any():
            return None
    return score > SIDEBAR_ON


# ── The studio screen at nightfall and at dawn ──

class PhaseScreens:
    """When the studio screen showed "天黑请闭眼" / "天亮请睁眼".

    read(time) -> "night", "dawn" or None is the OCR reading of one frame
    (analyze_names.banner_in_frame); results are remembered. learn() finds
    each picture at the red light's changes; `night` and `dawn` then list
    every showing as (first sample time, last sample time).
    """

    def __init__(self, t, thumbs, read):
        self.t = t
        self.top = thumbs[:, SCREEN_ROWS, SCREEN_COLS].astype(np.float32)
        self._read = read
        self._seen = {}
        self.night, self.dawn = [], []

    @property
    def known(self):
        return bool(self.night or self.dawn)

    def read(self, i):
        if i not in self._seen:
            self._seen[i] = self._read(float(self.t[i]))
        return self._seen[i]

    def _dist(self, ref):
        return np.abs(self.top - ref).mean(axis=(1, 2, 3))

    def learn(self, kind, changes, red):
        """Look for the `kind` picture around the given changes of the red
        light (times), then for all its other showings."""
        offsets = (2, 4, 0, 6, -2) if kind == "night" else (4, 2, 6, 8, 0)
        for c in changes[:SCREEN_BOUNDARIES]:
            # The red-lit table shot of the same night, without the picture
            calm = ((self.t > c + 8) & (self.t < c + 60) if kind == "night"
                    else (self.t > c - 60) & (self.t < c - 1)) & red
            if calm.sum() < 3:
                continue
            usual = np.median(self.top[calm], axis=0)
            reads = 0
            for off in offsets:
                i = int(np.argmin(np.abs(self.t - (c + off))))
                if np.abs(self.top[i] - usual).mean() < SCREEN_CHANGED:
                    continue
                if reads >= SCREEN_READS:
                    break
                reads += 1
                if self.read(i) == kind:
                    self._collect(kind, i)
                    return True
        return False

    def _collect(self, kind, i):
        """All showings of the picture sample i was read to be. A showing far
        from the ones read so far is read too: a look-alike is not one."""
        dist = self._dist(self.top[i])
        found = []
        for a, b in _runs(dist < SCREEN_SAME, self.t, SCREEN_GAP):
            best = a + int(np.argmin(dist[a:b + 1]))
            order = [best] + [k for k in range(b, a - 1, -1) if k != best]
            if any(self.read(k) == kind for k in order[:2]):
                found.append((float(self.t[a]), float(self.t[b])))
        setattr(self, kind, found)

    def between(self, kind, t0, t1):
        """The showings of `kind` that touch [t0, t1]."""
        return [(a, b) for a, b in getattr(self, kind) if b >= t0 and a <= t1]


# ── What the commentators talk over outside the game ──

def off_game(t, thumbs, start, night, day):
    """Per sample, does it show a picture that belongs to the breaks: the
    commentators' set, a title card? A bool array, or None without any.

    Those fill the time before the game (before `start`, the first card
    viewing), and the game itself, unlike the table and the players, hardly
    shows them again: night, day say which samples belong to its known nights
    and to days with the sidebar up.
    """
    flat, structure = thumbs.astype(np.float32).reshape(len(t), -1), _structure(thumbs)
    before = np.flatnonzero(t < start)
    alike = np.array([np.abs(flat[before] - flat[i]).mean(axis=1) < SET_SAME for i in before])
    shown, left = None, np.ones(len(before), bool)
    while left.any():
        k = int(np.argmax((alike & left).sum(axis=1)))
        group = before[alike[k] & left]
        if len(group) < SET_MIN_SAMPLES:
            break
        left[alike[k]] = False
        picture = np.median(flat[group], axis=0)
        again = structure @ _structure(picture.reshape(1, *thumbs.shape[1:]).astype(np.uint8))[0] >= CUT_LIKENESS
        if again[night].mean() < SET_AT_NIGHT and again[day].mean() < SET_BY_DAY:
            here = np.abs(flat - picture).mean(axis=1) < SET_SAME
            shown = here if shown is None else shown | here
    return shown


# ── Role boards shown early ──

def _still_pictures(t, thumbs, t0, t1):
    """[(first, last sample, thumbnail)] of the pictures that hold still in
    (t0, t1] for as long as the board does."""
    step = np.concatenate([[np.inf], np.abs(np.diff(thumbs.astype(np.float32), axis=0)).mean(axis=(1, 2, 3))])
    return [(a, b, np.median(thumbs[a:b + 1].astype(np.float32), axis=0))
            for a, b in _runs((step < BOARD_STEP) & (t > t0) & (t <= t1), t, 2.5) if t[b] - t[a] >= BOARD_MIN_RUN]


def first_board(t, thumbs, t0, t1, is_board):
    """When a role board first shows between t0 and t1, or None. is_board
    (time) -> bool reads every picture that holds still there once."""
    read = []
    for a, b, picture in _still_pictures(t, thumbs, t0, t1):
        if any(np.abs(picture - other).mean() < BOARD_SAME for other in read):
            continue
        if is_board(float(t[(a + b) // 2])):
            return float(t[a])
        read.append(picture)
    return None


def early_boards(t, thumbs, after, is_board):
    """Showings of the final role board before the end of the game, as
    [(first sample time, last sample time, the board's thumbnail)].

    The final board is a picture that stays for a while within BOARD_TAIL of
    the end. Whatever such picture also turned up for a moment earlier in the
    game (after `after`, the end of the card viewing) is read once: is_board
    (time) -> bool says whether it is a role board. The table and the usual
    close-ups show for minutes in all, so they are never read.
    """
    if len(t) < 10:
        return []
    th = thumbs.astype(np.float32)
    for a, _, ref in _still_pictures(t, thumbs, t[-1] - BOARD_TAIL, t[-1]):
        same = np.abs(th - ref).mean(axis=(1, 2, 3)) < BOARD_SAME
        same[(t < after) | (t > t[a] - BOARD_TAIL)] = False
        runs = _runs(same, t, 4)
        if not runs or sum(t[y] - t[x] + 2 for x, y in runs) > BOARD_EARLY_MAX:
            continue
        middle = [float(t[(x + y) // 2]) for x, y in runs]
        if is_board(middle[0]):
            return [(float(t[x]), float(t[y]), ref) for (x, y), m in zip(runs, middle)
                    if m == middle[0] or is_board(m)]
    return []
