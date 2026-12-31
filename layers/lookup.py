"""Look up a website, an internet address, or a name on the sanctions list.

Ideas from Osiris (MIT): its whois, dns, certs, ip and sanctions tools. Lookups go
only to the public registries named below, never to the site being looked up.
"""

import csv
import io
import ipaddress
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from collectors.base import download
from layers.base import saved_json

SANCTIONS = "https://data.opensanctions.org/datasets/latest/us_ofac_sdn/targets.simple.csv"
DOMAIN = re.compile(r"(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def _registry(kind: str, value: str) -> dict:
    data = download(f"https://rdap.org/{kind}/{value}", timeout=15).json()
    dates = {e.get("eventAction"): (e.get("eventDate") or "")[:10] for e in data.get("events", [])}
    owners = []
    for entity in data.get("entities", []):
        card = (entity.get("vcardArray") or [None, []])[1]
        owner = next((field[3] for field in card if field[0] == "fn" and field[3]), None)
        if owner:
            owners.append(f"{owner} ({', '.join(entity.get('roles', []))})")
    return {"Name": data.get("ldhName") or data.get("name"), "Registered": dates.get("registration"),
            "Expires": dates.get("expiration"), "Changed": dates.get("last changed"), "Contacts": owners,
            "Country": data.get("country"), "Range": f"{data['startAddress']} to {data['endAddress']}" if data.get("startAddress") else None,
            "Name servers": [n.get("ldhName", "").lower() for n in data.get("nameservers", [])],
            "Status": data.get("status")}


def _records(domain: str) -> dict:
    found = {}
    for kind in ("A", "AAAA", "MX", "NS", "TXT"):
        answer = download("https://dns.google/resolve", timeout=10, params={"name": domain, "type": kind}).json()
        found[kind] = [row["data"] for row in answer.get("Answer", [])][:10]
    return {"Addresses": found["A"] + found["AAAA"], "Mail servers": found["MX"], "Name servers now": found["NS"],
            "Notes": found["TXT"]}


def _certificates(domain: str) -> dict:
    rows = download("https://crt.sh/", timeout=25, params={"q": domain, "output": "json", "exclude": "expired"}).json()
    names = sorted({name.strip().lower() for row in rows for name in row["name_value"].splitlines()})
    return {"Other names it uses": names[:40]}


def _place(address: str) -> dict:
    answer = download("https://stat.ripe.net/data/maxmind-geo-lite/data.json", timeout=15,
                      params={"resource": address, "sourceapp": "proofmap"}).json()
    spots = [spot for r in answer["data"]["located_resources"] for spot in r["locations"]]
    network = download("https://stat.ripe.net/data/network-info/data.json", timeout=15,
                       params={"resource": address, "sourceapp": "proofmap"}).json()["data"]
    return {"Roughly in": ", ".join(filter(None, (spots[0].get("city"), spots[0].get("country")))) if spots else None,
            "Network": f"AS{network['asns'][0]}" if network.get("asns") else None}


def _sanctions_list() -> list[list[str]]:
    rows = csv.DictReader(io.StringIO(download(SANCTIONS, timeout=90).text))
    return [[r["name"], r["aliases"], r["schema"], r["countries"], r["sanctions"], r["id"]] for r in rows]


def sanctions(words: str) -> dict:
    """Entries on the United States list whose name has every word that was typed."""
    wanted = re.findall(r"\w+", words.lower())
    rows = saved_json("sanctions", timedelta(days=1), _sanctions_list)
    hits = [r for r in rows if all(re.search(rf"\b{re.escape(w)}", f"{r[0]};{r[1]}".lower()) for w in wanted)]
    return {
        "kind": "sanctions", "asked": words, "failed": [],
        "found": {"Matches": f"{len(hits)} of {len(rows):,} entries on the US sanctions list"},
        "matches": [{"name": r[0], "about": ", ".join(filter(None, (r[2], r[3].upper()))), "why": r[4][:200],
                     "url": f"https://www.opensanctions.org/entities/{r[5]}/"} for r in hits[:25]],
        "note": "Two people can share a name. A match is a reason to check, not proof." if hits else
                "This covers one list only, so no match does not clear anyone.",
    }


def look_up(text: str) -> dict:
    text = text.strip()
    host = re.sub(r"^https?://", "", text.lower()).split("/")[0].rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        if not address.is_global:
            raise ValueError("That address is private, so no public registry knows it.")
        jobs = {"registry": lambda: _registry("ip", str(address)), "place": lambda: _place(str(address))}
        kind, asked = "address", str(address)
    elif DOMAIN.fullmatch(host):
        jobs = {"registry": lambda: _registry("domain", host), "records": lambda: _records(host),
                "certificates": lambda: _certificates(host)}
        kind, asked = "website", host
    elif 3 <= len(text) <= 100 and re.search(r"\w{2}", text):
        return sanctions(text)
    else:
        raise ValueError("Type a website, an internet address, or a name of at least three letters.")
    found, failed = {}, []
    with ThreadPoolExecutor(3) as pool:
        for name, job in {name: pool.submit(job) for name, job in jobs.items()}.items():
            if job.exception():
                failed.append(name)
            else:
                found.update({k: v for k, v in job.result().items() if v})
    if not found:
        raise ConnectionError("None of the registries answered. Try again in a minute.")
    return {"kind": kind, "asked": asked, "found": found, "failed": failed, "matches": [], "note": ""}
