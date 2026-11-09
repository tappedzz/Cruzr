from logic_layer.Insurance.insurance_rule import InsuranceRule
from logic_layer.Insurance.insurance_recommendation import InsuranceRecommendation

class HighValueRule(InsuranceRule):
    PRICE_MIN = 80000

    def applies(self, listing) -> bool:
        return getattr(listing, "price", 0) >= self.PRICE_MIN

    def recommend(self, listing) -> InsuranceRecommendation:
        return InsuranceRecommendation(
            coverage="comprehensive",
            reasons=["Consider comprehensive coverage because the car's listed price is relatively high."],
            alternatives=["third_party_fire_theft", "third_party_only"],
            premium_estimate_sgd=None,
            premium_status="quote_required"
        )