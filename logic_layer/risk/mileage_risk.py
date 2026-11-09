from logic_layer.risk.risk_factor import RiskFactor


class MileageRisk(RiskFactor):
    """Add risk for heavy use, measured in km per year."""

    HIGH_KM_PER_YEAR = 20_000
    HIGH_RISK = 20
    MEDIUM_KM_PER_YEAR = 15_000
    MEDIUM_RISK = 15
    UNKNOWN_RISK = 10.0   # half of HIGH_RISK

    def assess(self, listing, today=None):
        yearly_km = listing.km_per_year(today)
        if yearly_km is None:
            if listing.mileage_km is None:
                reason = "Mileage not stated"
            else:
                reason = "Km per year could not be worked out"
            return self._item(self.UNKNOWN_RISK, reason, unknown=True)
        if yearly_km > self.HIGH_KM_PER_YEAR:
            return self._item(self.HIGH_RISK, f"Very high mileage, about {yearly_km:,.0f} km per year")
        if yearly_km > self.MEDIUM_KM_PER_YEAR:
            return self._item(self.MEDIUM_RISK, f"Above-average mileage, about {yearly_km:,.0f} km per year")
        return self._item(0, f"About {yearly_km:,.0f} km/year")