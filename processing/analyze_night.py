#!/usr/bin/env python3
"""Detect the card viewing and the night phases of a werewolf broadcast.

At night the studio's light turns red. That shows best on the floor in the
bottom corners of the table shot, where red then outweighs green and blue by
2.4 to 4 times (by day 0.8 to 1.6). Half of a night is shown from other cameras
though (the wolves' discussion, masked close-ups), so the light alone gives
only pieces of it. What joins or separates the pieces:

- the player sidebar: up all day, never at night;
- the studio screen, which reads "天黑请闭眼" at every nightfall and
  "天亮请睁眼" at every dawn (since S23E26);
- how the light changes: over the table shot it is a nightfall or a dawn, with
  a camera cut it only means that the camera left or came back;
- the sound: at night the commentators talk, by day the players (sound.py).

Algorithm:
1. Scan every 2 seconds: the corners' redness, camera motion, and two small
   pictures (the whole frame, the role columns)
2. Find the card viewing (analyze_cards); no night comes before it
3. Join the bursts of red light that belong to one night
4. Add nights the studio left unlit, from the studio screen
5. Pin the boundaries to the change of the light, add safety buffers
6. Add nights that are only heard
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import cv2
import numpy as np

import platform_compat  # noqa: F401  (UTF-8 output on Windows)
from broadcast import PhaseScreens, camera_cuts, early_boards, first_board, off_game, role_strip, sidebar_presence
from sound import commentary, features, listen


RED_THRESH = 2.0   # corner redness at night (see _frame_redness)
KEEP_THRESH = 1.7  # ... which a burst of it may sink to (dim close-ups; a day reaches 1.78 in 0.3% of its samples)
OFF_THRESH = 1.5   # below this the light is off
ENTRY_BUFFER = 2.0  # seconds the overlay starts before the light turns red
EXIT_BUFFER = 1.0   # seconds the overlay lasts after the light stops being red
REFINE_STEP = 0.25  # seconds; fine-scan resolution for boundary refinement
MIN_PHASE_DURATION = 15  # s; the shortest nights end a game: 22 s (S23E28 G1), then 39-47 s

SCAN_INTERVAL = 2  # seconds between sampled frames
# Each sample also reads the frame MOTION_DT later and records how much a
# 32x18 grey thumbnail changed (0-255): camera motion or a cut within a
# quarter second. The card-viewing tour (analyze_cards) is the one stretch
# before the first night where the picture keeps moving like that.
MOTION_DT = 0.25
# Decoding takes most of the scan's time. OpenCV hands these options on to
# FFmpeg, which then leaves out the frames no other frame refers to: every
# second one in YouTube's H.264, 40% of the work. A sample is up to 3 frames
# (50 ms) late then. OpenCV doesn't count what is left out, so the scan goes by
# time stamps, and anything that needs an exact frame opens its own capture.
SCAN_OPTIONS = ("OPENCV_FFMPEG_CAPTURE_OPTIONS", "avdiscard;nonref")
SEEK_LEADS = (10, 60)  # seconds; seeking counts frames too and ends up to a few seconds late


class Scan(NamedTuple):
    """scan_video()'s parallel arrays, one entry per sample."""
    t: np.ndarray       # sample time (s)
    red: np.ndarray     # corner redness (_frame_redness)
    motion: np.ndarray  # thumbnail change over the MOTION_DT after the sample
    thumbs: np.ndarray  # 32x18 BGR thumbnails (uint8)
    strips: np.ndarray  # the role columns (uint8, broadcast.role_strip)


def _thumb_colour(frame):
    """32x18 BGR thumbnail (uint8): which set or shot a frame shows."""
    return cv2.resize(frame, (32, 18), interpolation=cv2.INTER_AREA)


def _grey(thumb):
    return cv2.cvtColor(thumb, cv2.COLOR_BGR2GRAY).astype(np.float32)


def _thumb(frame):
    """32x18 grey thumbnail (float32) for cheap motion / cut measures."""
    return _grey(_thumb_colour(frame))


def _capture_from(video_path, start):
    """A capture of the video standing at or shortly before `start` (s)."""
    cap = cv2.VideoCapture(video_path)
    for lead in (*SEEK_LEADS, start):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0, start - lead) * 1000)
        if cap.grab() and cap.get(cv2.CAP_PROP_POS_MSEC) <= start * 1000:
            break
    return cap


def _frame_at(cap, t):
    """The frame at t (s), or the first one after it that the decoder gives;
    None after the end. Only moves forward."""
    while cap.get(cv2.CAP_PROP_POS_MSEC) < t * 1000 - 1:
        if not cap.grab():
            return None
    ok, frame = cap.retrieve()
    return frame if ok else None


