"""Volcanoes in the region that often give off heat, so it is not called a fire.

The list comes from the Smithsonian Institution's Global Volcanism Program. A
circle is a rough guess at how far lava and hot rock reach.
"""

from dataclasses import dataclass

from core.places import km_between


@dataclass(frozen=True)
class Volcano:
    name: str
    country: str
    latitude: float
    longitude: float
    reach_km: float
    other_names: tuple[str, ...] = ()


VOLCANOES = [
    Volcano("Nyamulagira", "Democratic Republic of the Congo", -1.408, 29.200, 10, ("Nyamuragira",)),
    Volcano("Nyiragongo", "Democratic Republic of the Congo", -1.520, 29.250, 5),
    Volcano("Ol Doinyo Lengai", "Tanzania", -2.764, 35.914, 5, ("Oldoinyo Lengai",)),
    Volcano("Erta Ale", "Ethiopia", 13.600, 40.670, 12),
]


def volcano_at(latitude: float, longitude: float) -> Volcano | None:
    """The nearest volcano whose heat could reach this point."""
    near = [
        (km_between(latitude, longitude, v.latitude, v.longitude), v.name, v) for v in VOLCANOES
    ]
    near = [item for item in near if item[0] <= item[2].reach_km]
    return min(near)[2] if near else None


def volcano_named(text: str) -> Volcano | None:
    lowered = text.lower()
    return next((v for v in VOLCANOES
                 if any(name.lower() in lowered for name in (v.name, *v.other_names))), None)
