from logic_layer.insurance.insurance_rule import InsuranceRule
from logic_layer.insurance.insurance_recommendation import InsuranceRecommendation
from logic_layer.insurance.missing_data_rule import MissingDataRule
from logic_layer.insurance.high_value_rule import HighValueRule
from logic_layer.insurance.low_value_short_coe_rule import LowValueShortCoeRule
from logic_layer.insurance.standard_rule import StandardRule

class InsuranceAdvisor:
    """Evaluates a listing against a list of insurance rules (Strategy Pattern)."""

    def __init__(self, rules: list[InsuranceRule] = None):
        self._rules = rules if rules is not None else self.default_rules()
        
    def recommend(self, listing) -> InsuranceRecommendation:
        for rule in self._rules:
            if rule.applies(listing):
                return rule.recommend(listing)
        
        # Fallback safety net (should not be reached if StandardRule is in the list)
        return InsuranceRecommendation(
            coverage="third_party_fire_theft",
            reasons=["Defaulting to standard coverage."],
            alternatives=["comprehensive", "third_party_only"],
            premium_estimate_sgd=None,
            premium_status="quote_required"
        )

    @staticmethod
    def default_rules() -> list[InsuranceRule]:
        """Returns the ordered list of default rules.
        
        Order matters! MissingDataRule must be checked first, 
        and StandardRule (the catch-all) must be checked last.
        """
        return [
            MissingDataRule(),
            HighValueRule(),
            LowValueShortCoeRule(),
            StandardRule()
        ]