def _frame_redness(frame):
    """How far red outweighs the stronger of green and blue in the bottom
    corners' mean colour, the larger of the two corners.

    One corner is enough: S24 covers the right one with a picture of the
    judge for much of the night. Against the stronger of green AND blue
    because of the studio's purple day light, which is as strong in red over
    green as some close-ups of a night (R/G, used until 2026-12: 1.6 against
    1.5-2.1). R/G also left S24's red floor at 2.45-2.55, right at the
    threshold it needed (2.5), so whole nights fell apart (S24E06 G3).
    """
    h, w = frame.shape[:2]
    best = 0.0
    for x0, x1 in ((0.02, 0.12), (0.88, 0.98)):
        b, g, r = frame[int(h * 0.88):int(h * 0.93), int(w * x0):int(w * x1)].mean(axis=(0, 1))
        best = max(best, r / (max(g, b) + 1))
    return best


def _scan_segment(args):
    """Scan one contiguous segment of the video (its own VideoCapture): a list
    per Scan field."""
    video_path, start_sec, end_sec, scan_interval = args
    cap = _capture_from(video_path, start_sec)
    out = Scan([], [], [], [], [])
    for sec in range(start_sec, end_sec, scan_interval):
        frame = _frame_at(cap, sec)
        if frame is None:
            break
        thumb = _thumb_colour(frame)
        out.t.append(sec)
        out.red.append(_frame_redness(frame))
        out.strips.append(role_strip(frame))
        out.thumbs.append(thumb)
        later = _frame_at(cap, sec + MOTION_DT)
        out.motion.append(0.0 if later is None else float(np.abs(_thumb(later) - _grey(thumb)).mean()))
    cap.release()
    return out


