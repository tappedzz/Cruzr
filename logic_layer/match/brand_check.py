from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class BrandCheck(PreferenceCheck):
    """Penalise listings that aren't the brand the user prefers."""

    PENALTY = 5

    def _wanted(self, prefs):
        return prefs.brand

    def _actual(self, listing):
        brand = listing.brand
        if brand is None:
            return None
        # The model is included so a preference like "corolla" still matches
        return brand, f"{brand} {listing.model or ''}".lower()

    def _compare(self, wanted, actual):
        brand, make_and_model = actual
        if wanted not in make_and_model and brand not in wanted:
            flag = f"Brand is {brand}, you prefer {wanted}"
            return PenaltyResult(self._name, self.PENALTY, flag, None, True)
        return PenaltyResult(self._name, 0, None, None, True)