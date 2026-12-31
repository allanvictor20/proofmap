"""What every layer shares.

A layer only downloads while someone is looking at it, which keeps proofmap
within the limits of the free services it relies on.
"""

import json
import os
import re
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock, Thread

ROOT = Path(__file__).parent.parent
REFERENCE = ROOT / "data" / "reference"
CACHE = Path(os.environ.get("PROOFMAP_CACHE", ROOT / "data" / "cache"))
FIRST_RETRY = timedelta(seconds=30)
UTC = timezone.utc


def load_keys(path: Path = ROOT / ".env") -> None:
    """Read keys such as AIS_API_KEY=abc from .env. Real environment values win."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, equals, value = line.partition("=")
            if equals and value.strip() and not line.lstrip().startswith("#"):
                os.environ.setdefault(name.strip(), value.strip().strip("'\""))


def safe_link(url: str | None) -> str:
    """Links come from strangers, so only ordinary web addresses are kept."""
    return url if url and re.match(r"https?://[^\s]+$", url) else ""


def make_item(id: str, name: str, latitude: float | None, longitude: float | None, *, subtype: str = "",
              details: dict | None = None, url: str | None = "", note: str = "",
              seen_at: datetime | None = None, heading: float | None = None,
              source: str = "", stream: str | None = "", path: list | None = None) -> dict:
    """One thing on the map. Every layer uses the same shape."""
    item = {
        "id": id, "name": name, "latitude": latitude, "longitude": longitude, "subtype": subtype,
        "details": {k: str(v) for k, v in (details or {}).items() if v not in (None, "", [])},
        "url": safe_link(url), "note": note, "source": source, "seen_at": seen_at, "heading": heading,
        "stream": safe_link(stream),
    }
    if path:
        item["path"] = path
    return item


def saved_json(name: str, max_age: timedelta, make):
    """Reuse a file saved earlier if it is new enough, and else make it again.

    If making it fails, an old file is better than nothing.
    """
    path = CACHE / f"{name}.json"
    age = datetime.now().timestamp() - path.stat().st_mtime if path.exists() else None
    if age is not None and age < max_age.total_seconds():
        return json.loads(path.read_text(encoding="utf-8"))
    try:
        value = make()
    except Exception:
        if age is None:
            raise
        return json.loads(path.read_text(encoding="utf-8"))
    CACHE.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(value), encoding="utf-8")
    part.replace(path)
    return value


class Layer(ABC):
    name: str
    title: str
    group: str
    source: str
    about = ""
    refresh_every = timedelta(minutes=15)
    drop_after: timedelta | None = None  # when old items would mislead, as with aircraft
    key: str | None = None  # the name of a free key this layer needs
    key_url = ""

    def __init__(self) -> None:
        self.items: list[dict] = []
        self.last_success: datetime | None = None
        self.last_error: str | None = None
        self.looked_at = ""
        self.partial = ""  # what went wrong when only some of a layer arrived
        self._failures = 0
        self._next = datetime.min.replace(tzinfo=UTC)
        self._busy = False
        self._lock = Lock()

    @abstractmethod
    def fetch(self) -> list[dict]:
        """Get the newest items, or raise an error."""

    @property
    def needs_key(self) -> bool:
        return bool(self.key) and not os.environ.get(self.key)

    def refresh(self) -> None:
        self.partial = ""
        try:
            items = self.fetch()
        except Exception as error:  # one broken source must not stop the rest
            self.last_error = f"{type(error).__name__}: {error}"[:300]
            self._failures += 1
            # Wait twice as long after every failure, so a struggling service gets a rest.
            wait = min(FIRST_RETRY * 2 ** min(self._failures, 10), max(self.refresh_every, timedelta(hours=1)))
        else:
            self.items, self.last_error, self._failures = items, None, 0
            self.last_success = datetime.now(UTC)
            wait = self.refresh_every
        self._next = datetime.now(UTC) + wait

    def refresh_if_due(self, wait: bool = False) -> None:
        with self._lock:
            if self._busy or self.needs_key or datetime.now(UTC) < self._next:
                return
            self._busy = True

        def work() -> None:
            try:
                self.refresh()
            finally:
                self._busy = False

        if wait:
            work()
        else:
            Thread(target=work, daemon=True).start()

    def current(self, now: datetime | None = None) -> list[dict]:
        now = now or datetime.now(UTC)
        if self.drop_after and self.last_success and now - self.last_success > self.drop_after:
            return []
        return self.items

    def status(self, now: datetime | None = None) -> str:
        now = now or datetime.now(UTC)
        if self.needs_key:
            return "needs key"
        if self.last_success is None:
            return "no data" if self.last_error else "loading"
        return "stale" if self.last_error and now - self.last_success > self.refresh_every * 2 else "fresh"

    def describe(self) -> dict:
        return {"name": self.name, "title": self.title, "group": self.group, "source": self.source,
                "about": self.about, "status": self.status(), "last_success": self.last_success,
                "last_error": self.last_error, "partial": self.partial, "looked_at": self.looked_at,
                "count": len(self.current()) if self.last_success else None,
                "key": self.key, "key_url": self.key_url, "refresh_seconds": self.refresh_every.total_seconds()}


class SavedLayer(Layer):
    """Things that do not move, read from data/reference."""

    refresh_every = timedelta(days=1)

    def __init__(self, name: str, title: str, group: str, source: str, about: str = "") -> None:
        self.name, self.title, self.group, self.source, self.about = name, title, group, source, about
        super().__init__()
        rows = json.loads((REFERENCE / f"{name}.json").read_text(encoding="utf-8"))
        self.items = [{"source": source, "seen_at": None, "heading": None, "stream": "", **row} for row in rows]
        self.last_success = datetime.now(UTC)

    def fetch(self) -> list[dict]:
        return self.items

    def refresh_if_due(self, wait: bool = False) -> None:
        """Nothing to do: the file does not change while proofmap runs."""