def scan_video(video_path, num_workers=0):
    """Sample the whole video every SCAN_INTERVAL seconds: a Scan.

    num_workers: 0=auto (3 threads), 1=sequential, N=use N threads.
    Threading is used because cv2 releases the GIL during video decode.
    """
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps)
    cap.release()

    if num_workers == 0:
        num_workers = 3  # optimal: diminishing returns beyond 3 threads

    # Split video into segments aligned to SCAN_INTERVAL
    total_samples = len(range(0, duration, SCAN_INTERVAL))
    samples_per_worker = max(1, (total_samples + num_workers - 1) // num_workers)
    segments = [(video_path, first * SCAN_INTERVAL, min(first + samples_per_worker, total_samples) * SCAN_INTERVAL,
                 SCAN_INTERVAL) for first in range(0, total_samples, samples_per_worker)]

    # Only now, after a first capture has made OpenCV load FFmpeg: on Windows
    # FFmpeg may keep the environment it was loaded in
    name, options = SCAN_OPTIONS
    before = os.environ.get(name)
    os.environ[name] = options
    try:
        with ThreadPoolExecutor(max_workers=max(1, len(segments))) as pool:
            parts = list(pool.map(_scan_segment, segments))
    finally:
        os.environ.pop(name) if before is None else os.environ.update({name: before})
    t, red, motion, thumbs, strips = ([v for p in parts for v in p[k]] for k in range(5))

    print(f"  Sampled {len(t)} frames ({duration}s video, "
          f"{SCAN_INTERVAL}s interval, {len(segments)} workers)")
    return Scan(np.array(t, dtype=float), np.array(red), np.array(motion),
                np.array(thumbs, dtype=np.uint8).reshape(-1, 18, 32, 3),
                np.array(strips, dtype=np.uint8).reshape(len(strips), *(strips[0].shape if strips else (0, 0, 3))))


def find_red_clusters(t, red):
    """Stretches of red light as [(first, last) sample times]: samples of at
    least RED_THRESH and the KEEP_THRESH ones next to them."""
    lit = red >= RED_THRESH
    dim = red >= KEEP_THRESH
    for order in (range(1, len(red)), range(len(red) - 2, -1, -1)):
        step = -1 if order.step == 1 else 1
        for i in order:
            lit[i] |= dim[i] and lit[i + step]
    clusters = []
    for x in t[lit]:
        if clusters and x - clusters[-1][1] < 1.5 * SCAN_INTERVAL:
            clusters[-1][1] = float(x)
        else:
            clusters.append([float(x), float(x)])
    return [tuple(c) for c in clusters]


# ── Joining the bursts of red light of one night ──
# A burst shorter than this (seconds) whose light neither came on nor went off
# over the table shot is something red in a close-up (a costume, a can): three
# of those once made a 110 s "night" of a duel in the middle of a day (S24E01 G2)
MIN_BURST = 6
# So long (s) a burst may be interrupted, as by somebody in front of the corner.
# Not where the light was seen to change (Burst)
MAX_BLINK = 7
# Longest gap (seconds) between two bursts of one night, with no day in
# evidence between them: where the studio screen tells day from night, and
# where it does not. The wolves' discussion alone keeps the camera off the
# table for 152 s (S23E26 G3).
MAX_GAP_SCREENS = 300
MAX_GAP = 180
# A light seen to go off or to come on over the table (Burst.dark / .lit) means
# day; only for gaps of this length (s), as the shortest day lasted 24 s, after a
# self-destruct (S22E49 G3): too short for the sidebar to show
MIN_DAY = 16
# The light changed if the redness of the picture's whole lower half did, by this
# much (0.11-0.6 at 118 real changes). Up to 0.08 it is one corner's: somebody
# stepping out of a red pillar's way (S23E26 G2), a costume
GLOW_STEP = 0.10
# Where the studio screen's pictures show relative to the light's changes (s)
DAWN_LEAD = 2            # 天亮请睁眼: from this long before the light goes off
DAWN_LAG = 24            # ... until this long after
NIGHT_LEAD = 12          # 天黑请闭眼: from this long before the light turns red
NIGHT_LAG = 6            # ... until this long after
# A night whose light changed while the camera was elsewhere starts / ends at
# the studio screen's picture when that shows this close to its red light (s)
SCREEN_REACH = 60
# Early role boards (broadcast.early_boards): frames BOARD_STEP apart are
# searched for a trace of the board, which fades in and out
BOARD_STEP = 0.1
BOARD_TRACE = 0.06   # share of the board in a cross-fade
BOARD_PAD = 1.0      # s of cover beyond its first and last trace (the player looks 4 times
                     # a second, half as often in video time at double speed)
# An unlit night lasts from 天黑请闭眼 to 天亮请睁眼, at most this long (s)
UNLIT_MAX = 600
# A night that shows neither light nor studio screen is still heard: the
# commentators talk for HEARD_MIN s and more, over a picture that is neither
# their own (a break) nor a day's with its sidebar
HEARD_MIN = 40   # all nights but one last 39 s and more
HEARD_LEAD = 6   # s they may take to begin (known nights: 95% within 6)
HEARD_DIP = 10   # s they may fall silent


class _Evidence:
    """What tells day from night besides the light. The player sidebar and the
    studio screen are recognised in the scan's samples (see broadcast.py);
    OCR, loaded on first use, only confirms each once. Where the scan can't
    tell, every question goes to OCR."""

    def __init__(self, video_path, scan):
        self.video_path = video_path
        self.scan = scan
        self.screens = PhaseScreens(scan.t, scan.thumbs, self._read_banner)
        self.ocr = None
        self._sidebar = None

    def _load(self):
        if self.ocr is None:
            from analyze_names import _init_ocr
            self.ocr = _init_ocr()
            self.cap = cv2.VideoCapture(self.video_path)
            self.fps = self.cap.get(cv2.CAP_PROP_FPS)

    def frame_at(self, t):
        self._load()
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(max(0.0, t) * self.fps)))
        ok, frame = self.cap.read()
        return frame if ok else None

    def _read_banner(self, t):
        from analyze_names import banner_in_frame
        frame = self.frame_at(t)
        return None if frame is None else banner_in_frame(self.ocr, frame)

    def _read_sidebar(self, t):
        from analyze_names import sidebar_visible
        frame = self.frame_at(t)
        return frame is not None and sidebar_visible(self.ocr, frame)

    def is_board(self, t):
        from analyze_names import role_board_visible
        frame = self.frame_at(t)
        return frame is not None and role_board_visible(self.ocr, frame)

    @property
    def sidebar(self):
        """Per scan sample: is the sidebar up? None when it wasn't learned."""
        if self._sidebar is None:
            on = sidebar_presence(self.scan.t, self.scan.strips, self.scan.t[-1] + SCAN_INTERVAL)
            if on is not None:
                shown = self.scan.t[on]
                if not any(self._read_sidebar(shown[int(len(shown) * f)]) for f in (0.5, 0.25, 0.75)):
                    on = None
            print("  Player sidebar: " + ("not recognised, using OCR" if on is None else
                                          f"up in {on.mean():.0%} of the samples, first at {_fmt(shown[0])}"))
            self._sidebar = (on,)
        return self._sidebar[0]

    def sidebar_at(self, t):
        """Is the player sidebar on screen at time t?"""
        if self.sidebar is None:
            return self._read_sidebar(t)
        i = min(int(round(t / SCAN_INTERVAL)), len(self.sidebar) - 1)
        return bool(self.sidebar[max(0, i)])

    def sidebar_between(self, t0, t1):
        """Does the sidebar show anywhere in (t0, t1)?"""
        if self.sidebar is None:
            return any(self._read_sidebar(t) for t in np.arange(t0 + 5, t1, 10))
        return bool(self.sidebar[(self.scan.t > t0) & (self.scan.t < t1)].any())

    def first_sidebar(self, t0, t1):
        """First time in [t0, t1] the sidebar shows (to ~2 s), or None."""
        if self.sidebar is not None:
            shown = self.scan.t[self.sidebar & (self.scan.t >= t0) & (self.scan.t <= t1)]
            return float(shown[0]) if len(shown) else None
        t = t0
        while t <= t1:
            if self._read_sidebar(t):
                lo, hi = max(t0, t - DAWN_SEARCH_STEP), t
                while hi - lo > 2:
                    mid = (lo + hi) / 2
                    lo, hi = (lo, mid) if self._read_sidebar(mid) else (mid, hi)
                return hi
            t += DAWN_SEARCH_STEP
        return None

    def close(self):
        if self.ocr is not None:
            self.cap.release()


