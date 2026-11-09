from logic_layer.match.brand_check import BrandCheck
from logic_layer.match.budget_check import BudgetCheck
from logic_layer.match.car_type_check import CarTypeCheck
from logic_layer.match.coe_check import CoeCheck
from logic_layer.match.fuel_type_check import FuelTypeCheck
from logic_layer.match.match_result import MatchResult
from logic_layer.match.mileage_check import MileageCheck
from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck
from logic_layer.match.seats_check import SeatsCheck
from logic_layer.match.transmission_check import TransmissionCheck
from logic_layer.match.year_check import YearCheck
from shared.car_listing import CarListing
from shared.user_preferences import UserPreferences


class PreferenceMatcher:
    """Runs every preference check on a listing and builds the MatchResult.

    The checks are passed in (aggregation), so a new rule can be added
    without changing this class (Open/Closed).
    """

    UNKNOWN_PENALTY_MAX = 15

    def __init__(self, checks: list[PreferenceCheck] = None):
        if checks is None:
            checks = PreferenceMatcher.default_checks()
        self.__checks = list(checks)

    def match(self, listing: CarListing, prefs: UserPreferences) -> MatchResult:
        penalties = [check.check(listing, prefs) for check in self.__checks]
        unknown_count = sum(1 for p in penalties if p.is_unknown)
        unknown_penalty = min(unknown_count * PenaltyResult.UNKNOWN_PENALTY, self.UNKNOWN_PENALTY_MAX)
        return MatchResult(penalties, unknown_penalty)

    @staticmethod
    def default_checks() -> list[PreferenceCheck]:
        return [
            BudgetCheck("Budget", "price"),
            CoeCheck("Coe", "COE left"),
            MileageCheck("Mileage", "mileage"),
            YearCheck("Year", "registration year"),
            TransmissionCheck("Transmission", "transmission"),
            CarTypeCheck("Car Type", "car type"),
            FuelTypeCheck("Fuel Type", "fuel type"),
            BrandCheck("Brand", "brand"),
            SeatsCheck("Seats", "seats"),
        ]