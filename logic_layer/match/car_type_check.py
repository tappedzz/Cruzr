from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class CarTypeCheck(PreferenceCheck):
    """Penalise listings that aren't one of the car types the user picked."""

    PENALTY = 10

    def _wanted(self, prefs):
        return prefs.car_types

    def _actual(self, listing):
        car_type = listing.car_type
        return car_type.lower() if isinstance(car_type, str) else None

    def _compare(self, wanted, actual):
        if not any(self.__squash(w) in self.__squash(actual) for w in wanted):
            flag = f"Car type is {actual}, you want {', '.join(wanted)}"
            return PenaltyResult(self._name, self.PENALTY, flag, None, True)
        return PenaltyResult(self._name, 0, None, None, True)

    @staticmethod
    def __squash(text: str) -> str:
        """'Sports Car' / 'sports-car' -> 'sportscar', so spacing doesn't matter."""
        return text.lower().replace(" ", "").replace("-", "")
    