def _day_between(t0, t1, evidence):
    """Does a day lie between a burst of red light ending at t0 and one
    starting at t1? True when the sidebar shows, or the studio screen's dawn
    picture after the first or its nightfall picture at the second."""
    screens = evidence.screens
    return (evidence.sidebar_between(t0, t1)
            or bool(screens.between("dawn", t0 - DAWN_LEAD, min(t1, t0 + DAWN_LAG)))
            or any(a > t0 for a, _ in screens.between("night", t1 - NIGHT_LEAD, t1 + NIGHT_LAG)))


class Burst(NamedTuple):
    """A stretch of red light. lit / dark: the light was seen to come on / go
    off, over a shot the camera stayed on; False where it cut to or from the
    light."""
    start: float
    end: float
    lit: bool
    dark: bool


def _glow(thumbs):
    """_frame_redness of the whole lower half of the picture, per sample."""
    b, g, r = np.moveaxis(thumbs[:, 9:].astype(np.float32).mean(axis=(1, 2)), 1, 0)
    return r / (np.maximum(b, g) + 1)


def red_bursts(scan):
    """The bursts of red light (see MIN_BURST), earliest first."""
    cuts, glow = camera_cuts(scan.thumbs), _glow(scan.thumbs)

    def on_shot(i, step, n):
        """Up to n samples from i on in direction step, without a cut."""
        out = []
        for j in range(i + step, i + (n + 1) * step, step):
            if not 0 <= j < len(cuts) or cuts[max(j, j - step)]:
                break
            out.append(j)
        return out

    def changed(i, step):
        """Did the light change right outside a burst's edge sample i?"""
        off = next((j for j in on_shot(i, step, 2) if scan.red[j] < OFF_THRESH), None)
        return off is not None and glow[[i] + on_shot(i, -step, 2)].max() - glow[off] >= GLOW_STEP

    out, off = [], 0     # off: the sample after the last burst
    for s, e in find_red_clusters(scan.t, scan.red):
        on, last = np.searchsorted(scan.t, (s, e))
        lit, dark = changed(on, -1), changed(last, +1)
        if out and not lit:
            if not out[-1].dark and s - out[-1].end <= MAX_BLINK:
                out[-1], off = out[-1]._replace(end=e, dark=dark), last + 1
                continue
            if out[-1].dark and e - s < MIN_BURST and not cuts[off:on + 1].any():
                # The light went off over this very shot and did not come back: a
                # red dress walks past (S23E28 G1, as the last night ends)
                continue
        out.append(Burst(s, e, lit, dark))
        off = last + 1
    return [b for b in out if b.end - b.start >= MIN_BURST or b.lit or b.dark]


def same_night(a, b, evidence):
    """Do two bursts of red light, one after the other, belong to one night?
    Not when a day is in evidence between them, or when the light was seen to
    go off after the one or to come on for the other (see MIN_DAY): inside a
    night the camera leaves the light and comes back to it."""
    gap = b.start - a.end
    if gap > (MAX_GAP_SCREENS if evidence.screens.known else MAX_GAP):
        return False
    if gap >= MIN_DAY and (a.dark or b.lit):
        return False
    return not _day_between(a.end, b.start, evidence)


def join_bursts(bursts, cards, evidence):
    """The bursts grouped into nights: a list of lists. A card viewing between
    two of them (a re-deal) always separates them."""
    nights = []
    for b in bursts:
        last = nights[-1][-1] if nights else None
        if (last and not any(last.end <= start < b.start for start, _ in cards)
                and same_night(last, b, evidence)):
            nights[-1].append(b)
        else:
            nights.append([b])
    return nights


def _is_night(bursts, evidence):
    """Is a group of bursts a night? Not when it is short, and not when its
    light was never seen to come on or go off: that is a red-lit scene. The
    studio screen at either end, or three bursts and more (a night whose outer
    ones happen to begin and end on cuts), make up for that."""
    s, e = bursts[0].start, bursts[-1].end
    if e - s < MIN_PHASE_DURATION or s <= 0:   # red from the first frame on: the intro
        return False
    screens = evidence.screens
    return bool(len(bursts) >= 3 or any(b.lit or b.dark for b in bursts)
                or screens.between("night", s - NIGHT_LEAD, s + NIGHT_LAG)
                or screens.between("dawn", e - DAWN_LEAD, e + DAWN_LAG))


