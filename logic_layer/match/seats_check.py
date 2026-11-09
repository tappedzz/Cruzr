from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class SeatsCheck(PreferenceCheck):
    """Penalise listings with fewer seats than the user needs."""

    PENALTY = 20

    def _wanted(self, prefs):
        return prefs.seats

    def _actual(self, listing):
        return listing.seats

    def _compare(self, wanted, actual):
        if actual < wanted:
            flag = f"Only {actual} seats, you need {wanted}"
            return PenaltyResult(self._name, self.PENALTY, flag, None, True)
        return PenaltyResult(self._name, 0, None, None, True)