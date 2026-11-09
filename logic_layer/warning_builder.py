from logic_layer.match.match_result import MatchResult
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.confidence_result import ConfidenceResult

class WarningBuilder:
    """Builds a list of warning strings based on match, risk, and confidence results."""
    
    FLAG_TAGS = {
        "Transmission": "Transmission mismatch", "Fuel type": "Fuel type mismatch",
        "Car type": "Car type mismatch", "Brand": "Brand mismatch",
        "COE": "Short COE", "Only": "Too few seats",
        "Above budget": "Above budget", "Well above budget": "Well above budget",
        "Mileage": "Mileage above your maximum",
        "Registered": "Below minimum manufacturing year",
    }
    
    LOW_CONFIDENCE_MSG = "Low confidence: key data missing"
    CONFIDENCE_MEDIUM_MIN = 50

    def _tag_for(self, flag: str) -> str:
        for prefix, tag in self.FLAG_TAGS.items():
            if flag.startswith(prefix):
                return tag
        return None

    def build(self, match: MatchResult, risk: RiskAssessment, confidence: ConfidenceResult) -> list[str]:
        warnings = []

        # Extract flags from the teammate's MatchResult object
        # (Assuming MatchResult has a .flags property. If it uses .breakdown, we can adjust this)
        if hasattr(match, 'flags'):
            for flag in match.flags:
                for prefix, tag in self.FLAG_TAGS.items():
                    if flag.startswith(prefix):
                        warnings.append(tag)
        else:
            for item in match.breakdown:
                flag = item.get("flag")
                if flag:
                    for prefix, tag in self.FLAG_TAGS.items():
                        if flag.startswith(prefix):
                            warnings.append(tag)

        # Add risk reasons
        warnings.extend(risk.reasons)

        # Add low confidence warning
        if confidence.score < self.CONFIDENCE_MEDIUM_MIN:
            warnings.append(self.LOW_CONFIDENCE_MSG)

        return warnings