from logic_layer.confidence_result import ConfidenceResult

class ConfidenceCalculator:
    """Calculates confidence score based on missing data fields."""
    
    WEIGHTS = {
        "accident_history": 15, "service_records": 15, "coe_left_months": 10,
        "mileage_km": 10, "reg_date": 5, "owners": 10,
        "price": 5, "transmission": 5, "fuel_type": 5,
        "seats": 10, "car_type": 10,
    }
    HIGH_MIN = 70
    MEDIUM_MIN = 50

    def calculate(self, listing: dict) -> ConfidenceResult:
        total = 100
        breakdown = []

        for field, weight in self.WEIGHTS.items():
            # Use getattr/list comprehension to handle the 'owners' fallback logic
            if field == "owners":
                value = listing.get("owners")
                if value is None:
                    value = listing.get("num_owners")
            else:
                value = listing.get(field)
                
            verified = value is not None

            if not verified:
                total -= weight

            breakdown.append({
                "field": field,
                "weight": weight,
                "verified": verified,
            })

        score = max(total, 0)
        return ConfidenceResult(
            score=score,
            band=self._band(score),
            breakdown=breakdown
        )

    def _band(self, score: int) -> str:
        if score >= self.HIGH_MIN:
            return "High"
        if score >= self.MEDIUM_MIN:
            return "Medium"
        return "Low"