def _frames(cap, fps, t0, t1, step=REFINE_STEP):
    """Yield (t, frame) for t in [t0, t1) at `step` resolution.

    Seeks once, then decodes sequentially (a seek per sample would decode
    from the previous keyframe every time).
    """
    pos = int(round(t0 * fps))
    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
    for k in range(int(round((t1 - t0) / step))):
        t = t0 + k * step
        target = int(round(t * fps))
        while pos < target and cap.grab():
            pos += 1
        ret, frame = cap.read()
        if not ret:
            return
        pos += 1
        yield t, frame


def _scan_window(cap, fps, t0, t1, step=REFINE_STEP):
    """Yield (t, redness) for t in [t0, t1) at `step` resolution."""
    for t, frame in _frames(cap, fps, t0, t1, step):
        yield t, _frame_redness(frame)


def refine_boundaries(video_path, phases, threshold=RED_THRESH):
    """Locate each phase's exact red-on / red-off time.

    The coarse scan samples every SCAN_INTERVAL seconds, so a raw boundary
    is only known to within one interval: the light turned red somewhere
    in (start - 2*SCAN_INTERVAL, start] (two intervals: see below) and
    stopped being red somewhere in [end, end + SCAN_INTERVAL). Re-scan
    those windows at REFINE_STEP so the
    buffers apply to the real transition instead of the sample grid (which
    made the overlay lead vary between ~1s and ~4s).
    """
    if not phases:
        return phases
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    refined = []
    for s, e in phases:
        # Entry: look back two intervals, not one. A brief camera cut can
        # land exactly on the first red grid sample after the light comes
        # on, which pushes the cluster start one interval late; the real
        # red-on is then just before the (non-red) previous grid sample.
        on = float(s)
        for t, r in _scan_window(cap, fps, max(0.0, s - 2 * SCAN_INTERVAL + REFINE_STEP), s):
            if r >= threshold:
                on = t
                break
        off = float(e)
        for t, r in _scan_window(cap, fps, e + REFINE_STEP, e + SCAN_INTERVAL):
            if r < threshold:
                break
            off = t
        refined.append((on, off))
    cap.release()
    return refined


def _reach_screens(phases, nights, evidence):
    """Start / end a night at the studio screen's picture where the camera was
    off the table when the light changed: the red light then shows late or is
    last seen early, and the close-ups in between carry the players' roles.
    nights: the bursts behind each phase, for whether the change was seen."""
    out = []
    for k, ((s, e), bursts) in enumerate(zip(phases, nights)):
        lo = phases[k - 1][1] if k else 0.0
        hi = phases[k + 1][0] if k + 1 < len(phases) else float("inf")
        if not bursts[0].lit:
            fall = evidence.screens.between("night", max(lo, s - SCREEN_REACH), s + NIGHT_LAG)
            if fall and fall[-1][0] < s and not evidence.sidebar_between(fall[-1][0], s):
                s = fall[-1][0]
        if not bursts[-1].dark:
            dawn = evidence.screens.between("dawn", e, min(hi, e + SCREEN_REACH))
            if dawn and not evidence.sidebar_between(e, dawn[0][0]):
                e = max(e, dawn[0][0])
        out.append((s, e))
    return out


def unlit_nights(phases, scan, evidence):
    """Nights without any red light (S24E08 G1's third: the studio stayed blue),
    from the studio screen: a nightfall picture no known night accounts for,
    up to the next dawn picture, or to the sidebar's return. Right after a
    night it is the wrong picture, shown by mistake (S24E08 G3)."""
    found = []
    for a, b in evidence.screens.night:
        if any(s - NIGHT_LEAD <= a <= e + MIN_DAY for s, e in phases + found):
            continue
        limit = min([s for s, _ in phases if s > a] + [a + UNLIT_MAX, float(scan.t[-1])])
        dawns = [d for d, _ in evidence.screens.between("dawn", b, limit)]
        end = dawns[0] if dawns else evidence.first_sidebar(b + SCAN_INTERVAL, limit)
        if end is not None and end - a >= MIN_PHASE_DURATION and not evidence.sidebar_between(b, end - 1):
            print(f"  Unlit night {_fmt(a)} - {_fmt(end)} (from the studio screen)")
            found.append((a, end))
    return found


