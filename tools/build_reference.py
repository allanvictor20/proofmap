"""Build data/reference/*.json from copies of the three source projects.

    python -m tools.build_reference PATH

PATH is a folder that holds shadowbroker, osiris and worldmonitor. This keeps
only East Africa, and gives every file the same shape. See docs/credits.md.
"""

import ast
import csv
import io
import json
import re
import sys
from pathlib import Path

from collectors.base import download
from collectors.region import in_east_africa
from core.places import describe_point

OUT = Path(__file__).parent.parent / "data" / "reference"
CODES = {"UG": "Uganda", "KE": "Kenya", "TZ": "Tanzania", "SS": "South Sudan", "SD": "Sudan",
         "ZM": "Zambia", "ET": "Ethiopia"}


def item(id, name, latitude, longitude, subtype="", details=None, url="", note="", path=None):
    row = {"id": id, "name": " ".join(name.split()), "latitude": round(float(latitude), 4),
           "longitude": round(float(longitude), 4), "subtype": subtype,
           "details": {k: v for k, v in (details or {}).items() if v not in (None, "", [])},
           "url": url, "note": note}
    if path:
        row["path"] = path
    return row


def save(name: str, rows: list[dict]) -> None:
    text = ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    (OUT / f"{name}.json").write_text(f"[\n{text}\n]\n", encoding="utf-8")
    print(f"{name}: {len(rows)}")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def power(root: Path) -> list[dict]:
    rows = load(root / "shadowbroker/backend/data/power_plants.json")
    return [item(f"power:{r['name']}:{r['lat']}", r["name"], r["lat"], r["lng"], r["fuel_type"],
                 {"Fuel": r["fuel_type"], "Capacity": f"{r['capacity_mw']:g} megawatts",
                  "Owner": r.get("owner"), "Country": r["country"]})
            for r in rows if in_east_africa(r["lat"], r["lng"])]


def data_centres(root: Path) -> list[dict]:
    kept = {}
    for r in load(root / "shadowbroker/backend/data/datacenters_geocoded.json"):
        if r.get("lat") is None or not in_east_africa(float(r["lat"]), float(r["lng"])):
            continue
        # The list gives a man's name as the company here, and has this site twice.
        company = "Raxio" if "Raxio" in r["name"] else r["company"]
        row = item(f"dc:{r['name']}:{company}:{r['lat']}", r["name"], r["lat"], r["lng"], "", {"Company": company})
        kept[row["id"]] = row
    return list(kept.values())


def bases(root: Path) -> list[dict]:
    """World Monitor's list is better sourced, so it wins where both have a base."""
    kept = []
    data = load(root / "worldmonitor/scripts/data/curated-bases.json")
    rows = data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list))
    for r in rows:
        if in_east_africa(r["lat"], r["lon"]):
            name = r["name"].replace("militaray", "military")
            if name.startswith("Unnamed"):
                name = f"Unnamed base, {describe_point(r['lat'], r['lon'])}"
            kept.append(item(f"base:{r['id']}", name, r["lat"], r["lon"], r.get("type", ""),
                             {"Operated by": r.get("type", "").upper(), "Country": r.get("country")}))
    for r in load(root / "shadowbroker/backend/data/military_bases.json"):
        near = any(abs(k["latitude"] - r["lat"]) < 0.1 and abs(k["longitude"] - r["lng"]) < 0.1
                   for k in kept)
        if in_east_africa(r["lat"], r["lng"]) and not near and "?" not in r["name"]:
            name = re.sub(r"\s+Kenya$", "", " ".join(r["name"].split()))
            kept.append(item(f"base:{r['name']}", name, r["lat"], r["lng"], r["operator"],
                             {"Operated by": r["operator"]},
                             note="From an unofficial list. It may have closed or changed hands."))
    return kept


def pipelines(root: Path) -> list[dict]:
    rows, seen = [], set()
    for kind in ("oil", "gas"):
        data = load(root / f"worldmonitor/scripts/data/pipelines-{kind}.json")
        data = data.get("pipelines", data)
        for r in (data.values() if isinstance(data, dict) else data):
            a, b = r["startPoint"], r["endPoint"]
            inside = in_east_africa(a["lat"], a["lon"]) or in_east_africa(b["lat"], b["lon"])
            family = re.sub(r"[^a-z]", "", re.sub(r"petroleum|oil|\(.*?\)", "", r["name"].lower()))
            if not inside or family in seen:
                continue
            seen.add(family)
            middle = a if in_east_africa(a["lat"], a["lon"]) else b
            planned = r["id"].endswith("planned")
            rows.append(item(
                f"pipe:{r['id']}", r["name"], middle["lat"], middle["lon"],
                "planned" if planned else kind,
                {"Carries": kind, "Operator": r["operator"], "Length": f"{r['lengthKm']:,} km",
                 "From": CODES.get(r["fromCountry"]), "To": CODES.get(r["toCountry"]),
                 "Status": "planned or being built" if planned else r["evidence"]["physicalState"]},
                note="Drawn as a straight line between its ends, not along its real route.",
                path=[[a["lat"], a["lon"]], [b["lat"], b["lon"]]]))
    return rows


