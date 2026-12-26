import concurrent.futures as cf
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import build  # noqa: E402
import clean  # noqa: E402

RNG = np.random.default_rng(3)
T = np.arange(clean.RATE * 4) / clean.RATE
VOICE = (2000, 4000)


def tone(hz, amp=0.1):
    return amp * np.sin(2 * np.pi * hz * T)


def notes(hz, amp=0.1, every=0.5, long=0.2):
    """A song of short notes with soft edges, and where it sounds."""
    phase = T % every
    shape = np.clip(np.minimum(phase, long - phase) / 0.01, 0, 1)
    return tone(hz, amp) * shape, shape > 0


def power(samples, low, high):
    spectrum = np.abs(np.fft.rfft(samples)) ** 2
    hz = np.fft.rfftfreq(len(samples), 1 / clean.RATE)
    return spectrum[(hz >= low) & (hz <= high)].sum()


def db(after, before):
    return 10 * np.log10(after / before)


class Clean(unittest.TestCase):
    def test_what_lies_under_the_voice_is_removed_and_the_song_is_kept(self):
        song, wind = tone(3000), tone(70, 1.0) + tone(200, 0.5)
        out = clean.clean(song + wind, clean.cutoff(3000))
        self.assertLess(db(power(out, 0, 400), power(wind, 0, 400)), -40)
        self.assertAlmostEqual(db(power(out, 2500, 3500), power(song, 2500, 3500)), 0, delta=1)

    def test_wind_just_under_a_low_voice_goes_and_the_voice_stays(self):
        """An owl sings where the wind blows: the slope under its voice has to be steep."""
        hoot, wind = tone(420, 0.05), tone(150, 1.0)
        out = clean.clean(hoot + wind, clean.cutoff(420))
        self.assertLess(db(power(out, 100, 200), power(wind, 100, 200)), -30)
        self.assertAlmostEqual(db(power(out, 380, 460), power(hoot, 380, 460)), 0, delta=0.5)

    def test_steady_background_is_lowered_but_never_removed(self):
        song, on = notes(4000)
        hiss = RNG.normal(0, 0.01, len(T))
        out = clean.clean(song + hiss, 1200)
        quiet = ~np.convolve(on, np.ones(4096), "same").astype(bool)  # well away from any note
        drop = db((out[quiet] ** 2).mean(), (hiss[quiet] ** 2).mean())
        self.assertLess(drop, -6)
        self.assertGreater(drop, -clean.DEPTH - 3)
        self.assertAlmostEqual(db(power(out * on, 3500, 4500), power(song * on, 3500, 4500)), 0, delta=1.5)

    def test_a_note_held_all_the_time_is_not_taken_for_background(self):
        song = tone(2000, 0.05)
        out = clean.clean(song + RNG.normal(0, 0.01, len(T)), 600)
        self.assertAlmostEqual(db(power(out, 1900, 2100), power(song, 1900, 2100)), 0, delta=1)

    def test_nothing_moves_in_time(self):
        sound = RNG.normal(0, 0.003, len(T))
        at = 2 * clean.RATE + 137
        sound[at:at + 200] += 0.5 * np.sin(2 * np.pi * 5000 * np.arange(200) / clean.RATE)
        out = clean.clean(sound, 1200)
        self.assertEqual(len(out), len(sound))
        near = slice(at - 500, at + 700)
        self.assertEqual(int(np.argmax(np.correlate(out[near], sound[near], "full"))) - 1199, 0)

    def test_a_song_that_cleaning_would_thin_is_cleaned_less(self):
        """A voice that fills its band without a pause looks like background: the song matters more than the silence around it."""
        spectrum = np.fft.rfft(RNG.normal(0, 0.1, len(T)))
        hz = np.fft.rfftfreq(len(T), 1 / clean.RATE)
        rasp = np.fft.irfft(spectrum * ((hz > 3000) & (hz < 5000)), len(T))
        out, depth = clean.careful(rasp, 1200, (3000, 5000))
        self.assertEqual(depth, 0)
        self.assertAlmostEqual(db(power(out, 3000, 5000), power(rasp, 3000, 5000)), 0, delta=1)
        song, _ = notes(4000)
        self.assertEqual(clean.careful(song + RNG.normal(0, 0.01, len(T)), 1200, (3500, 4500))[1], clean.DEPTH)


