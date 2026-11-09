from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class MileageCheck(PreferenceCheck):
    """Penalise listings with more mileage than the user's maximum."""

    PENALTY_PER_PCT = 0.5   # 10% over -> 5, 30%+ over -> 15
    MAX_PENALTY = 15

    def _wanted(self, prefs):
        return prefs.max_mileage

    def _actual(self, listing):
        return listing.mileage_km

    def _compare(self, wanted, actual):
        over = self._percent_over(actual, wanted)
        if over == 0:
            return PenaltyResult(self._name, 0, None, None, True)
        penalty = min(over * self.PENALTY_PER_PCT, self.MAX_PENALTY)
        flag = f"Mileage {actual:,.0f} km is {over:.0f}% above your {wanted:,.0f} km maximum"
        return PenaltyResult(self._name, penalty, flag, None, True)
    