# ── Card viewing (看牌) and the first night ──
# The first night falls as the card-viewing tour ends: the director cuts from
# the last close-up to the table and the judge says "天黑请闭眼"; the red light
# comes on 0-7 s later (S21) or at once (S23). So the night after a tour
# starts exactly where the tour ends: a red night starting inside the tour
# (its close-ups of the red tablecloth read as night light; S22 first nights
# began 10-40 s early) or up to CARD_NIGHT_LINK after it is pinned there.
# When none starts that soon the night was missed, and is inserted:
# - hidden-roles broadcasts show the table for a few seconds, then cover the
#   night with the commentators, i.e. the set shown just before the tour,
#   and cut back at dawn (S22E47 G2/G3, S22E48 G1). If that set returns
#   within COVER_WITHIN of the tour and stays (gaps < COVER_GAP) for at
#   least COVER_MIN, the night ends when it leaves (to ~0.25 s), or when the
#   red light goes off on the table it cuts back to (S22E47 G2: 3 s later);
# - otherwise (S22E48 G2: the studio never switched the red light on for
#   night 1) the night runs to the first sighting of the player sidebar,
#   which only shows in daytime: searched every DAWN_SEARCH_STEP from
#   DAWN_SEARCH_FROM after the tour (first nights last 2.7-6 min) up to
#   DAWN_SEARCH_TO, then narrowed to ~2 s. That overshoots dawn by the time
#   the sidebar takes to appear (~0.5 min), but never undershoots.
CARD_NIGHT_LINK = 90
COVER_SAME = 20    # mean colour-thumbnail difference: still the pre-tour set
COVER_WITHIN = 30
COVER_GAP = 12
COVER_MIN = 30
COVER_RED_MAX = 20  # s past the commentators the table may stay red-lit
DAWN_SEARCH_FROM = 150
DAWN_SEARCH_TO = 600
DAWN_SEARCH_STEP = 20


def _mute_cards(scan, cards):
    """The scan with the red light ignored before the first card viewing ends
    and inside every one: no night precedes the first, and the red tablecloth
    behind some seats reads as night light in a tour's close-ups."""
    red = scan.red.copy()
    red[scan.t < cards[0][1]] = 0.0
    for cs, ce in cards[1:]:
        red[(scan.t >= cs) & (scan.t < ce)] = 0.0
    return scan._replace(red=red)


def _cover_span(scan, cs, ce, limit):
    """The commentators covering the night after the card viewing at cs..ce:
    when the set shown just before it returns within COVER_WITHIN of ce and
    stays (gaps < COVER_GAP) for at least COVER_MIN, (that set's median
    thumbnail, the set's last scan sample before limit), else None. Also
    what tells a hidden-roles broadcast's split screen from other grids
    (analyze_cards.find_grids)."""
    pre = (scan.t >= cs - 10) & (scan.t <= cs - 2)
    if pre.sum() < 3:
        return None
    ref = np.median(scan.thumbs[pre].astype(np.float32), axis=0)
    m = (scan.t > ce) & (scan.t < limit)
    dist = np.abs(scan.thumbs[m].astype(np.float32) - ref).mean(axis=(1, 2, 3))
    hits = scan.t[m][dist < COVER_SAME]
    if not len(hits) or hits[0] > ce + COVER_WITHIN:
        return None
    last = hits[0]
    for t in hits[1:]:
        if t - last > COVER_GAP:
            break
        last = t
    if last - hits[0] < COVER_MIN:
        return None
    return ref, float(last)


def _covered_night_end(video_path, scan, cs, ce, limit):
    """End of a night the broadcast covers with the commentators (the set
    shown just before the tour at cs..ce), or None when it does not go back
    to that set right after the tour (see COVER_*)."""
    cover = _cover_span(scan, cs, ce, limit)
    if cover is None:
        return None
    ref, last = cover
    # The cut away from the set lies within the next sample interval. The
    # table it cuts back to can still be red-lit for a few seconds: the
    # night lasts until that light goes off
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    end = None
    for t, frame in _frames(cap, fps, last + REFINE_STEP, last + COVER_RED_MAX):
        if end is None:
            if np.abs(_thumb_colour(frame).astype(np.float32) - ref).mean() >= COVER_SAME:
                end = t
            elif t >= last + SCAN_INTERVAL:
                end = last + SCAN_INTERVAL
        if end is not None:
            if _frame_redness(frame) < RED_THRESH:
                break
            end = t + EXIT_BUFFER
    cap.release()
    return end if end is not None else last + SCAN_INTERVAL


