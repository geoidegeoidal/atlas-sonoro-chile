"""Turns a bird recording into a line of measurements: 60 per second, one dominant tone each."""
import numpy as np

RATE, FPS, SIZE = 32000, 60, 1024
HZ = RATE / SIZE
CENTRE = SIZE / 2 / RATE  # a frame describes the middle of the sound it covers


def spectrogram(samples):
    hop = RATE / FPS
    count = max(0, int((len(samples) - SIZE) / hop))
    starts = (np.arange(count) * hop).astype(int)
    frames = samples[starts[:, None] + np.arange(SIZE)] * np.hanning(SIZE)
    return np.abs(np.fft.rfft(frames, axis=1)) ** 2 + 1e-12


def measure(samples, low, high):
    """Per frame: dominant frequency (Hz), its height over the background (dB), and purity (0..1)."""
    power = spectrogram(samples)
    a, b = int(low / HZ), int(high / HZ) + 1
    band = power[:, a:b]
    background = np.percentile(band, 30, axis=0)
    lifted = band / background
    peak = np.argmax(band * (lifted > 6), axis=1)
    rows = np.arange(len(band))
    snr = 10 * np.log10(lifted[rows, peak])
    padded = np.pad(band, ((0, 0), (3, 3)))
    purity = sum(padded[rows, peak + k] for k in range(1, 6)) / band.sum(axis=1)
    logs = np.log(np.pad(power, ((0, 0), (1, 1)), mode="edge"))
    at = peak + a + 1
    left, mid, right = logs[rows, at - 1], logs[rows, at], logs[rows, at + 1]
    bend = left - 2 * mid + right
    shift = np.where(bend < 0, np.clip(0.5 * (left - right) / np.where(bend == 0, -1, bend), -0.5, 0.5), 0)
    level = 10 * np.log10(band[rows, peak])
    return (peak + a + shift) * HZ, snr, purity, level


def sounding(freq, snr, purity, threshold=12.0):
    """Frames that belong to the song: clear of the background, tonal, and not isolated blips."""
    on = (snr > threshold) & (purity > 0.35)
    neighbours = np.convolve(on, np.ones(5), "same")
    return on & (neighbours >= 3)


def best_window(on, snr, seconds):
    """Start frame of the stretch with the most clear song."""
    width = int(seconds * FPS)
    if len(on) <= width:
        return 0
    worth = np.concatenate([[0], np.cumsum(on * np.clip(snr, 0, 40))])
    start = int(np.argmax(worth[width:] - worth[:-width]))
    return max(0, start)


def score(on, snr, purity):
    if on.sum() < 40:
        return 0.0
    share = min(on.mean() / 0.3, 1.0)
    return float(np.median(snr[on]) * np.median(purity[on]) * (0.5 + 0.5 * share))


def phrases(on, breath=0.45, longest=5.5, shortest=3):
    """(start, end) frames of each phrase: song between silences, never much longer than `longest`."""
    frames = np.flatnonzero(on)
    if not len(frames):
        return []
    cuts = np.flatnonzero(np.diff(frames) > breath * FPS)
    groups = np.split(frames, cuts + 1)
    done = []
    while groups:
        group = groups.pop(0)
        gaps = np.diff(group)
        if (group[-1] - group[0]) > longest * FPS and gaps.max(initial=0) > 1:
            cut = int(np.argmax(gaps)) + 1
            groups[:0] = [group[:cut], group[cut:]]
        elif len(group) >= shortest:
            done.append((int(group[0]), int(group[-1]) + 1))
    return done


def foreground(on, level, depth):
    """Keeps only what sounds within `depth` dB of the loudest song: the bird the microphone was aimed at."""
    if not on.any():
        return on
    near = on & (level > np.percentile(level[on], 98) - depth)
    return near & (np.convolve(near, np.ones(5), "same") >= 3)


def spread(core, may):
    """Grows each run of `core` into the touching frames where `may` holds: attacks and soft tails."""
    out = core.copy()
    for order in (range(1, len(out)), range(len(out) - 2, -1, -1)):
        step = 1 if order.step > 0 else -1
        for i in order:
            out[i] |= may[i] and out[i - step]
    return out


def smooth(values, width):
    kernel = np.ones(width) / width
    padded = np.pad(values, width // 2, mode="edge")
    return np.convolve(padded, kernel, "valid")


def trace(samples, low, high, depth=30):
    """The whole song as one line: (Hz, is it sounding, dB) per frame.

    Tonal, sliding and rough sounds all count. Sound spread evenly over the band is noise, and what lies `depth` dB
    under the loudest song is a farther bird: both are left out.
    """
    freq, snr, purity, level = measure(samples, low, high)
    first = int(low / HZ)
    power = spectrogram(samples)[:, first:int(high / HZ) + 1]
    count, bins = power.shape
    total = 10 * np.log10(power.mean(axis=1))
    rise = total - np.percentile(total, 20)

    # how evenly the sound fills the band: 1 is pure noise, near 0 is a voice
    lifted = power / np.percentile(power, 30, axis=0)
    calm = np.stack([smooth(column, 3) for column in lifted.T], axis=1)
    calm = np.stack([smooth(row, 5) for row in calm])
    even = np.exp(np.log(calm).mean(axis=1)) / calm.mean(axis=1)

    # the lobe around the peak: wide enough for a note that slides within one frame
    peak = np.clip(np.round(freq / HZ).astype(int) - first, 0, bins - 1)
    reach = 12
    padded = np.pad(power, ((0, 0), (reach, reach)))
    lobe = padded[np.arange(count)[:, None], peak[:, None] + np.arange(2 * reach + 1)]
    where = (peak[:, None] + np.arange(-reach, reach + 1) + first) * HZ
    share = lobe.sum(axis=1) / power.sum(axis=1)
    slide = (lobe * where).sum(axis=1) / lobe.sum(axis=1)

    clear = (purity > .3) & (even < .6)
    voice = clear | (even < .5)
    core = (snr > 11) & voice & (clear | (rise > 4))
    core &= np.convolve(core, np.ones(3), "same") >= 2
    if core.any():
        core &= level > np.percentile(level[core], 97) - depth
    on = spread(core, (snr > 8) & voice)
    frames = np.flatnonzero(on)
    for a, b in zip(frames[:-1], frames[1:]):  # a hole of a frame or two is not a silence
        if 1 < b - a <= 3:
            on[a:b] = True

    hz = (np.arange(bins) + first) * HZ
    above = np.maximum(power - np.percentile(power, 50, axis=0), 0) + 1e-15
    middle = np.exp(smooth(np.log((above * hz).sum(axis=1) / above.sum(axis=1)), 5))
    return np.where(purity > .3, freq, np.where(share > .45, slide, middle)), on, level
