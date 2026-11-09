from logic_layer.risk.risk_factor import RiskFactor


class OwnersRisk(RiskFactor):
    """Add risk when the car has had many previous owners."""

    MULTIPLE_OWNERS_MIN = 3
    MULTIPLE_OWNERS_RISK = 10
    UNKNOWN_RISK = 5.0   # half of MULTIPLE_OWNERS_RISK

    def assess(self, listing, today=None):
        owners = listing.owners
        if owners is None:
            return self._item(self.UNKNOWN_RISK, "Owner count not stated", unknown=True)
        if owners >= self.MULTIPLE_OWNERS_MIN:
            return self._item(self.MULTIPLE_OWNERS_RISK, f"{owners} previous owners")
        return self._item(0, f"{owners} previous owner(s)")