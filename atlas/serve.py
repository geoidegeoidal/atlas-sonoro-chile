"""Serves a folder on this computer only. Usage: python serve.py [port] [folder]"""
import functools
import http.server
import pathlib
import re
import sys


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".m4a": "audio/mp4"}
    part = None

    def send_head(self):
        """Also answers a request for part of a file: a browser needs that to jump inside a sound."""
        self.part = None
        asked = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", self.headers.get("Range", ""))
        path = pathlib.Path(self.translate_path(self.path))
        first, last = asked.groups() if asked else ("", "")
        plain = self.command == "GET" and not self.path.split("?")[0].endswith("/") and path.is_file()
        if not plain or not (first or last) or (first and last and int(last) < int(first)):  # a request that makes no sense is answered whole
            return super().send_head()
        size = path.stat().st_size
        start = int(first) if first else max(0, size - int(last))
        end = min(int(last), size - 1) if first and last else size - 1
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self.part = end - start + 1
        file = path.open("rb")
        file.seek(start)
        return file

    def copyfile(self, source, outputfile):
        if self.part is None:
            return super().copyfile(source, outputfile)
        outputfile.write(source.read(self.part))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # always the latest version of the page
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # the default (5) drops files when a browser asks for many at once


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    folder = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).parent
    server = Server(("127.0.0.1", port), functools.partial(Handler, directory=str(folder)))
    print(f"Sound atlas: http://localhost:{port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
