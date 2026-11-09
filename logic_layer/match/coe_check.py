from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class CoeCheck(PreferenceCheck):
    """Penalise listings with less COE left than the user's minimum."""

    PENALTY_PER_YEAR = 4
    MAX_PENALTY = 20

    def _wanted(self, prefs):
        return prefs.min_coe_years

    def _actual(self, listing):
        return listing.coe_years

    def _compare(self, wanted, actual):
        short = wanted - actual
        if short <= 0:
            return PenaltyResult(self._name, 0, None, None, True)
        penalty = min(short * self.PENALTY_PER_YEAR, self.MAX_PENALTY)
        flag = f"COE {short:.1f} years short of your {wanted}-year minimum"
        return PenaltyResult(self._name, penalty, flag, None, True)
    