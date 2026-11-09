from logic_layer.risk.risk_factor import RiskFactor


class CarAgeRisk(RiskFactor):
    """Add risk as the car gets older."""

    RISK_PER_YEAR = 1.5   # 4 years old -> 6, 10+ years old -> 15
    MAX_RISK = 15
    UNKNOWN_RISK = 7.5    # half of MAX_RISK

    def assess(self, listing, today=None):
        age = listing.age_years(today)
        if age is None:
            return self._item(self.UNKNOWN_RISK, "Registration date not stated", unknown=True)
        full_years = int(age)
        points = min(full_years * self.RISK_PER_YEAR, self.MAX_RISK)
        if points == int(points):   # show 6 instead of 6.0
            points = int(points)
        if points == 0:
            return self._item(0, "Under 1 year old")
        return self._item(points, f"Car is {full_years} years old")

    