def _link_first_nights(results, cards, evidence, duration):
    """Start the night after each card tour where the tour ends, inserting
    it when it was missed (see CARD_NIGHT_LINK)."""
    for k, (cs, ce) in enumerate(cards):
        nxt = cards[k + 1][0] if k + 1 < len(cards) else float("inf")
        after = sorted((p for p in results if p["end"] > ce and p["start"] < nxt),
                       key=lambda p: p["start"])
        first = after[0] if after else None
        if first is not None and first["start"] <= ce + CARD_NIGHT_LINK:
            first["start"] = round(ce, 2)
            continue
        limit = min(ce + DAWN_SEARCH_TO, nxt, duration - 1)
        print(f"  No night follows the card viewing at {_fmt(ce)}:")
        dawn = _covered_night_end(evidence.video_path, evidence.scan, cs, ce, limit)
        if dawn is not None:
            print(f"    the commentators cover it until {_fmt(dawn)}")
        else:
            print("    looking for the first day's sidebar...")
            dawn = evidence.first_sidebar(ce + DAWN_SEARCH_FROM, limit)
        if dawn is None:
            print("    sidebar not found; first night left undetected")
        elif first is not None and first["start"] < dawn:
            first["start"] = round(ce, 2)  # its red bursts came late in the night
        else:
            print(f"    first night {_fmt(ce)} - {_fmt(dawn)} (no red light)")
            results.append({"start": round(ce, 2), "end": round(dawn, 2)})
    return sorted(results, key=lambda p: p["start"])


def heard_nights(results, cards, scan, evidence, levels):
    """Stretches that only the sound tells to be night (see HEARD_MIN), as
    [(start, end)]. results: the nights found so far, which the sound is learned
    from; levels: from listen()."""
    if levels is None:
        print("  No sound to listen to (no sound track, or no ffmpeg)")
    if levels is None or not results or not cards or evidence.sidebar is None:
        return []
    t, x = features(levels)
    sample = np.clip(np.rint(t / SCAN_INTERVAL).astype(int), 0, len(scan.t) - 1)
    day = evidence.sidebar[sample]
    inside, near = np.zeros(len(t), bool), np.zeros(len(t), bool)
    for p in results:
        inside |= (t > p["start"] + 5) & (t < p["end"] - 5)
        near |= (t > p["start"] - 5) & (t < p["end"] + 5)
    heard = commentary(t, x, inside, day & ~near)
    if heard is None:
        return []

    # What else they talk over: everything up to the last card viewing (the first
    # deal's night is known already), and their own set in a break
    in_night = np.zeros(len(scan.t), bool)
    for p in results:
        in_night |= (scan.t > p["start"]) & (scan.t < p["end"])
    breaks = off_game(scan.t, scan.thumbs, cards[0][0], in_night, evidence.sidebar & ~in_night)
    if breaks is None:
        return []
    other = breaks[sample] | day | near | (t < cards[-1][1] + 5)

    found, start, last = [], None, None
    for i in range(len(t) + 1):
        ends = i == len(t) or other[i]
        if start is not None and (ends or t[i] - t[last] > HEARD_DIP):
            if t[last] - t[start] >= HEARD_MIN and not day[last:].any():
                # No day follows: they may talk over the final role board
                board = first_board(scan.t, scan.thumbs, t[start], t[last], evidence.is_board)
                last = last if board is None else max(start, int(np.searchsorted(t, board)))
            if t[last] - t[start] >= HEARD_MIN:
                before = np.flatnonzero(other[:start])
                s = max(t[start] - HEARD_LEAD, t[before[-1]] + 1 if len(before) else 0.0)
                print(f"  Night heard, not seen: {_fmt(s)} - {_fmt(t[last])}")
                found.append((round(float(s), 2), round(float(t[last]) + EXIT_BUFFER, 2)))
            start = None
        if not ends and heard[i]:
            start, last = i if start is None else start, i
    return found


def _add_heard(results, heard):
    """The nights with the heard stretches added. One that begins or ends
    closer to a known night than any day lasts (MIN_DAY) is more of that
    night; between two nights that close, what was seen of them counts."""
    for s, e in heard:
        beside = [p for p in results if p["start"] < e + MIN_DAY and p["end"] > s - MIN_DAY]
        if not beside:
            results.append({"start": s, "end": e})
        elif len(beside) == 1:
            beside[0].update(start=min(s, beside[0]["start"]), end=max(e, beside[0]["end"]))
    return sorted(results, key=lambda p: p["start"])


