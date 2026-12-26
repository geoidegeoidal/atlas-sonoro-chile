"""Makes ../audio: for every bird in ../birds.js, the stretch of its recording that the atlas draws, cleaned and brought to one loudness.

Usage: python tools/clean.py [--cache folder] [bird name ...]

Why the site keeps these clips: a page can neither filter nor raise a sound that another site serves, so wind stayed in and quiet
recordings stayed quiet. A clip is the recording between `from` and `to`. Nothing in it is cut out or moved in time: the drawing was
measured on the recording and must still fit. Three things are done to it:
  1. what lies under the bird's own voice is removed (wind, traffic, a hand on the microphone);
  2. steady background is lowered, never removed, and less so where that would thin the song;
  3. the song, as the ear hears it inside the bird's voice, is brought to the loudness of all the others.
--cache keeps the recordings as iNaturalist serves them, so that the clips can be made again without fetching them again.
"""
import argparse
import concurrent.futures as cf
import json
import pathlib
import re
import subprocess
import urllib.request

import numpy as np

from build import LETTERS, LOWEST, OCTAVES
from song import FPS

HERE = pathlib.Path(__file__).parent
RATE, SIZE, HOP = 44100, 2048, 512
WINDOW = np.hanning(SIZE + 1)[:-1]
DEPTH = 12.0  # dB: how far steady background is lowered
TARGET = -20.0  # dB under full scale: where the louder notes of every song end
CEILING = 0.89  # no sample passes this
LEAD = 3  # seconds on each side that are cleaned with the clip, so that its edges are judged like its middle


def birds():
    """The birds as the page has them."""
    lines = (HERE.parent / "birds.js").read_text(encoding="utf8").splitlines()
    return [json.loads(line.rstrip(",")) for line in lines if line.startswith("{")]


def unpack(text):
    """The reverse of build.pack: [[frame, hz, loudness], ...]."""
    n, points, frame, i = len(LETTERS), [], 0, 0
    while i < len(text):
        if text[i] == "!":
            frame, i = frame + LETTERS.index(text[i + 1]), i + 2
            continue
        pitch = LETTERS.index(text[i]) * n + LETTERS.index(text[i + 1])
        points.append([frame, LOWEST * 2 ** (pitch / (n * n - 1) * OCTAVES), LETTERS.index(text[i + 2]) / (n - 1)])
        frame, i = frame + 1, i + 3
    return points


def voice(bird):
    """Between which pitches the bird sings, in Hz, leaving out the odd stray point."""
    hz = [hz for _, text in bird["song"] for _, hz, _ in unpack(text)]
    return float(np.percentile(hz, 3)), float(np.percentile(hz, 97))


def moments(bird):
    """When the bird sings, in seconds from the start of its clip: one moment for every point of the drawing."""
    return [at + frame / FPS for at, text in bird["song"] for frame, _, _ in unpack(text)]


def during(times, length):
    """Which slices of a sound `length` samples long tell of these moments, each with the slice before and after."""
    count = (length + SIZE) // HOP + 1
    at = np.round((np.asarray(times) * RATE + SIZE / 2) / HOP).astype(int)
    out = np.zeros(count, bool)
    for near in (-1, 0, 1):
        out[np.clip(at + near, 0, count - 1)] = True
    return out


def cutoff(lowest):
    """Under this nothing is the bird: well under its lowest note, and never so high that it could take a deep part of the voice."""
    return float(np.clip(0.6 * lowest, 120, 1200))


def spectra(samples):
    """The sound as overlapping slices, each as its spectrum."""
    slices = np.lib.stride_tricks.sliding_window_view(np.pad(samples, SIZE), SIZE)[::HOP]
    return np.fft.rfft(slices * WINDOW, axis=1)


def sound(slices, length):
    """The reverse of `spectra`."""
    out, weight = np.zeros(length + 2 * SIZE), np.zeros(length + 2 * SIZE)
    for i, piece in enumerate(np.fft.irfft(slices, SIZE, axis=1) * WINDOW):
        out[i * HOP:i * HOP + SIZE] += piece
        weight[i * HOP:i * HOP + SIZE] += WINDOW ** 2
    return (out / np.maximum(weight, 1e-9))[SIZE:SIZE + length]


