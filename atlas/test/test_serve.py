import functools
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import serve  # noqa: E402

DATA = bytes(range(256)) * 4


class Serve(unittest.TestCase):
    """A browser asks for parts of a sound to jump inside it; without them it cannot move along the song."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        (pathlib.Path(cls.folder.name) / "song.m4a").write_bytes(DATA)
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(serve.Handler, directory=cls.folder.name))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.address = f"http://127.0.0.1:{cls.server.server_address[1]}/song.m4a"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.folder.cleanup()

    def ask(self, part=None):
        return urllib.request.urlopen(urllib.request.Request(self.address, headers={"Range": part} if part else {}), timeout=10)

    def test_the_whole_file_and_the_news_that_parts_can_be_asked(self):
        with self.ask() as answer:
            self.assertEqual((answer.status, answer.read(), answer.headers["Accept-Ranges"]), (200, DATA, "bytes"))
            self.assertEqual(answer.headers["Content-Type"], "audio/mp4")

    def test_a_part_from_the_middle_from_a_place_on_and_from_the_end(self):
        for part, wanted, named in (("bytes=10-19", DATA[10:20], "bytes 10-19/1024"), ("bytes=1000-", DATA[1000:], "bytes 1000-1023/1024"),
                                    ("bytes=-24", DATA[-24:], "bytes 1000-1023/1024"), ("bytes=0-5000", DATA, "bytes 0-1023/1024")):
            with self.ask(part) as answer:
                self.assertEqual((answer.status, answer.read(), answer.headers["Content-Range"]), (206, wanted, named), part)
                self.assertEqual(int(answer.headers["Content-Length"]), len(wanted))

    def test_a_request_for_parts_that_makes_no_sense_is_ignored_and_the_whole_file_comes(self):
        for part in ("bytes=5-2", "bytes=" + "9" * 5000 + "-", "lines=1-2", "bytes=1-2,5-6"):
            with self.ask(part) as answer:
                self.assertEqual((answer.status, answer.read()), (200, DATA), part[:20])

    def test_only_a_file_fetched_by_its_own_name_is_cut_in_parts(self):
        head = urllib.request.Request(self.address, headers={"Range": "bytes=0-9"}, method="HEAD")
        with urllib.request.urlopen(head, timeout=10) as answer:
            self.assertEqual((answer.status, answer.headers["Content-Length"], answer.headers["Content-Range"]), (200, "1024", None))
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(urllib.request.Request(self.address + "/", headers={"Range": "bytes=0-9"}), timeout=10)
        self.assertEqual(refused.exception.code, 404)

    def test_a_part_past_the_end_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as refused:
            self.ask("bytes=5000-")
        self.assertEqual(refused.exception.code, 416)


if __name__ == "__main__":
    unittest.main()
