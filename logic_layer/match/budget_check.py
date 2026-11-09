from logic_layer.match.penalty_result import PenaltyResult
from logic_layer.match.preference_check import PreferenceCheck
from shared.car_listing import CarListing


class BudgetCheck(PreferenceCheck):
    """Penalise listings priced above the user's budget."""

    PENALTY_PER_PCT = 2.5        # 5% over -> 12.5, 10% over -> 25
    MAX_PENALTY = 25
    LABEL_TOLERANCE_PCT = 10     # more than 10% over -> "Well above budget"
    FILTER_TOLERANCE_PCT = 25    # before the AI call: drop listings more than 25% over

    def _wanted(self, prefs):
        return prefs.budget

    def _actual(self, listing):
        return listing.price

    def _compare(self, wanted, actual):
        budget, price = wanted, actual
        over = self._percent_over(price, budget)
        if over == 0:
            return PenaltyResult(self._name, 0, None, None, True)
        penalty = min(over * self.PENALTY_PER_PCT, self.MAX_PENALTY)
        label = "Above budget" if over <= self.LABEL_TOLERANCE_PCT else "Well above budget"
        flag = f"{label} by {over:.1f}% (S${price - budget:,.0f})"
        return PenaltyResult(self._name, penalty, flag, None, True)

    @staticmethod
    def filter_over_budget(listings: list[CarListing], budget: float) -> list[CarListing]:
        """Drop listings priced more than FILTER_TOLERANCE_PCT above the budget.
        Listings with an unknown price are kept."""
        if not budget:
            return listings
        limit = budget * (100 + BudgetCheck.FILTER_TOLERANCE_PCT) / 100
        return [listing for listing in listings
                if listing.price is None or listing.price <= limit]

