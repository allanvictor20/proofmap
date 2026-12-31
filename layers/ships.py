"""Ships, and fishing at sea. Both need a free key.

Adapted from ShadowBroker (AGPL-3.0): ais_stream.py and geo.py.
"""

import json
import os
import time
from datetime import datetime, timedelta

import httpx

from collectors.region import EAST, NORTH, SOUTH, WEST, in_east_africa
from core.places import describe_point
from layers.base import UTC, Layer, make_item

FLAGS = {
    "634": "Kenya", "674": "Tanzania", "677": "Tanzania", "675": "Uganda", "621": "Djibouti", "624": "Ethiopia",
    "625": "Eritrea", "666": "Somalia", "662": "Sudan", "622": "Egypt", "473": "Yemen", "475": "Yemen", "650": "Mozambique",
    "647": "Madagascar", "616": "Comoros", "620": "Comoros", "664": "Seychelles", "645": "Mauritius", "601": "South Africa",
    "403": "Saudi Arabia", "470": "United Arab Emirates", "471": "United Arab Emirates", "461": "Oman", "422": "Iran",
    "419": "India", "463": "Pakistan", "417": "Sri Lanka", "412": "China", "413": "China", "414": "China",
    "477": "Hong Kong", "431": "Japan", "432": "Japan", "440": "South Korea", "441": "South Korea", "416": "Taiwan",
    "563": "Singapore", "564": "Singapore", "565": "Singapore", "566": "Singapore", "533": "Malaysia", "525": "Indonesia",
    "636": "Liberia", "637": "Liberia", "538": "Marshall Islands", "215": "Malta", "229": "Malta", "248": "Malta",
    "249": "Malta", "256": "Malta", "209": "Cyprus", "210": "Cyprus", "212": "Cyprus", "237": "Greece", "239": "Greece",
    "240": "Greece", "241": "Greece", "308": "Bahamas", "309": "Bahamas", "311": "Bahamas", "219": "Denmark",
    "220": "Denmark", "257": "Norway", "211": "Germany", "218": "Germany", "226": "France", "227": "France",
    "228": "France", "224": "Spain", "225": "Spain", "247": "Italy", "255": "Portugal (Madeira)", "263": "Portugal",
    "232": "United Kingdom", "233": "United Kingdom", "234": "United Kingdom", "235": "United Kingdom",
    "271": "Türkiye", "273": "Russia", "244": "Netherlands", "245": "Netherlands", "246": "Netherlands",
    "338": "United States", "366": "United States", "367": "United States", "368": "United States", "369": "United States",
    **{str(code): "Panama" for code in (*range(351, 358), *range(370, 375))},
}


