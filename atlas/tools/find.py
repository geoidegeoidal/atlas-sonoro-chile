"""Ranks openly licensed iNaturalist recordings made in Chile. Usage: python find.py out.json"""
import concurrent.futures as cf
import json
import subprocess
import sys
import urllib.parse
import urllib.request

import numpy as np

import song

CHILE = 7182
BIRDS = {  # scientific name: (Chilean name, lowest Hz, highest Hz)
    "Scelorchilus rubecula": ("Chucao", 500, 4500), "Scelorchilus albicollis": ("Tapaculo", 400, 3500),
    "Pteroptochos tarnii": ("Hued-hued del sur", 350, 2500), "Pteroptochos megapodius": ("Turca", 350, 2500),
    "Turdus falcklandii": ("Zorzal", 1300, 8000), "Mimus thenca": ("Tenca", 1200, 9000),
    "Zonotrichia capensis": ("Chincol", 2000, 9000), "Troglodytes aedon": ("Chercán", 1800, 9500),
    "Aphrastura spinicauda": ("Rayadito", 2000, 10000), "Curaeus curaeus": ("Tordo", 900, 8000),
    "Elaenia chilensis": ("Fío-fío", 1500, 8000), "Phrygilus gayi": ("Cometocino de Gay", 2000, 9000),
    "Diuca diuca": ("Diuca", 1400, 8000), "Leistes loyca": ("Loica", 1500, 9500),
    "Glaucidium nana": ("Chuncho", 600, 3000), "Vanellus chilensis": ("Queltehue", 900, 6000),
    "Scytalopus magellanicus": ("Churrín del sur", 1200, 6500), "Theristicus melanopis": ("Bandurria", 500, 4000),
    "Colaptes pitius": ("Pitío", 1000, 6000), "Athene cunicularia": ("Pequén", 500, 5000),
    "Haematopus palliatus": ("Pilpilén", 1500, 7000), "Sicalis luteola": ("Chirihue", 2000, 10000),
    "Anairetes parulus": ("Cachudito", 1800, 9000), "Eugralla paradoxa": ("Churrín de la Mocha", 1000, 6000),
    "Spinus barbatus": ("Jilguero", 2000, 9500), "Strix rufipes": ("Concón", 300, 2500),
    "Phrygilus patagonicus": ("Cometocino patagónico", 2000, 9000), "Molothrus bonariensis": ("Mirlo", 1500, 10000),
}


def observations(name):
    query = urllib.parse.urlencode({
        "taxon_name": name, "place_id": CHILE, "sounds": "true", "quality_grade": "research",
        "sound_license": "cc0,cc-by,cc-by-sa,cc-by-nc,cc-by-nc-sa", "per_page": 14, "order_by": "votes",
    })
    request = urllib.request.Request(f"https://api.inaturalist.org/v1/observations?{query}", headers={"User-Agent": "chile-sound-atlas"})
    return json.load(urllib.request.urlopen(request, timeout=30))["results"]


def listen(url, seconds=60):
    command = ["ffmpeg", "-v", "error", "-i", url, "-t", str(seconds), "-ac", "1", "-ar", str(song.RATE), "-f", "f32le", "-"]
    raw = subprocess.run(command, capture_output=True, timeout=60).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def rate(name, observation):
    common, low, high = BIRDS[name]
    sound = observation["sounds"][0]
    try:
        samples = listen(sound["file_url"])
    except subprocess.TimeoutExpired:
        return None
    if len(samples) < song.RATE * 3:
        return None
    freq, snr, purity, _ = song.measure(samples, low, high)
    on = song.sounding(freq, snr, purity)
    start = song.best_window(on, snr, 24)
    part = slice(start, start + 24 * song.FPS)
    photos = observation.get("photos") or []
    return {
        "name": name, "common": common, "score": round(song.score(on[part], snr[part], purity[part]), 2),
        "start": round(start / song.FPS, 2), "length": round(len(samples) / song.RATE, 1), "share": round(float(on[part].mean()), 2),
        "url": sound["file_url"], "license": sound["license_code"], "credit": sound["attribution"], "id": observation["id"],
        "where": observation.get("place_guess"), "at": observation.get("location"), "date": observation.get("observed_on"),
        "photos": [p["url"] for p in photos if p.get("license_code")],
    }


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(3) as api:
        found = list(api.map(observations, BIRDS))
    jobs = [(name, o) for name, group in zip(BIRDS, found) for o in group if o.get("sounds") and o["sounds"][0].get("file_url") and o["sounds"][0].get("license_code")]
    with cf.ThreadPoolExecutor(12) as pool:
        rated = [r for r in pool.map(lambda job: rate(*job), jobs) if r]
    rated.sort(key=lambda r: (r["common"], -r["score"]))
    json.dump(rated, open(sys.argv[1], "w", encoding="utf8"), ensure_ascii=False, indent=1)
