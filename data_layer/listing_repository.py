"""
listing_repository.py

ListingRepository: where the car listings come from.
"""

import random
from typing import Callable

from data_layer.datastore import DataStore
from data_layer.listing_normalizer import (
    CarousellNormalizer,
    ListingNormalizer,
    SgcarmartNormalizer,
)
from shared.errors import PersistenceError, StartupError


class ListingRepository:
    """Gives the app the car listings: from the saved aggregated file if it
    exists, otherwise built from the platform files and then saved.

    S - Single Responsibility: only decides where listings come from and answers
        simple questions about them. Reading files is the DataStore's job and
        cleaning one listing is the normalizer's job.
    D - Dependency Inversion: the store is handed in (UML aggregation, "store 1")
        and used only through the DataStore interface. The app decides whether it
        is JSON, a database, or a fake for tests.
    O - Open/Closed: platform differences are inside the normalizer subclasses,
        so there is no `if platform == ...` here. A new platform is a new
        subclass plus one entry in __normalizers below.
    Composition (UML filled diamond, "normalizers 1..*"): this class creates and
        owns its normalizers, so they live and die with it.
    """

    AGGREGATED_PATH = "data/aggregated_listings.json"

    def __init__(self, store: DataStore, sources: dict[str, str]):
        self.__store = store                      # shared with ResultRepository by the app
        self.__sources = sources                  # {"carousell": "path.json", ...}
        self.__normalizers: dict[str, ListingNormalizer] = {
            "carousell": CarousellNormalizer(),
            "sgcarmart": SgcarmartNormalizer(),
        }
        self.__cache: list[dict] | None = None    # listings already loaded this run

    def load_listings(self) -> list[dict]:
        if not self.__cache:
            self.__cache = self.__read_cache() or self.__rebuild_cache()
        return self.__cache

    def get_unique_brands(self) -> list[str]:
        """Return a sorted list of unique car brands found in the listings."""
        brands = set()
        for listing in self.load_listings():
            make = listing.get("make")
            if make:
                brands.add(make.strip())
        return sorted(brands)

    def query(self, filter_fn: Callable[[dict], bool]) -> list[dict]:
        """Return the listings for which filter_fn(listing) is True."""
        return [listing for listing in self.load_listings() if filter_fn(listing)]

    def __read_cache(self) -> list[dict] | None:
        """The saved aggregated file, or None when there is nothing usable."""
        cached = self.__store.load(self.AGGREGATED_PATH)
        return cached if isinstance(cached, list) and cached else None

    def __rebuild_cache(self) -> list[dict]:
        """Build the aggregated listings from the platform files, shuffle them
        and save them so the next run can skip this work."""
        listings = []
        for platform, path in self.__sources.items():
            normalizer = self.__normalizers.get(platform)
            if normalizer is None:
                raise StartupError(
                    f"Unknown listing source '{platform}'. "
                    f"Known platforms: {', '.join(sorted(self.__normalizers))}."
                )
            raws = self.__store.load(path)
            if isinstance(raws, list):
                listings += normalizer.normalize_all(raws)
        if not listings:
            raise StartupError(
                "No car listings found. Scrape some first:\n"
                "  python scripts/scrape_carousell.py 50\n"
                "  python scripts/scrape_sgcarmart.py 50"
            )
        random.shuffle(listings)
        try:
            self.__store.save(listings, self.AGGREGATED_PATH)
        except PersistenceError:
            # Fail to cache; simply rebuild when needed
            pass
        return listings
