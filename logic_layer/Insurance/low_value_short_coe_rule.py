from logic_layer.Insurance.insurance_rule import InsuranceRule
from logic_layer.Insurance.insurance_recommendation import InsuranceRecommendation

class LowValueShortCoeRule(InsuranceRule):
    PRICE_MAX = 20000
    COE_MAX_MONTHS = 24

    def applies(self, listing) -> bool:
        price = getattr(listing, "price", float('inf'))
        coe_left = getattr(listing, "coe_left_months", float('inf'))
        return price <= self.PRICE_MAX and coe_left <= self.COE_MAX_MONTHS

    def recommend(self, listing) -> InsuranceRecommendation:
        return InsuranceRecommendation(
            coverage="third_party_only",
            reasons=["Limited coverage may be worth considering because the car has a relatively low listed price and little COE remaining."],
            alternatives=["third_party_fire_theft", "comprehensive"],
            premium_estimate_sgd=None,
            premium_status="quote_required"
        )