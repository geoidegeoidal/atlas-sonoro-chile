"""Gathers what is known about each bird of chosen.json into facts.json. Usage: python facts.py

Names, family, conservation status, photographs, months and latitudes come from iNaturalist; the reference articles
used to write notes.json are linked too. Slow on purpose: it waits between questions.
"""
import json
import pathlib
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).parent
OPEN = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}
CHILE = 7182
IUCN = {"LC", "NT", "VU", "EN", "CR"}
LEVELS = {"least concern": "LC", "casi amenazada": "NT", "near threatened": "NT", "vulnerable": "VU", "endangered": "EN"}


def ask(url, tries=6):
    for k in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "chile-sound-atlas"}), timeout=60))
        except OSError as error:
            last = error
            time.sleep(4 * (k + 1))
    raise last


def level(code):
    """One of LC NT VU EN CR, or None: people write these in several ways."""
    code = (code or "").strip()
    return code.upper() if code.upper() in IUCN else LEVELS.get(code.lower())


def reach(lats):
    """(north, south) latitudes that hold nine of every ten observations."""
    lats = sorted(lats)
    cut = len(lats) // 20
    return [lats[-1 - cut], lats[cut]] if lats else None


def tidy(raw):
    world = next((level(c) for who, c, where in raw["statuses"] if "IUCN" in (who or "") and not where), None)
    chile = next((level(c) for who, c, where in raw["statuses"] if where == "Chile"), None)
    photo = next((p for p in raw["photos"] if p["lic"] in OPEN), None)
    return {"english": raw["english"], "family": raw["family"][0], "order": raw["order"][0], "iucn": world, "chile": chile,
            "origin": next((e[0] for e in raw["est"]), "native"), "months": raw["months"], "seen": raw["total"], "reach": reach(raw["lats"]),
            "photo": photo and {"url": photo["url"], "credit": photo["credit"]}, "wiki": {k: raw["u_" + k] for k in ("es", "en") if raw.get("u_" + k)}}


def open_photo(taxon):
    found = ask(f"https://api.inaturalist.org/v1/observations?taxon_id={taxon}&photo_license={','.join(sorted(OPEN))}&quality_grade=research&order_by=votes&per_page=1")["results"]
    photo = found[0]["photos"][0] if found else None
    return [{"url": photo["url"].replace("/square.", "/medium."), "credit": photo["attribution"], "lic": photo["license_code"]}] if photo else []


def gather(latin):
    api = "https://api.inaturalist.org/v1/"
    taxon = next(t["id"] for t in ask(f"{api}taxa?rank=species&q={urllib.parse.quote(latin)}")["results"] if t["name"] == latin)
    t = ask(f"{api}taxa/{taxon}?place_id={CHILE}")["results"][0]
    above = {a["rank"]: [a["name"]] for a in t["ancestors"]}
    raw = {"english": t.get("english_common_name") or t.get("preferred_common_name"), "family": above["family"], "order": above["order"],
           "statuses": [(c.get("authority"), c.get("status"), (c.get("place") or {}).get("name")) for c in t.get("conservation_statuses", [])],
           "est": [(e["establishment_means"],) for e in t.get("listed_taxa", []) if (e.get("place") or {}).get("id") == CHILE],
           "photos": [{"url": p["photo"]["medium_url"], "credit": p["photo"]["attribution"], "lic": p["photo"]["license_code"]} for p in t["taxon_photos"]]}
    if not any(p["lic"] in OPEN for p in raw["photos"]):  # none on the species page: the best liked open one among the observations
        raw["photos"] = open_photo(taxon)
    seen = f"taxon_id={taxon}&place_id={CHILE}&quality_grade=research"
    months = ask(f"{api}observations/histogram?{seen}&date_field=observed&interval=month_of_year")["results"]["month_of_year"]
    some = ask(f"{api}observations?{seen}&per_page=200&order_by=random")
    raw |= {"months": [months.get(str(m), 0) for m in range(1, 13)], "total": some["total_results"],
            "lats": [round(float(o["location"].split(",")[0]), 1) for o in some["results"] if o.get("location")]}
    for lang in ("es", "en"):
        query = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1, "prop": "info", "inprop": "url", "titles": latin})
        page = next(iter(ask(f"https://{lang}.wikipedia.org/w/api.php?{query}")["query"]["pages"].values()))
        if "missing" not in page:
            raw["u_" + lang] = page["fullurl"]
    return tidy(raw)


if __name__ == "__main__":
    out = {}
    for bird in json.loads((HERE / "chosen.json").read_text(encoding="utf8")):
        out[bird["latin"]] = gather(bird["latin"])
        print(bird["latin"], flush=True)
        time.sleep(3)
    (HERE / "facts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8", newline="\n")