def smooth(values, width, axis):
    """A running mean, `width` wide, along one direction."""
    edge = [(0, 0)] * values.ndim
    edge[axis] = (width // 2 + 1, width // 2)
    total = np.cumsum(np.pad(values, edge, mode="edge"), axis=axis)
    n = values.shape[axis]
    return (np.take(total, range(width, width + n), axis) - np.take(total, range(n), axis)) / width


def clean(samples, cut, depth=DEPTH):
    """The sound without what lies under `cut` Hz, and with its steady background `depth` dB lower. Nothing moves in time."""
    slices = spectra(samples)
    hz = np.fft.rfftfreq(SIZE, 1 / RATE)
    gain = 1 / np.sqrt(1 + (cut / np.maximum(hz, 1e-9)) ** 16)  # a steep slope under the cut: wind blows right under a low voice
    if depth > 0:
        power = np.abs(slices) ** 2
        # steady background: at each pitch, what is there in the quietest quarter of the time, turned into its mean
        still = np.percentile(power, 25, axis=0) / 0.2877
        # background is broad, a note held all the time is narrow: taking the middle of its neighbours leaves that note out
        still = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(still, 15, mode="edge"), 31), axis=1)
        heard = smooth(smooth(power, 5, 0), 3, 1)  # judged over a few slices and pitches, or what is left of the background warbles
        keep = np.clip(1 - 1.5 * still / np.maximum(heard, 1e-30), 10 ** (-depth / 20), 1)
        gain = gain * smooth(keep, 3, 0)
    return sound(slices * gain, len(samples))


def weight(hz):
    """How loud the ear takes each pitch (the A curve), as a gain."""
    f = np.square(np.maximum(hz, 1e-9))
    return 1.2589 * 12194 ** 2 * f ** 2 / ((f + 20.6 ** 2) * np.sqrt((f + 107.7 ** 2) * (f + 737.9 ** 2)) * (f + 12194 ** 2))


def singing(samples, band, drawn=None):
    """For every slice, how strong the bird's voice is to the ear, and whether the slice is song. `drawn` says which slices the drawing
    has points in. Without it, song is whatever comes within 10 dB of the loudest inside the voice, the odd knock left out."""
    hz = np.fft.rfftfreq(SIZE, 1 / RATE)
    heard = np.where((hz >= band[0]) & (hz <= band[1]), weight(hz), 0) ** 2
    power = (np.abs(spectra(samples)) ** 2 * heard).sum(axis=1) * 2 / (SIZE * (WINDOW ** 2).sum())
    return power, power > np.percentile(power, 99) / 10 if drawn is None else drawn


def loudness(samples, band, drawn=None):
    """How loud the song is to the ear, in dB under full scale: only inside the bird's voice and only while it sounds. It is the level
    of its louder notes, the one that a tenth of the song passes, so a knock or a gust on top of a few notes does not count."""
    power, song = singing(samples, band, drawn)
    return float(10 * np.log10(np.percentile(power[song], 90) + 1e-30))


def careful(samples, cut, band, drawn=None):
    """Cleans as deep as the song allows: if lowering the background would take 1.5 dB from the song, it is lowered less, or not at all."""
    before = loudness(samples, band, drawn)
    for depth in (DEPTH, DEPTH / 2, 0):
        out = clean(samples, cut, depth)
        if depth == 0 or loudness(out, band, drawn) > before - 1.5:
            return out, depth


