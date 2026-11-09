from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck


class FuelTypeCheck(PreferenceCheck):
    """Penalise listings whose fuel type isn't the one the user prefers."""

    PENALTY = 5

    def _wanted(self, prefs):
        return self.fuel_category(prefs.fuel_type)

    def _actual(self, listing):
        return self.fuel_category(listing.fuel_type)

    def _compare(self, wanted, actual):
        if actual != wanted:
            flag = f"Fuel type is {actual}, you prefer {wanted}"
            return PenaltyResult(self._name, self.PENALTY, flag, None, True)
        return PenaltyResult(self._name, 0, None, None, True)

    @staticmethod
    def fuel_category(fuel_type: str) -> str:
        """Group fuel descriptions: 'petrol-electric' -> 'hybrid', 'Petrol' -> 'petrol'."""
        if not fuel_type:
            return None
        fuel_type = fuel_type.lower()
        is_electric = "electric" in fuel_type
        if "hybrid" in fuel_type or (is_electric and ("petrol" in fuel_type or "diesel" in fuel_type)):
            return "hybrid"
        if is_electric:
            return "electric"
        if "diesel" in fuel_type:
            return "diesel"
        if "petrol" in fuel_type:
            return "petrol"
        return fuel_type
    