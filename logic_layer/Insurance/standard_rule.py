from logic_layer.Insurance.insurance_rule import InsuranceRule
from logic_layer.Insurance.insurance_recommendation import InsuranceRecommendation

class StandardRule(InsuranceRule):
    def applies(self, listing) -> bool:
        return True # Catch-all

    def recommend(self, listing) -> InsuranceRecommendation:
        return InsuranceRecommendation(
            coverage="third_party_fire_theft",
            reasons=["Consider TPFT as a middle-ground option. Compare its quote and policy benefits against comprehensive coverage before deciding."],
            alternatives=["comprehensive", "third_party_only"],
            premium_estimate_sgd=None,
            premium_status="quote_required"
        )