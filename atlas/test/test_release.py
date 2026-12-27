import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import release  # noqa: E402


class Release(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.out = pathlib.Path(self.folder.name) / "site"

    def page(self, address=None):
        release.build(self.out, address)
        return (self.out / "index.html").read_text(encoding="utf8")

    def test_holds_only_what_the_site_needs(self):
        self.page()
        self.assertEqual({p.name for p in self.out.iterdir()}, {"index.html", "atlas.css", "atlas.js", "birds.js", "core.js", "draw.js", "shape.js", "words.js", "preview.jpg", "favicon.svg", "favicon.png", "apple-touch-icon.png", "audio"})
        clips = {p.name for p in (self.out / "audio").iterdir()}
        self.assertEqual(clips, {p.name for p in (release.HERE / "audio").glob("*.m4a")})
        self.assertEqual(len(clips), 110)

    def test_every_local_file_it_names_exists_and_paths_are_relative(self):
        html = self.page()
        local = [u for u in re.findall(r'(?:src|href)="([^"]+)"', html) if not u.startswith(("http", "data:", "#"))]  # "#index" is a place in the page, not a file
        self.assertEqual(len(local), 10)
        for name in local:
            self.assertFalse(name.startswith("/"), name)
            self.assertRegex(name, r"\?v=[0-9a-f]{8}$")
            self.assertTrue((self.out / name.split("?")[0]).is_file(), name)

    def test_the_policy_lets_in_what_the_site_uses_and_no_more(self):
        policy = dict(part.split(" ", 1) for part in re.search(r'Content-Security-Policy" content="([^"]+)"', self.page()).group(1).split("; "))
        data = (self.out / "birds.js").read_text(encoding="utf8")
        hosts = set(re.findall(r'"photo":\{"url":"(https://[^/]+)', data))
        self.assertTrue(hosts)
        for host in hosts:
            self.assertIn(host, policy["img-src"])
        self.assertEqual(policy["media-src"], "'self'", "the songs are the site's own clips")
        self.assertEqual(policy["script-src"], "'self'")

    def test_the_page_names_an_icon_for_every_kind_of_browser(self):
        html = self.page()
        for wanted in (r'rel="icon" href="favicon\.svg\?v=', r'rel="icon" href="favicon\.png\?v=', r'rel="apple-touch-icon" href="apple-touch-icon\.png\?v='):
            self.assertRegex(html, wanted)
        self.assertNotIn('rel="icon" href="data:', html)
        self.assertEqual((self.out / "favicon.png").read_bytes()[:4], b"\x89PNG")

    def test_the_icons_have_the_sizes_the_page_promises(self):
        self.page()
        for name, side in (("favicon.png", 48), ("apple-touch-icon.png", 180)):
            head = (self.out / name).read_bytes()[:24]
            self.assertEqual((int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")), (side, side), name)

    def test_the_page_says_who_created_it_and_where_to_find_them(self):
        html = self.page()
        self.assertIn('<meta name="author" content="Jorge Ulloa Roa">', html)
        self.assertIn('<link rel="author" href="https://julloa.space/">', html)

    def test_the_page_carries_the_name_of_the_atlas_in_both_languages(self):
        self.assertIn("<title>Chincol. Sound atlas of the birds of Chile</title>", (release.HERE / "index.html").read_text(encoding="utf8"))
        html = self.page()
        self.assertIn("<title>Chincol. Atlas sonoro de las aves de Chile</title>", html)
        self.assertIn('<meta property="og:title" content="Chincol. Atlas sonoro de las aves de Chile">', html)
        self.assertIn('<meta property="og:site_name" content="Chincol">', html)
        for old_name in ("Atlas sonoro de Chile", "Sound atlas of Chile"):
            self.assertNotIn(old_name, html)

    def test_what_the_facts_button_unfolds_is_one_box_and_the_button_stays_outside_it(self):
        """On a short screen that box scrolls. The name and the button that closes it never do: the button was once pushed out of sight."""
        box = re.search(r'<div id="rest">(.*?)</div>\n', (release.HERE / "index.html").read_text(encoding="utf8"), re.S).group(1)
        self.assertIn('id="note"', box)
        self.assertIn('id="data"', box)
        self.assertNotIn('id="more"', box)
        self.assertNotIn('id="name"', box)
        css = (release.HERE / "atlas.css").read_text(encoding="utf8")
        self.assertRegex(css, r"#rest \{[^}]*overflow: auto")
        self.assertNotRegex(css, r"\.facts #third \{[^}]*overflow")  # the caption itself never scrolls its name away

    def test_share_picture_needs_the_public_address(self):
        self.assertNotIn("og:image", self.page())
        self.assertIn('property="og:image" content="https://example.org/atlas/preview.jpg"', self.page("https://example.org/atlas"))

    def test_refuses_to_replace_a_folder_it_did_not_make(self):
        self.out.mkdir()
        (self.out / "mine.txt").write_text("keep")
        with self.assertRaises(SystemExit):
            release.build(self.out)
        self.assertTrue((self.out / "mine.txt").exists())

    def test_refuses_a_folder_of_clips_that_holds_something_else(self):
        for mine in ("mine.txt", "my song.m4a"):  # a clip of this tool is a number and nothing else
            with self.subTest(mine):
                (self.out / "audio").mkdir(parents=True, exist_ok=True)
                (self.out / "audio" / mine).write_text("keep")
                with self.assertRaises(SystemExit):
                    release.build(self.out)
                self.assertEqual((self.out / "audio" / mine).read_text(), "keep")
                (self.out / "audio" / mine).unlink()

    def test_a_bird_that_left_the_atlas_takes_its_clip_with_it_and_nothing_else_goes(self):
        self.page()
        gone, kept = self.out / "audio" / "999999999.m4a", sorted((self.out / "audio").iterdir())[0]
        gone.write_bytes(b"old")
        kept.write_bytes(b"stale")
        self.page()
        self.assertFalse(gone.exists())
        self.assertEqual(kept.read_bytes(), (release.HERE / "audio" / kept.name).read_bytes())

    def test_refuses_to_publish_without_a_clip_for_every_bird(self):
        self.page()
        before = sorted(p.name for p in (self.out / "audio").iterdir())
        bare = pathlib.Path(self.folder.name) / "source"
        (bare / "audio").mkdir(parents=True)
        for name in [*release.FILES, "index.html"]:
            shutil.copyfile(release.HERE / name, bare / name)
        self.addCleanup(setattr, release, "HERE", release.HERE)
        release.HERE = bare
        with self.assertRaisesRegex(SystemExit, "clean.py"):
            release.build(self.out)
        self.assertEqual(sorted(p.name for p in (self.out / "audio").iterdir()), before)

    def test_the_command_says_how_much_there_is_to_upload(self):
        tool = pathlib.Path(release.__file__)
        said = subprocess.run([sys.executable, str(tool), "--to", str(self.out)], check=True, capture_output=True, text=True).stdout
        files = [p for p in self.out.rglob("*") if p.is_file()]
        self.assertIn(f"{len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB", said)

    def test_the_command_takes_the_address_and_the_folder(self):
        tool = pathlib.Path(release.__file__)
        subprocess.run([sys.executable, str(tool), "https://example.org/a/", "--to", str(self.out)], check=True, capture_output=True)
        self.assertIn('href="https://example.org/a/"', (self.out / "index.html").read_text(encoding="utf8"))


if __name__ == "__main__":
    unittest.main()
