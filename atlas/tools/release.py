"""Makes the folder to upload. Publishes nothing. Usage: python tools/release.py [https://public.address/] [--to folder]

Give the public address once it is known: shared links need it to show their picture.
"""
import argparse
import hashlib
import html
import pathlib
import re
import shutil
import sys

HERE = pathlib.Path(__file__).parents[1]
FILES = ["atlas.css", "birds.js", "shape.js", "core.js", "words.js", "draw.js", "atlas.js", "preview.jpg", "favicon.svg", "favicon.png", "apple-touch-icon.png"]
CLIPS = "audio"  # the songs, as made by clean.py
NAME = "Chincol"
TITLE = f"{NAME}. Atlas sonoro de las aves de Chile"
ABOUT = "110 aves de Chile dibujadas por su propio canto. Mira cómo cada canto se convierte en una figura en tres dimensiones mientras lo escuchas."
POLICY = "; ".join([
    "default-src 'none'", "script-src 'self'", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com", "font-src https://fonts.gstatic.com",
    "img-src 'self' data: blob: https://inaturalist-open-data.s3.amazonaws.com https://static.inaturalist.org",
    "media-src 'self'", "base-uri 'none'", "form-action 'none'",
])


def head(address):
    tags = [f'<meta http-equiv="Content-Security-Policy" content="{POLICY}">', '<meta name="referrer" content="strict-origin-when-cross-origin">']
    share = {"og:type": "website", "og:site_name": NAME, "og:title": TITLE, "og:description": ABOUT, "og:locale": "es_CL", "og:locale:alternate": "en_US"}
    if address:
        base = address.rstrip("/") + "/"
        tags.append(f'<link rel="canonical" href="{html.escape(base)}">')
        share |= {"og:url": base, "og:image": base + "preview.jpg", "og:image:width": "1200", "og:image:height": "630"}
    tags += [f'<meta property="{k}" content="{html.escape(v)}">' for k, v in share.items()]
    return "\n".join(tags + ['<meta name="twitter:card" content="summary_large_image">'])


def build(out, address=None):
    if address and not re.fullmatch(r"https?://[^\s\"<>]+", address):
        raise SystemExit("The address must start with https://")
    known, clips = {*FILES, "index.html", CLIPS}, out / CLIPS
    if out.exists():
        strange = [p.name for p in out.iterdir() if p.name not in known]
        if strange:
            raise SystemExit(f"{out} holds files this tool did not make: {', '.join(strange)}. Move them first.")
    wanted = {f"{i}.m4a" for i in re.findall(r'^\{"id":(\d+)', (HERE / "birds.js").read_text(encoding="utf8"), re.M)}
    missing = sorted(name for name in wanted if not (HERE / CLIPS / name).is_file())
    if missing or not wanted:
        raise SystemExit(f"{len(missing)} birds have no clip in {HERE / CLIPS}. Make them first: python tools/clean.py")
    if clips.exists():
        strange = [p.name for p in clips.iterdir() if not re.fullmatch(r"\d+\.m4a", p.name)]  # a clip is named by a number and nothing else
        if strange:
            raise SystemExit(f"{clips} holds files this tool did not make: {', '.join(strange)}. Move them first.")
    out.mkdir(parents=True, exist_ok=True)
    clips.mkdir(exist_ok=True)
    for old in clips.iterdir():
        if old.name not in wanted:
            old.unlink()  # a bird that left the atlas takes its clip with it
    for name in wanted:
        shutil.copyfile(HERE / CLIPS / name, clips / name)
    page = (HERE / "index.html").read_text(encoding="utf8")
    for name in FILES:
        shutil.copyfile(HERE / name, out / name)
        mark = hashlib.sha256((HERE / name).read_bytes()).hexdigest()[:8]  # new content, new address: no stale copies
        page = page.replace(f'"{name}"', f'"{name}?v={mark}"')
    page = page.replace('<html lang="en">', '<html lang="es">')
    page = re.sub(r"<title>[^<]*</title>", f"<title>{TITLE}</title>", page, count=1)
    page = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m[1] + ABOUT, page)
    page = page.replace("<!-- release -->", head(address))
    (out / "index.html").write_text(page, encoding="utf8", newline="\n")
    return out


if __name__ == "__main__":
    options = argparse.ArgumentParser(description="Makes the folder to upload. Publishes nothing.")
    options.add_argument("address", nargs="?", help="public address, needed for the picture in shared links")
    options.add_argument("--to", type=pathlib.Path, default=HERE.parent / "atlas-web", help="folder to make (default: %(default)s)")
    given = options.parse_args()
    made = build(given.to, given.address)
    files = [p for p in made.rglob("*") if p.is_file()]
    print(f"Ready to upload: {made} ({len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB)")