def cables(root: Path) -> list[dict]:
    """From ShadowBroker. Osiris's file adds hundreds of made-up "corridor" lines."""
    rows = []
    for f in load(root / "shadowbroker/frontend/public/data/submarine-cables.json")["features"]:
        geometry = f["geometry"]
        lines = geometry["coordinates"] if geometry["type"] == "MultiLineString" else [geometry["coordinates"]]
        for number, line in enumerate(lines):
            path = [[round(lat, 3), round(lon, 3)] for lon, lat, *_ in line]
            inside = [p for p in path if in_east_africa(*p)]
            if inside:
                rows.append(item(f"cable:{f['properties'].get('id')}:{number}", f["properties"]["name"],
                                 *inside[len(inside) // 2], details={}, path=path))
    return rows


def ports_and_mines(root: Path) -> list[dict]:
    text = (root / "worldmonitor/shared/ports-data.ts").read_text(encoding="utf-8")
    rows = []
    for r in re.finditer(r"\{ id: '([^']+)', name: ('[^']+'|\"[^\"]+\"), lat: ([-\d.]+), lon: ([-\d.]+),"
                         r" country: '([^']+)', type: '([^']+)'.*?note: ('[^']*'|\"[^\"]*\")", text):
        if in_east_africa(float(r[3]), float(r[4])):
            rows.append(item(f"port:{r[1]}", ast.literal_eval(r[2]), r[3], r[4], "port",
                             {"Country": r[5], "Type": r[6]}, note=ast.literal_eval(r[7])))
    # World Monitor lists only two ports here, so the other main ones are added by hand.
    for name, country, lat, lon in [
        ("Port of Mombasa", "Kenya", -4.05, 39.65), ("Port of Lamu", "Kenya", -2.19, 40.92),
        ("Port of Dar es Salaam", "Tanzania", -6.83, 39.29), ("Port of Tanga", "Tanzania", -5.07, 39.11),
        ("Port of Mtwara", "Tanzania", -10.27, 40.20), ("Port of Zanzibar", "Tanzania", -6.16, 39.19),
        ("Port of Berbera", "Somalia", 10.44, 45.01), ("Port of Mogadishu", "Somalia", 2.03, 45.34),
        ("Port of Kismayo", "Somalia", -0.38, 42.55), ("Port of Bosaso", "Somalia", 11.29, 49.18),
        ("Port Bell, Lake Victoria", "Uganda", 0.29, 32.65), ("Port of Kisumu, Lake Victoria", "Kenya", -0.10, 34.75),
        ("Port of Mwanza, Lake Victoria", "Tanzania", -2.52, 32.90),
        ("Port of Bujumbura, Lake Tanganyika", "Burundi", -3.38, 29.35),
        ("Port of Kigoma, Lake Tanganyika", "Tanzania", -4.88, 29.62),
    ]:
        rows.append(item(f"port:{name}", name, lat, lon, "port", {"Country": country}))
    text = (root / "worldmonitor/shared/mining-sites.js").read_text(encoding="utf-8")
    start = text.index("[", text.index("MINING_SITES"))
    for r in json.JSONDecoder().raw_decode(text[start:])[0]:
        if in_east_africa(r["lat"], r["lon"]):
            rows.append(item(f"mine:{r['id']}", r["name"], r["lat"], r["lon"], "mine",
                             {"Mineral": r["mineral"], "Operator": r["operator"], "Country": r["country"]}))
    return rows


def water(root: Path) -> list[dict]:
    data = load(root / "worldmonitor/scripts/data/strategic-reservoirs.json")
    rows = data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list))
    return [item(f"water:{r['id']}", r["name"], r["lat"], r["lon"], "",
                 {"River": r["river"], "Shared by": ", ".join(CODES.get(c, c) for c in r["riparians"])},
                 note=r["why"]) for r in rows if in_east_africa(r["lat"], r["lon"])]


def cameras(root: Path) -> list[dict]:
    text = (root / "osiris/src/app/api/cctv/world-skyline.generated.ts").read_text(encoding="utf-8")
    rows = []
    for r in re.finditer(r"\{ id: '([^']+)', lat: ([-\d.]+), lng: ([-\d.]+), name: '((?:[^'\\]|\\.)+)', "
                         r"city: '([^']*)', country: '([^']*)'.*?external_url: '([^']+)'", text):
        if in_east_africa(float(r[2]), float(r[3])):
            rows.append(item(f"cam:{r[1]}", r[4], r[2], r[3], "", {"Town": r[5], "Country": r[6]}, url=r[7],
                             note="A public webcam. The live picture opens on its owner's page."))
    return rows


def tech_hubs(root: Path) -> list[dict]:
    text = (root / "worldmonitor/src/config/tech-geo.ts").read_text(encoding="utf-8")
    rows = []
    for r in re.finditer(r"\{ id: '([^']+)', (?:name|company): '([^']+)', city: '([^']+)', country: '([^']+)', "
                         r"lat: ([-\d.]+), lon: ([-\d.]+), (?:tier|type): '([^']+)'(?:, description: '([^']+)')?", text):
        if in_east_africa(float(r[5]), float(r[6])):
            kind = {"public": "listed company", "emerging": "start-up city"}.get(r[7], r[7])
            rows.append(item(f"tech:{r[1]}", r[2], r[5], r[6], kind,
                             {"Type": kind, "Town": r[3], "Country": r[4], "Ranking": r[8]}))
    return rows


def satellites(root: Path) -> None:
    """What satellites are for, by name. The first name that matches wins."""
    text = (root / "shadowbroker/backend/services/fetchers/satellites.py").read_text(encoding="utf-8")
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "_SAT_INTEL_DB":
            rows = [[name, m["country"], m["mission"], m["sat_type"], m.get("wiki", "")]
                    for name, m in ast.literal_eval(node.value)]
    (OUT / "satellites.json").write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8")
    print(f"satellites: {len(rows)}")


def aircraft(root: Path) -> None:
    """Known military, police, government, medical and aid aircraft, by radio code.

    The original list also names private people. Those rows are left out.
    """
    wanted = {"Other Air Forces": "military", "USAF": "military", "RAF": "military", "GAF": "military",
              "United States Navy": "military", "United States Marine Corps": "military",
              "Royal Navy Fleet Air Arm": "military", "Army Air Corps": "military",
              "Other Navies": "military", "Special Forces": "military", "Gunship": "military",
              "UAV": "military", "Oxcart": "military", "Hired Gun": "contractor",
              "Zoomies": "military", "Toy Soldiers": "military", "Police Forces": "police",
              "Coastguard": "coastguard", "Governments": "government", "Head of State": "government",
              "Dictator Alert": "government", "Royal Aircraft": "government", "Quango": "government",
              "Flying Doctors": "medical", "Aerial Firefighter": "firefighting", "Dogs with Jobs": "special work"}
    known = {}
    for code, r in load(root / "shadowbroker/backend/data/plane_alert_db.json").items():
        role = wanted.get(r["category"])
        if role:
            known[code.lower()] = [role, r["operator"], r["ac_type"], r["registration"]]
    (OUT / "aircraft.json").write_text(
        "{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(known.items()))
        + "\n}\n", encoding="utf-8")
    print(f"aircraft: {len(known)}")


def code_blocks() -> None:
    """Which country each block of aircraft radio codes belongs to."""
    base = "https://raw.githubusercontent.com/vradarserver/standing-data/main/{0}/schema-01/{0}.csv"
    blocks, names = (list(csv.DictReader(io.StringIO(download(base.format(part)).content.decode("utf-8-sig"))))
                     for part in ("code-blocks", "countries"))
    names = {row["ISO"]: row["Name"] for row in names}
    rows = [[int(r["Start"], 16), int(r["Finish"], 16), names[r["CountryISO2"]], int(r["IsMilitary"])]
            for r in blocks if r["CountryISO2"] in names and r["CountryISO2"] != "ZZ"]
    (OUT / "aircraft_codes.json").write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8")
    print(f"aircraft codes: {len(rows)}")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in [("power", power), ("data_centres", data_centres), ("bases", bases),
                        ("pipelines", pipelines), ("cables", cables), ("ports_and_mines", ports_and_mines),
                        ("water", water), ("cameras", cameras),
                        ("tech_hubs", tech_hubs)]:
        save(name, build(root))
    aircraft(root)
    satellites(root)
    code_blocks()
