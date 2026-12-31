"""Every layer, in the order the page shows them."""

from layers.aircraft import AircraftLayer, JammingLayer, Sky
from layers.base import Layer, SavedLayer, load_keys
from layers.conflict import Gdelt, GdeltLayer
from layers.figures import CountryLayer, CurrencyLayer, PriceLayer, SpaceWeatherLayer
from layers.headlines import DeathsLayer, HeadlineLayer, TelegramLayer
from layers.internet import CyberLayer, InternetLayer, RadarLayer
from layers.satellites import SatelliteLayer
from layers.ships import FishingLayer, ShipLayer
from layers.surroundings import (AirLayer, AirportLayer, DisasterLayer, DisplacedLayer, RadioLayer, ReceiverLayer)


def build_layers() -> dict[str, Layer]:
    load_keys()
    sky, gdelt, internet = Sky(), Gdelt(), InternetLayer()
    sites = "Infrastructure"
    layers = [
        AircraftLayer(sky), JammingLayer(sky), SatelliteLayer(), ShipLayer(), FishingLayer(),
        GdeltLayer(gdelt, "conflict", "Fighting and attacks", "Shootings, bombings, abductions and battles in the "
                   "news in the last three days. A computer reads the news, and makes mistakes.", {"conflict"}),
        GdeltLayer(gdelt, "protests", "Protests and strikes", "Demonstrations, strikes and riots in the news in the last "
                   "three days. A computer reads the news, and makes mistakes.", {"protests"}),
        GdeltLayer(gdelt, "crackdowns", "Arrests, threats and troop moves", "Arrests, bans, threats and shows of force in "
                   "the news in the last three days. A computer reads the news, and makes mistakes.",
                   {"crackdown", "threats", "military"}),
        HeadlineLayer(), TelegramLayer(), DeathsLayer(),
        internet, RadarLayer(), CyberLayer(),
        DisasterLayer(), AirLayer(), DisplacedLayer(),
        SavedLayer("water", "Lakes and dams to watch", "Nature and health", "World Monitor"),
        SavedLayer("power", "Power stations", sites, "World Resources Institute", "The list dates from about 2021."),
        SavedLayer("bases", "Military bases", sites, "World Monitor and ShadowBroker",
                   "Mostly foreign bases, from public lists. Some are unofficial or out of date."),
        AirportLayer(),
        SavedLayer("ports_and_mines", "Ports and mines", sites, "World Monitor and our own list"),
        SavedLayer("pipelines", "Oil and gas pipelines", sites, "World Monitor"),
        SavedLayer("cables", "Undersea internet cables", sites, "TeleGeography, through ShadowBroker"),
        SavedLayer("data_centres", "Data centres", sites, "ShadowBroker"),
        SavedLayer("tech_hubs", "Technology hubs", sites, "World Monitor"),
        RadioLayer(), ReceiverLayer(),
        SavedLayer("cameras", "Live cameras", "Listen and watch", "SkylineWebcams, through Osiris"),
        CountryLayer(gdelt, internet), CurrencyLayer(), PriceLayer(), SpaceWeatherLayer(),
    ]
    return {layer.name: layer for layer in layers}