class Level(unittest.TestCase):
    def test_every_song_ends_at_the_same_loudness(self):
        for amp in (0.002, 0.05, 0.6):
            out = clean.level(notes(3000, amp)[0], VOICE)
            self.assertAlmostEqual(clean.loudness(out, VOICE), clean.TARGET, delta=0.5)
            self.assertLessEqual(np.abs(out).max(), clean.CEILING + 1e-9)

    def test_a_knock_far_above_the_song_is_brought_near_it(self):
        """A hand on the microphone can be a hundred times stronger than a faint song. Once the song is raised, it must not be."""
        song, on = notes(3000, 0.005)
        drawn = clean.during(T[on][::200], len(T))
        alone = clean.level(song, VOICE, drawn)
        for at, where in ((15000, "between two notes"), (30000, "on top of a note")):
            knock = np.zeros(len(T))
            knock[at:at + 200] = RNG.normal(0, 0.5, 200)
            out = clean.level(song + knock, VOICE, drawn)
            self.assertLessEqual(np.abs(out[at - 1000:at + 1200]).max(), 3.05 * np.abs(alone).max(), where)
            self.assertAlmostEqual(clean.loudness(out, VOICE, drawn), clean.TARGET, delta=0.5, msg=where)
            far = slice(2 * clean.RATE, 3 * clean.RATE)
            np.testing.assert_allclose(out[far], alone[far], rtol=0.02, atol=1e-6)

    def test_the_loud_notes_of_a_song_are_its_own_and_stay(self):
        """A song of faint notes with a few strong ones: the strong ones are the bird, not knocks."""
        faint, on = notes(3000, 0.01)
        strong = notes(3000, 0.2, every=2.0)[0]  # one note in four, twenty times stronger
        song = np.where(np.abs(strong) > 0, strong, faint)
        drawn = clean.during(T[on][::200], len(T))
        out = clean.level(song, VOICE, drawn)
        np.testing.assert_allclose(out / np.abs(out).max(), song / np.abs(song).max(), atol=1e-6)
        self.assertAlmostEqual(clean.loudness(out, VOICE, drawn), clean.TARGET, delta=0.5)

    def test_a_song_too_sharp_for_the_ceiling_ends_quieter_and_whole(self):
        """One short cry fifty times stronger than the rest: raising the rest all the way would crush the cry."""
        faint, on = notes(3000, 0.01)
        cry = notes(3000, 0.5, every=4.0, long=0.05)[0]
        song = np.where(np.abs(cry) > 0, cry, faint)
        drawn = clean.during(T[on][::200], len(T))
        out = clean.level(song, VOICE, drawn)
        np.testing.assert_allclose(out / np.abs(out).max(), song / np.abs(song).max(), atol=1e-6)
        self.assertLessEqual(np.abs(out).max(), clean.CEILING)
        self.assertLess(clean.loudness(out, VOICE, drawn), clean.TARGET - 5)

    def test_loudness_is_that_of_the_song_as_drawn_not_of_what_is_louder_beside_it(self):
        """Another bird calling in the same voice, between the notes, must not decide how loud this one ends."""
        song, on = notes(3000, 0.01, every=1.0)
        other = tone(3200, 0.3) * ((T > 1.4) & (T < 1.9))
        drawn = clean.during(T[on][::200], len(T))
        self.assertAlmostEqual(clean.loudness(song + other, VOICE, drawn), clean.loudness(song, VOICE), delta=0.5)
        self.assertGreater(clean.loudness(song + other, VOICE), clean.loudness(song, VOICE) + 20)

    def test_loudness_hears_only_the_voice(self):
        song = notes(3000, 0.05)[0]
        self.assertAlmostEqual(clean.loudness(song + tone(9000, 0.5), VOICE), clean.loudness(song, VOICE), delta=0.5)

    def test_silence_between_calls_does_not_count(self):
        often, seldom = notes(3000, 0.05)[0], notes(3000, 0.05, every=3.9)[0]
        self.assertAlmostEqual(clean.loudness(seldom, VOICE), clean.loudness(often, VOICE), delta=1)

    def test_a_low_voice_is_raised_more_than_a_high_one_of_the_same_strength(self):
        """The ear hears a low note as quieter, so an owl needs more than a finch."""
        self.assertLess(clean.loudness(tone(300), (200, 500)), clean.loudness(tone(3000), VOICE) - 5)

    def test_a_knock_does_not_pass_the_ceiling_and_the_rest_is_left_alone(self):
        sound = tone(3000, 0.2)
        sound[clean.RATE] = 3.0
        out = clean.limit(sound)
        self.assertLessEqual(np.abs(out).max(), clean.CEILING + 1e-9)
        np.testing.assert_allclose(out[: clean.RATE // 2], sound[: clean.RATE // 2])


class Data(unittest.TestCase):
    def test_the_cut_stays_under_the_voice_and_within_bounds(self):
        self.assertEqual([clean.cutoff(hz) for hz in (4000, 1000, 150)], [1200, 600, 120])

    def test_song_text_is_read_as_the_page_reads_it(self):
        points = [[0, 250, 0.02], [1, 1000, 0.5], [2, 4000, 1.0], [9, 11000, 0.25], [300, 880, 0.75]]
        read = clean.unpack(build.pack(points))
        self.assertEqual([p[0] for p in read], [p[0] for p in points])
        for (_, hz, amp), (_, wanted, loud) in zip(read, points):
            self.assertAlmostEqual(hz / wanted, 1, delta=0.01)
            self.assertAlmostEqual(amp, loud, delta=0.01)

    def test_the_moments_a_bird_sings_are_read_from_its_song(self):
        loica = next(b for b in clean.birds() if b["name"] == "Loica")
        times = clean.moments(loica)
        self.assertTrue(0 <= min(times) and max(times) <= loica["to"] - loica["from"])
        self.assertAlmostEqual(min(times), loica["song"][0][0], delta=0.001)
        drawn = clean.during([1.0], clean.RATE * 2)
        self.assertEqual(len(drawn), len(clean.spectra(np.zeros(clean.RATE * 2))))
        middle = (np.flatnonzero(drawn) * clean.HOP - clean.SIZE / 2) / clean.RATE  # each slice tells of the sound around this moment
        self.assertTrue(np.all(np.abs(middle - 1.0) < 0.03) and len(middle) == 3)

    def test_the_voice_of_a_bird_is_read_from_its_song(self):
        birds = {b["name"]: b for b in clean.birds()}
        self.assertEqual(len(birds), 110)
        low, high = clean.voice(birds["Loica"])
        self.assertAlmostEqual(low / 2631, 1, delta=0.03)
        self.assertAlmostEqual(high / 6737, 1, delta=0.03)
        self.assertTrue(350 < clean.voice(birds["Tucúquere"])[0] < 450)


class Tool(unittest.TestCase):
    def test_a_recording_cut_short_is_refused_not_filled_with_silence(self):
        loica = next(b for b in clean.birds() if b["name"] == "Loica")
        with self.assertRaises(ValueError):
            clean.clip(loica, RNG.normal(0, 0.01, 2 * clean.RATE))

    def test_only_its_own_clips_of_birds_that_left_are_cleared(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("111.m4a", "222.m4a", "my song.m4a", "notes.txt"):
                (pathlib.Path(folder) / name).write_text("x")
            self.assertEqual([p.name for p in clean.stale(pathlib.Path(folder), [{"id": 111}])], ["222.m4a"])

    def test_a_name_that_is_no_bird_is_an_error(self):
        everyone = clean.birds()
        self.assertEqual([b["name"] for b in clean.chosen(["Loica"], everyone)], ["Loica"])
        self.assertEqual(len(clean.chosen([], everyone)), 110)
        with self.assertRaises(SystemExit):
            clean.chosen(["Loica", "Lioca"], everyone)


class Clips(unittest.TestCase):
    """The clips themselves, as made by `python tools/clean.py`."""
    folder = pathlib.Path(__file__).parents[1] / "audio"

    def test_every_bird_has_its_clip_and_nothing_else_is_there(self):
        self.assertEqual({p.name for p in self.folder.iterdir()}, {f"{b['id']}.m4a" for b in clean.birds()})
        self.assertLess(sum(p.stat().st_size for p in self.folder.iterdir()), 30e6)

    def test_every_clip_lasts_as_long_as_its_drawing(self):
        def seconds(bird):
            asked = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(self.folder / f"{bird['id']}.m4a")]
            return float(subprocess.run(asked, capture_output=True, text=True).stdout or 0) - (bird["to"] - bird["from"])
        with cf.ThreadPoolExecutor(8) as pool:
            off = dict(zip((b["name"] for b in clean.birds()), pool.map(seconds, clean.birds())))
        self.assertEqual({name: round(gap, 3) for name, gap in off.items() if abs(gap) > 0.05}, {})


if __name__ == "__main__":
    unittest.main()