def _fmt(t):
    m, sec = divmod(int(t), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _board_spans(video_path, showings):
    """Exact (start, end) of early role boards: each fades in and out within a
    sample interval of the samples that show it. Everything from the first to
    the last frame with a trace of the board counts."""
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    spans = []
    for a, b, board in showings:
        lo, hi = max(0.0, a - 2 * SCAN_INTERVAL), b + 2 * SCAN_INTERVAL
        seen = []
        for t, frame in _frames(cap, fps, lo, hi, BOARD_STEP):
            seen.append((t, _thumb_colour(frame).astype(np.float32)))
        first = next((t for t, th in seen if a - SCAN_INTERVAL <= t <= a and _blend(th, board, seen[0][1]) > BOARD_TRACE), a)
        last = next((t for t, th in reversed(seen) if b <= t <= b + SCAN_INTERVAL and _blend(th, board, seen[-1][1]) > BOARD_TRACE), b)
        spans.append((round(max(0.0, first - BOARD_PAD), 2), round(last + BOARD_PAD, 2)))
    cap.release()
    return spans


def _blend(thumb, board, scene):
    """Share of `board` in a cross-fade between it and `scene` (0-1)."""
    d = board - scene
    return float(((thumb - scene) * d).sum() / max((d * d).sum(), 1.0))


def analyze_phases(video_path, num_workers=0, scan=None, levels=None):
    """Detect the card viewing, the night phases and early role boards.

    Returns {"night_phases", "card_phases", "board_phases"}, each a list of
    {start, end}. num_workers: 0=auto, 1=sequential, N=use N workers for frame
    scanning. scan, levels: scan_video() and listen() output to reuse
    (development: re-running the rest without the minutes-long scan).
    """
    if levels is None:
        listener = ThreadPoolExecutor(1)
        listening = listener.submit(listen, video_path)
        listener.shutdown(wait=False)
    if scan is None:
        print("Scanning the video (light, motion, sidebar)...")
        scan = scan_video(video_path, num_workers)

    if len(scan.t) == 0:
        print("No frames scanned.")
        return {"night_phases": [], "card_phases": [], "board_phases": []}

    from analyze_cards import find_card_phases  # imports this module's scan helpers

    duration = scan.t[-1] + SCAN_INTERVAL
    evidence = _Evidence(video_path, scan)
    try:
        print("Looking for the card viewing (看牌)...")
        cards = find_card_phases(video_path, scan, evidence.sidebar_at)
        if cards:
            scan = _mute_cards(scan, cards)
        else:
            print("  No card viewing found")

        # Red light with the sidebar up is something red in a daytime close-up
        bursts = red_bursts(scan)
        if bursts and evidence.sidebar is not None:
            bursts = [b for b in bursts
                      if evidence.sidebar[(scan.t >= b.start) & (scan.t <= b.end)].mean() < 0.5]
        print(f"  Found {len(bursts)} burst(s) of red light")

        # The studio screen's pictures, at the changes of the light seen over
        # the table (the first night's comes with the cut from the card viewing)
        red = scan.red >= RED_THRESH
        screens = evidence.screens
        falls = [b.start for b in bursts if b.lit or any(0 <= b.start - e <= 6 for _, e in cards)]
        if screens.learn("night", falls, red):
            screens.learn("dawn", [b.end for b in bursts if b.dark], red)
        print(f"  Studio screen: {len(screens.night)} nightfall / {len(screens.dawn)} dawn picture(s)"
              if screens.known else "  Studio screen: no nightfall / dawn pictures in this broadcast")

        nights = [g for g in join_bursts(bursts, cards, evidence) if _is_night(g, evidence)]

        # Pin each boundary to the actual light transition, then add buffers
        phases = refine_boundaries(video_path, [(g[0].start, g[-1].end) for g in nights])
        phases = _reach_screens(phases, nights, evidence)
        phases = sorted(phases + unlit_nights(phases, scan, evidence))
        results = [{"start": round(max(0, s - ENTRY_BUFFER), 2), "end": round(min(duration - 1, e + EXIT_BUFFER), 2)}
                   for s, e in phases]
        results = _link_first_nights(results, cards, evidence, duration)
        if levels is None:
            levels = listening.result()
        results = _add_heard(results, heard_nights(results, cards, scan, evidence, levels))

        boards = []
        if results or cards:
            game_on = min([p["end"] for p in results] + [e for _, e in cards])
            boards = _board_spans(video_path, early_boards(scan.t, scan.thumbs, game_on, evidence.is_board))
    finally:
        evidence.close()

    out = {"night_phases": results,
           "card_phases": [{"start": round(s, 2), "end": round(e, 2)} for s, e in cards],
           "board_phases": [{"start": s, "end": e} for s, e in boards]}
    for key, what in (("card_phases", "card viewing(s)"), ("night_phases", "night phase(s)"),
                      ("board_phases", "early role board(s)")):
        if out[key] or key != "board_phases":
            print(f"Found {len(out[key])} {what}")
        for p in out[key]:
            print(f"  {_fmt(p['start'])} - {_fmt(p['end'])} ({p['end'] - p['start']:.0f}s)")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Detect night phases in werewolf video")
    parser.add_argument("video_path", help="Path to video file")
    parser.add_argument("--workers", type=int, default=0,
                        help="Number of parallel workers (0=auto, 1=sequential)")
    args = parser.parse_args()

    phases = analyze_phases(args.video_path, num_workers=args.workers)
    print(json.dumps(phases, indent=2, ensure_ascii=False))
