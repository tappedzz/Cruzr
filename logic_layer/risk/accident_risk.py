from logic_layer.risk.risk_factor import RiskFactor


class AccidentRisk(RiskFactor):
    """Add risk when the listing confirms an accident history."""

    ACCIDENT_RISK = 35

    def assess(self, listing, today=None):
        if listing.accident_history is True:
            return self._item(self.ACCIDENT_RISK, "Accident history")
        return self._item(0, "No confirmed accident history")