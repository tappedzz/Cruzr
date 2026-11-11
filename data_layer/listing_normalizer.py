"""
listing_normalizer.py

ListingNormalizer («abstract») and its two children, CarousellNormalizer and
SgcarmartNormalizer. They share one file because they are one family: the parent
and the classes that inherit from it.
"""

import hashlib
import re
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from schemas import PLATFORM_FIELD_MAP     # the children use it to know their field map


class ListingNormalizer(ABC):
    """Turns one raw web-scraped listing into the standard listing shape.

    S - Single Responsibility: one job, raw listing in, standard listing out.
        It never loads or saves anything. The protected helpers (_to_number,
        _parse_coe_months, ...) all serve that one job.
    O - Open/Closed: each platform's quirks live in its own subclass instead of
        an `if platform == ...` branch. A new platform = a new subclass; this
        class and the existing subclasses are not edited.
    L - Liskov Substitution: every subclass returns the same listing shape, so
        ListingRepository uses any of them the same way.
    """

    def __init__(self, platform: str, field_map: dict):
        self._platform = platform
        self._field_map = field_map     # which raw key holds which field, per platform

    def normalize_all(self, raws: list[dict]) -> list[dict]:
        return [self.normalize(raw) for raw in raws]

    def normalize(self, raw: dict) -> dict:
        """Template Method: the steps are fixed here once. The only step that
        differs between platforms is _build_description(), which subclasses fill in."""
        m = self._field_map
        listing = {key: raw.get(key) for key in [
            "make", "model", "transmission", "description", "url"
        ]}
        listing["description"] = self._build_description(raw)
        listing["platform"] = self._platform
        listing["id"] = self._make_id(raw.get("url"))
        listing["title"] = raw.get(m["title"])
        listing["car_type"] = raw.get(m["car_type"]) if m["car_type"] else None
        listing["price"] = self._to_number(raw.get(m["price"]))
        listing["mileage_km"] = self._to_number(raw.get(m["mileage_km"]))
        listing["reg_date"] = self._parse_reg_date(raw)
        listing["coe_left_months"] = self._parse_coe_months(raw.get(m["coe_left_months"]))
        listing["depreciation_yr"] = self._to_number(raw.get(m["depreciation_yr"]))
        listing["owners"] = self._to_number(raw.get(m["owners"]))
        listing["fuel_type"] = self._normalize_fuel_type(raw.get(m["fuel_type"]))
        listing["image_url"] = self._image_url(raw) #new field for image url
        return listing

    @abstractmethod
    def _build_description(self, raw: dict) -> str | None:
        """The platform-specific rule: how the description text is built.
        May be None when the listing has no description."""

    @abstractmethod
    def _image_url(self, raw: dict) -> str | None:
        """The platform-specific rule: where the listing's main photo URL is.
        None when the listing has no photo."""

    # ------------------------------------------------------------------
    # Protected helpers shared by every platform
    # ------------------------------------------------------------------
    def _make_id(self, url: str) -> str:
        return hashlib.md5(url.strip().encode("utf-8")).hexdigest()[:16]

    def _is_missing(self, text: Any) -> bool:
        """
        returns True if (null, "N.A." or "")
        """
        return text is None or str(text).strip().lower() in ['', 'n.a.']

    def _to_number(self, text: str) -> float | None:
        """Extract first number from scraped text
        '16,700km' -> 16700.0
        'S$179,988' -> 179988.0
        "108,000 km (10.9k /yr)" -> 108000.0
        Parenthesis content is ignored (sgcarmart edge case)
        """
        if self._is_missing(text):
            return None
        cleaned = re.sub(r'\([^)]*\)', '', str(text))  # drop e.g. '(10.9k /yr)'
        cleaned = re.sub(r'[^\d.]', '', cleaned)       # keep digits and dots only
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _normalize_fuel_type(self, value: Any) -> str | None:
        """Normalize platform fuel values to 'Petrol', 'Diesel', 'Electric' or 'Hybrid'.
        carousell: {'propellant': 'Petrol-Electric'} -> 'Hybrid'
        sgcarmart: 'Diesel (Euro 5 Engine and Above)' -> 'Diesel'
        """
        if isinstance(value, dict):
            value = value.get("propellant")
        if self._is_missing(value):
            return None
        fuel = str(value).lower()
        if "hybrid" in fuel or ("electric" in fuel and "petrol" in fuel) \
                or ("electric" in fuel and "diesel" in fuel):
            return "Hybrid"
        if "electric" in fuel:
            return "Electric"
        if "diesel" in fuel:
            return "Diesel"
        if "petrol" in fuel:
            return "Petrol"
        return None

    def _parse_reg_date(self, raw: dict) -> str | None:
        """Normalize reg_date
        '19-Aug-2024' -> '19 Aug 2024'
        '23 May 2017' -> '23 May 2017' (unchanged)
        """
        text = raw.get("reg_date")
        if self._is_missing(text):
            return None
        for fmt in ('%d %b %Y', '%d-%b-%Y'):
            try:
                return datetime.strptime(str(text).strip(), fmt).strftime('%d %b %Y')
            except ValueError:
                continue
        return None

    def _parse_coe_months(self, text: str) -> int | None:
        """Parse coe_left into total months remaining (days ignored).
        '7yrs 10mths 20days COE left' -> 94   (sgcarmart)
        '10yrs  COE left'             -> 120  (years only)
        '11mths 26days COE left'      -> 11   (no years)
        '3 years left'                -> 36   (carousell)
        None if missing or no year/month part found."""
        if self._is_missing(text):
            return None
        months = 0
        found = False
        # regex obtains the numbers preceding 'y', 'm', 'd'
        for value, unit in re.findall(r'(\d+)\s*(yrs?|years?|mths?|months?|days?)',
                                      str(text).lower()):
            found = True
            if unit[0] == 'y':
                months += int(value) * 12
            elif unit[0] == 'm':
                months += int(value)
            # 'd' days ignored
        return months if found else None


class CarousellNormalizer(ListingNormalizer):
    """Inherits ListingNormalizer (UML: inheritance arrow).

    O - Open/Closed: Carousell's rule lives here, so the base class has no
        `if platform == "carousell"` branch.
    L - Liskov Substitution: used anywhere a ListingNormalizer is expected.
    """

    def __init__(self):
        super().__init__("carousell", PLATFORM_FIELD_MAP["carousell"])

    def _build_description(self, raw: dict) -> str | None:
        return raw.get("description")      # carousell: used as it is

    def _image_url(self, raw: dict) -> str | None:
        photos = raw.get("photos") or []
        return photos[0] if photos else None 


class SgcarmartNormalizer(ListingNormalizer):
    """Inherits ListingNormalizer (UML: inheritance arrow).

    O - Open/Closed: sgcarmart's rule lives here, not in an if-branch elsewhere.
    L - Liskov Substitution: used anywhere a ListingNormalizer is expected.
    """

    def __init__(self):
        super().__init__("sgcarmart", PLATFORM_FIELD_MAP["sgcarmart"])

    def _build_description(self, raw: dict) -> str | None:
        """Append sgcarmart's features and accessories to the description."""
        return " ".join(part for part in (
            raw.get("description"), raw.get("features"), raw.get("accessories")
        ) if part)
    def _image_url(self, raw: dict) -> str | None:
        url = raw.get("image")
        return None if self._is_missing(url) else url 