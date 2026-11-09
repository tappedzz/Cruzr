from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class TransmissionCheck(PreferenceCheck):
    """Penalise listings whose transmission isn't the one the user prefers."""

    PENALTY = 10

    def _wanted(self, prefs):
        return prefs.transmission

    def _actual(self, listing):
        return listing.transmission

    def _compare(self, wanted, actual):
        if actual != wanted:
            flag = f"Transmission is {actual}, you prefer {wanted}"
            return PenaltyResult(self._name, self.PENALTY, flag, None, True)
        return PenaltyResult(self._name, 0, None, None, True)
    