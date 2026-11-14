from datetime import date, datetime

from logic_layer.serialisable import Serialisable


class CarListing(Serialisable):
    """One car listing (scraped data, optionally merged with the AI assessment).

    Wraps the raw listing dict and exposes cleaned-up, read-only fields, so the
    business rules never dig through dict keys themselves.
    Every property returns None when the listing does not state that field.
    """

    REG_DATE_FORMAT = "%d %b %Y"   # '28 Jul 2020', as normalised by data_manager

    def __init__(self, data: dict):
        self.__data = dict(data or {})

    # ---- fields read straight from the listing ----

    @property
    def id(self) -> str:
        return self.__data.get("id")

    @property
    def price(self) -> float:
        return self.__data.get("price")

    @property
    def mileage_km(self) -> float:
        return self.__data.get("mileage_km")

    @property
    def car_type(self) -> str:
        return self.__data.get("car_type")

    @property
    def seats(self) -> int:
        return self.__data.get("seats")

    @property
    def accident_history(self) -> bool:
        return self.__data.get("accident_history")

    @property
    def service_records(self) -> str:
        return self.__data.get("service_records")

    @property
    def model(self) -> str:
        return self.__data.get("model")

    @property
    def coe_left_months(self) -> int:
        return self.__data.get("coe_left_months")

    # ---- fields that need cleaning up first ----

    @property
    def reg_year(self) -> int:
        """Registration year, used as the manufacturing year."""
        reg_date = self.__reg_date()
        return reg_date.year if reg_date else None

    @property
    def coe_years(self) -> float:
        months = self.__data.get("coe_left_months")
        return months / 12 if months is not None else None

    @property
    def transmission(self) -> str:
        """'Auto' / 'Automatic' -> 'auto', 'Manual' -> 'manual'."""
        transmission = self.__data.get("transmission")
        if not isinstance(transmission, str):
            return None
        transmission = transmission.lower()
        if "auto" in transmission:
            return "auto"
        if "manual" in transmission:
            return "manual"
        return None

    @property
    def fuel_type(self) -> str:
        """Carousell gives the whole specifications dict, so read 'propellant' from it."""
        fuel_type = self.__data.get("fuel_type")
        if isinstance(fuel_type, dict):
            fuel_type = fuel_type.get("propellant")
        return fuel_type.lower() if isinstance(fuel_type, str) else None

    @property
    def owners(self) -> int:
        """Scraped owner count first, AI-extracted count as a fallback."""
        owners = self.__data.get("owners")
        if owners is None:
            owners = self.__data.get("num_owners")
        return int(owners) if owners is not None else None

    @property
    def brand(self) -> str:
        make = self.__data.get("make")
        return make.lower() if isinstance(make, str) else None

    # ---- calculations ----

    def age_years(self, today: date = None) -> float:
        """Years since registration. `today` can be fixed for repeatable tests."""
        reg_date = self.__reg_date()
        if reg_date is None:
            return None
        today = today or date.today()
        return max((today - reg_date).days / 365.25, 0)

    def km_per_year(self, today: date = None) -> float:
        age = self.age_years(today)
        if self.mileage_km is None or age is None:
            return None
        return self.mileage_km / max(age, 1)

    def merge_assessment(self, assessment: dict) -> "CarListing":
        """Fill gaps from the AI assessment without overwriting real scraped data."""
        record = dict(self.__data)
        for key, value in (assessment or {}).items():
            if key != "id" and record.get(key) is None:
                record[key] = value
        return CarListing(record)

    def to_dict(self) -> dict:
        """A copy of the raw listing, so callers can't change this object's data."""
        return dict(self.__data)
    
    def __reg_date(self) -> date:
        try:
            return datetime.strptime(self.__data.get("reg_date"), self.REG_DATE_FORMAT).date()
        except (TypeError, ValueError):
            return None