from abc import ABC, abstractmethod
from typing import Any

from logic_layer.match.penalty_result import PenaltyResult
from shared.car_listing import CarListing
from shared.user_preferences import UserPreferences


class PreferenceCheck(ABC):
    """Abstract base for one user-preference rule.

    check() holds the steps every rule shares (template method):
      no preference         -> no penalty
      listing missing data  -> unknown (never penalised directly)
      otherwise             -> the subclass's own _compare()
    """

    def __init__(self, name: str, field_label: str):
        self._name = name
        self._field_label = field_label

    def check(self, listing: CarListing, prefs: UserPreferences) -> PenaltyResult:
        wanted = self._wanted(prefs)
        if wanted is None:
            return PenaltyResult.no_preference(self._name)
        actual = self._actual(listing)
        if actual is None:
            return PenaltyResult.unknown(self._name, self._field_label)
        return self._compare(wanted, actual)

    @abstractmethod
    def _wanted(self, prefs: UserPreferences) -> Any:
        """What the user asked for, or None for no preference."""

    @abstractmethod
    def _actual(self, listing: CarListing) -> Any:
        """What the listing has, or None if it doesn't say."""

    @abstractmethod
    def _compare(self, wanted: Any, actual: Any) -> PenaltyResult:
        """Score the listing against the preference."""

    @staticmethod
    def _percent_over(value: float, limit: float) -> float:
        if not limit:
            return 0
        return max((value - limit) / limit * 100, 0)
    