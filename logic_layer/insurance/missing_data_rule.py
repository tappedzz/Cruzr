from logic_layer.insurance.insurance_rule import InsuranceRule
from logic_layer.insurance.insurance_recommendation import InsuranceRecommendation

class MissingDataRule(InsuranceRule):
    def applies(self, listing) -> bool:
        price = getattr(listing, "price", None)
        coe_left = getattr(listing, "coe_left_months", None)
        return price is None or coe_left is None

    def recommend(self, listing) -> InsuranceRecommendation:
        return InsuranceRecommendation(
            coverage=None,
            reasons=["Insufficient car information to make a useful coverage recommendation."],
            alternatives=["comprehensive", "third_party_fire_theft", "third_party_only"],
            premium_estimate_sgd=None,
            premium_status="quote_required"
        )