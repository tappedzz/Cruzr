from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class YearCheck(PreferenceCheck):
    """Penalise listings registered before the user's minimum year."""

    PENALTY_PER_YEAR = 3
    MAX_PENALTY = 10

    def _wanted(self, prefs):
        return prefs.min_year

    def _actual(self, listing):
        return listing.reg_year

    def _compare(self, wanted, actual):
        years_older = wanted - actual
        if years_older <= 0:
            return PenaltyResult(self._name, 0, None, None, True)
        penalty = min(years_older * self.PENALTY_PER_YEAR, self.MAX_PENALTY)
        flag = f"Registered {actual}, {years_older} years older than your {wanted} minimum"
        return PenaltyResult(self._name, penalty, flag, None, True)
    