def limit(samples, ceiling=CEILING):
    """Holds every sample under the ceiling by turning the sound down for a few thousandths of a second around what would pass it."""
    need = np.minimum(1, ceiling / np.maximum(np.abs(samples), 1e-12))
    if need.min() >= 1:
        return samples
    width = 2 * int(RATE * 0.004) + 1
    lowest = np.lib.stride_tricks.sliding_window_view(np.pad(need, width // 2, mode="edge"), width).min(axis=1)
    bell = np.hanning(width + 2)[1:-1]
    return samples * np.convolve(np.pad(lowest, width // 2, mode="edge"), bell / bell.sum(), "valid")


def lift(samples, band, drawn=None, target=TARGET):
    """By how much to multiply a sound so that its song gets the loudness every song gets, and how high the song's own peaks then stand.
    The bird's strongest notes are never turned down for it: a song too sharp for the ceiling ends a little quieter instead."""
    song = np.repeat(singing(samples, band, drawn)[1], HOP)[(SIZE + HOP) // 2:][:len(samples)]  # the samples in the middle of each slice of song
    own = float(np.percentile(np.abs(samples[song]), 99))  # the song's own peaks: what stands above them for less than a hundredth of it is a knock
    by = min(10 ** ((target - loudness(samples, band, drawn)) / 20), CEILING / max(1.5 * own, 1e-12))
    return by, own * by


def level(samples, band, drawn=None, target=TARGET):
    """The sound with its song at the loudness every song gets, and with nothing else standing far above the song."""
    by, own = lift(samples, band, drawn, target)
    return limit(samples * by, min(CEILING, 3 * own))  # a knock may be three times the song's own peaks, no more


def clip(bird, samples):
    """The clip of one bird out of its recording, and what was done to it."""
    start, end = round(bird["from"] * RATE), round(bird["to"] * RATE)
    if len(samples) < end - RATE // 4:  # a drawing ends with its recording or before; a recording that stops short was not read whole
        raise ValueError(f"{bird['name']}: read {len(samples) / RATE:.1f} s of a recording whose song runs to {bird['to']:.1f} s")
    first = max(0, start - LEAD * RATE)
    low, high = voice(bird)
    band = (0.8 * low, 1.25 * high)
    raw, times = samples[first:end + LEAD * RATE], np.array(moments(bird))
    part, depth = careful(raw, cutoff(low), band, during(times + (start - first) / RATE, len(raw)))
    part, raw = (np.pad(s[start - first:end - first], (0, max(0, end - first - len(s)))) for s in (part, raw))  # a drawing may pass the end by a hundredth of a second
    drawn = during(times, len(part))
    by = lift(part, band, drawn)[0]
    gain, short = 20 * np.log10(by), TARGET - loudness(part * by, band, drawn)
    out = level(part, band, drawn)
    sung = np.repeat(drawn, HOP)[(SIZE + HOP) // 2:][:len(out)]
    turned = np.abs(out[sung]) / np.maximum(np.abs(part[sung]) * by, 1e-12)
    fade = int(RATE * 0.02)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-5 * fade:] *= np.linspace(1, 0, 5 * fade)
    energy = lambda s: float((s ** 2).sum()) + 1e-30  # noqa: E731
    return out, {"cut": cutoff(low), "depth": depth, "gain": gain, "removed": 10 * np.log10(energy(raw) / energy(part)),
                 "held": 20 * np.log10(max(1.0, float(np.abs(part).max()) * 10 ** (gain / 20) / float(np.abs(out).max()))), "touched": 100 * float((turned < 0.89).mean()), "short": short}


def listen(source, seconds):
    """The first `seconds` of a recording, from an address or a file, as samples."""
    asked = ["ffmpeg", "-v", "error", "-i", str(source), "-t", str(seconds), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(asked, capture_output=True, timeout=300).stdout, np.float32).astype(float)


def fetched(bird, cache):
    """The recording as iNaturalist serves it, fetched once and kept in `cache`."""
    kind = re.fullmatch(r"[a-z0-9]{1,4}", bird["url"].split("?")[0].rsplit(".", 1)[-1].lower())
    path = cache / f"{bird['id']}.{kind[0] if kind else 'bin'}"
    if not path.exists():
        request = urllib.request.Request(bird["url"], headers={"User-Agent": "chile-sound-atlas"})
        with urllib.request.urlopen(request, timeout=300) as answer:
            data = answer.read()
        path.with_suffix(".part").write_bytes(data)
        path.with_suffix(".part").replace(path)  # whole or not at all
    return path


def write(samples, path):
    asked = ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(path)]
    subprocess.run(asked, input=samples.astype(np.float32).tobytes(), check=True, timeout=300)


def make(bird, folder, cache):
    out, done = clip(bird, listen(fetched(bird, cache) if cache else bird["url"], bird["to"] + LEAD + 1))
    write(out, folder / f"{bird['id']}.m4a")
    return {"name": bird["name"], **done}


def stale(folder, everyone):
    """The clips of birds that left the atlas. Only what this tool makes is ever cleared: a file named by a number and nothing else."""
    kept = {f"{b['id']}.m4a" for b in everyone}
    return sorted(p for p in folder.iterdir() if re.fullmatch(r"\d+\.m4a", p.name) and p.name not in kept)


def chosen(names, everyone):
    """The birds asked for by name, or all of them."""
    unknown = sorted(set(names) - {b["name"] for b in everyone})
    if unknown:
        raise SystemExit(f"No bird in the atlas is called {', '.join(unknown)}")
    return [b for b in everyone if not names or b["name"] in names]


def main():
    options = argparse.ArgumentParser(description="Makes the cleaned clips the atlas plays.")
    options.add_argument("names", nargs="*", help="only these birds (default: all)")
    options.add_argument("--cache", type=pathlib.Path, help="folder that keeps the recordings as fetched")
    given = options.parse_args()
    folder, everyone = HERE.parent / "audio", birds()
    folder.mkdir(exist_ok=True)
    if given.cache:
        given.cache.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(6) as pool:
        done = list(pool.map(lambda b: make(b, folder, given.cache), chosen(given.names, everyone)))
    for d in done:
        print(f"{d['name']:32} cut {d['cut']:5.0f} Hz  background -{d['depth']:2.0f} dB  removed {d['removed']:5.1f} dB  gain {d['gain']:+6.1f} dB  held {d['held']:4.1f} dB  song touched {d['touched']:5.2f} %  short {d['short']:4.1f} dB")
    if not given.names:
        for old in stale(folder, everyone):
            old.unlink()
    print(f"{len(done)} clips, {sum(p.stat().st_size for p in folder.glob('*.m4a')) / 1e6:.1f} MB in {folder}")
    return done


if __name__ == "__main__":
    main()
