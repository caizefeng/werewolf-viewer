"""Nights one can hear.

By day the players talk. At night their microphones are closed and the
commentators do, over music. The nights and days a broadcast is already known
to have teach a small classifier that difference, and it then tells every
second of the video, whatever the cameras show (S23E28 G3's last night runs
behind a split screen, without red light or studio screen). It hears the
commentators, not the night itself: before the game and in a break it is they
who talk, too, so the picture has the last word (analyze_night.heard_nights).

ffmpeg decodes the sound (OpenCV can't everywhere). Without it, or without a
sound track, there is no such evidence.
"""

import os
import subprocess

import numpy as np

RATE = 8000    # Hz, mono
WINDOW = 512   # samples per spectrum (64 ms)
HOP = 200      # samples between two spectra (25 ms)
# Edges of the 20 bands, as rows of the spectrum (15.6 Hz each): 94 Hz to
# 3.9 kHz, equal steps in pitch
BANDS = (6, 7, 8, 9, 11, 12, 14, 17, 20, 24, 29, 35, 43, 53, 66, 81, 101, 126, 157, 197, 249)
PER_SECOND = RATE // HOP
LISTEN = 4     # s of sound behind each second's verdict
STEADY = 9     # s; a verdict is the median of this many
RIDGE = 0.02   # keeps the classifier from learning single voices by heart
FOLDS = 5      # it is tried on minutes it has not heard, in this many rounds
# ... and has to get this share of the nights and of the days right, or the
# sound is no evidence in this broadcast (61 games: 90-100% and 96-100%)
MIN_RIGHT = 0.7
MIN_LABELLED = 60  # s each of night and of day to learn from


def listen(video_path):
    """Loudness (log) of each band, PER_SECOND times a second: an array
    (n, bands), or None without ffmpeg or a sound track."""
    try:
        ffmpeg = subprocess.Popen(
            ["ffmpeg", "-nostdin", "-v", "quiet", "-i", os.path.abspath(video_path), "-map", "0:a:0",
             "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], stdout=subprocess.PIPE)
    except OSError:
        return None
    levels = []
    with ffmpeg:
        rest = np.empty(0, np.int16)
        while chunk := ffmpeg.stdout.read(2 * RATE * 60):
            rest = np.concatenate([rest, np.frombuffer(chunk[:len(chunk) // 2 * 2], np.int16)])
            if len(rest) >= WINDOW:
                levels.append(_levels(rest))
                rest = rest[len(levels[-1]) * HOP:]
    return np.concatenate(levels) if sum(map(len, levels)) > LISTEN * PER_SECOND else None


def _levels(samples):
    frames = np.lib.stride_tricks.sliding_window_view(samples, WINDOW)[::HOP]
    spectrum = np.log1p(np.abs(np.fft.rfft(frames * np.hanning(WINDOW).astype(np.float32), axis=1)))
    return np.stack([spectrum[:, a:b].mean(axis=1) for a, b in zip(BANDS[:-1], BANDS[1:])], axis=1).astype(np.float32)


def features(levels):
    """What each second sounds like: (times, features). The mean, the spread
    and the quiet moments of every band over LISTEN seconds: speech comes and
    goes, music stays."""
    windows = np.lib.stride_tricks.sliding_window_view(levels, LISTEN * PER_SECOND, axis=0)[::PER_SECOND]
    parts = [np.concatenate([w.mean(axis=2), w.std(axis=2), np.percentile(w, 10, axis=2)], axis=1)
             for w in np.array_split(windows, max(1, len(windows) // 500))]
    return np.arange(len(windows)) + LISTEN / 2, np.concatenate(parts)


def _classifier(x, night):
    """Linear least squares, nights and days weighing the same."""
    mean, spread = x.mean(axis=0), x.std(axis=0) + 1e-6

    def scaled(x):
        return np.column_stack([(x - mean) / spread, np.ones(len(x))])

    a = scaled(x)
    weighted = a.T * np.where(night, 0.5 / night.sum(), 0.5 / (~night).sum())
    coef = np.linalg.solve(weighted @ a + RIDGE * np.eye(a.shape[1]), weighted @ np.where(night, 1.0, -1.0))
    return lambda x: scaled(x) @ coef


def _steady(score):
    padded = np.pad(score, STEADY // 2, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(padded, STEADY), axis=1)


def commentary(t, x, night, day):
    """Does each second (t, x from features()) sound like the nights rather
    than the days? night, day: bool arrays, the seconds known to be either.
    Returns a bool array, or None when the two can't be told apart."""
    known = night | day
    if night.sum() < MIN_LABELLED or day.sum() < MIN_LABELLED:
        return None
    # Tried on minutes it has not heard first
    fold, right = (t // 60).astype(int) % FOLDS, np.zeros(len(t), bool)
    for k in range(FOLDS):
        learn, test = known & (fold != k), fold == k
        if not (night & learn).any() or not (day & learn).any():
            return None
        right[test] = (_classifier(x[learn], night[learn])(x[test]) > 0) == night[test]
    print(f"  Sound: tells {right[night].mean():.0%} of the known nights and {right[day].mean():.0%} of the days")
    if min(right[night].mean(), right[day].mean()) < MIN_RIGHT:
        return None
    return _steady(_classifier(x[known], night[known])(x)) > 0