def ship_kind(code: int | None) -> str:
    if not code:
        return "unknown"
    special = {30: "fishing", 31: "tug", 32: "tug", 35: "military", 36: "yacht", 37: "yacht", 50: "pilot",
               51: "rescue", 52: "tug", 55: "police"}
    return special.get(code) or {4: "passenger", 6: "passenger", 7: "cargo", 8: "tanker"}.get(code // 10, "other")


class ShipLayer(Layer):
    name, title, group = "ships", "Ships", "Moving now"
    source = "aisstream.io"
    about = "Ships that volunteers’ receivers on the coast can hear. Few are in East Africa, so many ships are missing."
    refresh_every = timedelta(seconds=90)
    drop_after = timedelta(hours=1)
    key, key_url = "AIS_API_KEY", "https://aisstream.io/apikeys"
    listen_for = 45  # seconds

    def __init__(self) -> None:
        super().__init__()
        self.ships: dict[int, dict] = {}

    def hear(self, message: dict, now: datetime) -> None:
        """Remember what one radio message says about one ship."""
        kind, about = message.get("MessageType"), message.get("MetaData") or {}
        body = (message.get("Message") or {}).get(kind) or {}
        number = about.get("MMSI") or body.get("UserID")
        if not number:
            return
        ship = self.ships.setdefault(int(number), {})
        if (name := str(about.get("ShipName") or "").strip()):
            ship["name"] = name
        if kind == "ShipStaticData":
            ship.update(kind=ship_kind(body.get("Type")), destination=str(body.get("Destination") or "").strip(),
                        callsign=str(body.get("CallSign") or "").strip())
            return
        latitude, longitude = body.get("Latitude"), body.get("Longitude")
        if latitude is None or longitude is None or not in_east_africa(latitude, longitude):
            return
        heading = body.get("TrueHeading")
        course = body.get("Cog")
        ship.update(latitude=latitude, longitude=longitude, speed=body.get("Sog"), seen_at=now,
                    heading=heading if heading not in (None, 511) else course if course not in (None, 360) else None)

    def listen(self) -> int:
        from websockets.sync.client import connect
        heard, stop = 0, time.monotonic() + self.listen_for
        with connect("wss://stream.aisstream.io/v0/stream", open_timeout=15) as stream:
            stream.send(json.dumps({"APIKey": os.environ[self.key], "BoundingBoxes": [[[SOUTH, WEST], [NORTH, EAST]]],
                                    "FilterMessageTypes": ["PositionReport", "StandardClassBPositionReport",
                                                           "ShipStaticData"]}))
            while (left := stop - time.monotonic()) > 0:
                try:
                    message = json.loads(stream.recv(timeout=left))
                except TimeoutError:
                    break
                if "error" in message:
                    raise PermissionError(f"aisstream.io says: {message['error']}")
                self.hear(message, datetime.now(UTC))
                heard += 1
        return heard

    def fetch(self) -> list[dict]:
        heard = self.listen()
        now = datetime.now(UTC)
        self.ships = {n: s for n, s in self.ships.items() if now - s.get("seen_at", now) < self.drop_after}
        self.looked_at = f"{heard:,} radio messages in {self.listen_for} seconds"
        return [self.to_item(number, ship) for number, ship in self.ships.items() if "latitude" in ship]

    def to_item(self, number: int, ship: dict) -> dict:
        speed = ship.get("speed")
        return make_item(
            f"ship:{number}", ship.get("name") or f"Ship {number}", ship["latitude"], ship["longitude"],
            subtype=ship.get("kind", "unknown"), heading=ship.get("heading"), seen_at=ship["seen_at"], source=self.source,
            url=f"https://www.marinetraffic.com/en/ais/details/ships/mmsi:{number}",
            details={"Kind": ship.get("kind", "not told yet"), "Flag": FLAGS.get(str(number)[:3]),
                     "Speed": f"{speed * 1.852:.0f} km/h" if speed is not None and speed < 102 else None,
                     "Going to": ship.get("destination"), "Call sign": ship.get("callsign")})


class FishingLayer(Layer):
    name, title, group = "fishing", "Fishing at sea", "Moving now"
    source = "Global Fishing Watch"
    about = "Where fishing boats seem to have fished, judged from how they moved. It runs a few days behind."
    refresh_every = timedelta(hours=6)
    key, key_url = "GFW_API_TOKEN", "https://globalfishingwatch.org/our-apis/tokens"

    def fetch(self) -> list[dict]:
        today = datetime.now(UTC).date()
        box = [[WEST, SOUTH], [EAST, SOUTH], [EAST, NORTH], [WEST, NORTH], [WEST, SOUTH]]
        answer = httpx.post(
            "https://gateway.api.globalfishingwatch.org/v3/events", params={"offset": 0, "limit": 500}, timeout=60,
            headers={"Authorization": f"Bearer {os.environ[self.key]}"},
            json={"datasets": ["public-global-fishing-events:latest"], "startDate": str(today - timedelta(days=10)),
                  "endDate": str(today), "geometry": {"type": "Polygon", "coordinates": [box]}})
        answer.raise_for_status()
        rows = answer.json().get("entries", [])
        self.looked_at = "the last 10 days"
        return [make_item(
            f"fishing:{row['id']}", f"Fishing by {(row.get('vessel') or {}).get('name') or 'an unnamed boat'}",
            row["position"]["lat"], row["position"]["lon"], subtype="fishing", source=self.source,
            seen_at=datetime.fromisoformat(row["end"].replace("Z", "+00:00")),
            url="https://globalfishingwatch.org/map",
            details={"Flag": (row.get("vessel") or {}).get("flag"), "Started": row.get("start", "")[:16].replace("T", " "),
                     "Near": describe_point(row["position"]["lat"], row["position"]["lon"])}) for row in rows]
