import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import song  # noqa: E402

RNG = np.random.default_rng(1)


def recording(seconds=6):
    return RNG.normal(0, 0.002, song.RATE * seconds)


def whistle(samples, start, length, f0, f1, level=0.3):
    n = int(length * song.RATE)
    freq = np.linspace(f0, f1, n)
    i = int(start * song.RATE)
    samples[i:i + n] += level * np.sin(2 * np.pi * np.cumsum(freq) / song.RATE) * np.hanning(n)


class Song(unittest.TestCase):
    def test_follows_a_rising_whistle_in_time_and_pitch(self):
        s = recording()
        whistle(s, 2, 1, 2000, 4000)
        freq, snr, purity, _ = song.measure(s, 500, 9000)
        on = song.sounding(freq, snr, purity)
        frames = np.flatnonzero(on)
        self.assertGreater(len(frames), 40)
        self.assertGreater(frames[0] / song.FPS, 1.9)
        self.assertLess(frames[-1] / song.FPS, 3.05)
        self.assertAlmostEqual(freq[int(2.5 * song.FPS) - 1], 3000, delta=80)
        self.assertTrue(np.all(np.diff(freq[frames][8:-8]) > -5))

    def test_background_noise_is_not_a_song(self):
        freq, snr, purity, _ = song.measure(recording(), 500, 9000)
        self.assertLess(song.sounding(freq, snr, purity).mean(), 0.01)

    def test_ignores_sounds_outside_the_birds_range(self):
        s = recording()
        whistle(s, 1, 2, 300, 320)
        freq, snr, purity, _ = song.measure(s, 1500, 9000)
        self.assertLess(song.sounding(freq, snr, purity).mean(), 0.02)

    def test_best_window_lands_on_the_song(self):
        s = recording(20)
        whistle(s, 14, 1, 2500, 3000)
        freq, snr, purity, _ = song.measure(s, 500, 9000)
        start = song.best_window(song.sounding(freq, snr, purity), snr, 5) / song.FPS
        self.assertTrue(start <= 14.1 and start + 5 >= 14.9, start)

    def test_phrases_split_at_silences_and_drop_crumbs(self):
        on = np.zeros(600, bool)
        on[10:40] = on[50:80] = True   # a 10-frame breath stays inside the phrase
        on[200:260] = True
        on[400:402] = True             # a click, not a sound
        self.assertEqual(song.phrases(on), [(10, 80), (200, 260)])

    def test_endless_song_is_split_at_its_longest_breath(self):
        on = np.ones(600, bool)
        on[290:300] = False
        on[100:103] = False
        self.assertEqual(song.phrases(on), [(0, 290), (300, 600)])

    def test_foreground_leaves_out_a_faint_second_bird(self):
        s = recording(8)
        whistle(s, 1, 1, 2500, 3000, level=0.5)
        whistle(s, 5, 1, 2500, 3000, level=0.02)
        freq, snr, purity, level = song.measure(s, 500, 9000)
        heard = song.foreground(song.sounding(freq, snr, purity), level, 22) / 1.0
        self.assertGreater(heard[60:120].sum(), 30)
        self.assertEqual(heard[240:].sum(), 0)

    def drawn(self, samples, low=500, high=9000, depth=30):
        freq, on, _ = song.trace(samples, low, high, depth)
        return freq, on, np.arange(len(on)) / song.FPS + song.CENTRE

    def test_a_chip_shorter_than_a_tenth_of_a_second_is_drawn(self):
        s = recording()
        whistle(s, 2, .06, 3000, 3200)
        _, on, t = self.drawn(s)
        self.assertGreaterEqual(on.sum(), 3)
        self.assertEqual(len(song.phrases(on)), 1)
        self.assertAlmostEqual(t[on].mean(), 2.03, delta=.012)

    def test_a_rough_call_without_a_clear_tone_is_drawn_whole(self):
        s = recording()
        n = int(.6 * song.RATE)
        rasp = np.fft.irfft(np.fft.rfft(RNG.normal(0, 1, n)) * ((f := np.fft.rfftfreq(n, 1 / song.RATE)) > 1500) * (f < 4000), n)
        s[2 * song.RATE:2 * song.RATE + n] += rasp * .15
        freq, on, t = self.drawn(s)
        inside = (t > 2.05) & (t < 2.55)
        self.assertGreater(on[inside].mean(), .95)
        self.assertLess(np.abs(np.diff(np.log2(freq[inside]))).mean(), .12)  # one line, not a scribble

    def test_the_soft_tail_of_a_note_is_drawn(self):
        s = recording()
        n = song.RATE
        s[2 * n:3 * n] += .3 * np.sin(2 * np.pi * 3000 * np.arange(n) / n) * np.exp(-np.arange(n) / n * 4)
        _, on, t = self.drawn(s)
        self.assertGreater(on[(t > 2.02) & (t < 2.7)].mean(), .97)

    def test_a_gust_of_noise_across_the_band_is_not_drawn(self):
        s = recording()
        s[2 * song.RATE:4 * song.RATE] *= 12  # wind, or a recorder turning its gain up
        whistle(s, 5, .5, 3000, 3500)
        _, on, t = self.drawn(s)
        self.assertLess(on[(t > 2.1) & (t < 3.9)].mean(), .03)
        self.assertGreater(on[(t > 5.05) & (t < 5.45)].mean(), .95)

    def test_a_fast_falling_whistle_keeps_its_slope(self):
        s = recording()
        whistle(s, 2, .12, 6000, 2500)
        freq, on, t = self.drawn(s)
        inside = on & (t > 2.02) & (t < 2.1)
        self.assertGreaterEqual(inside.sum(), 4)
        expected = 6000 - (t[inside] - 2) / .12 * 3500
        self.assertLess(np.abs(freq[inside] - expected).max(), 450)

    def test_silence_and_noise_stay_empty(self):
        self.assertLess(self.drawn(recording())[1].mean(), .01)


if __name__ == "__main__":
    unittest.main()
