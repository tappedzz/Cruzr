from logic_layer.rank_result import RankResult

class RankCalculator:
    """Calculates the final rank score of a listing."""
    
    MATCH_WEIGHT = 0.6
    RISK_WEIGHT = 0.4

    # (match weight, risk weight) for each answer to the risk tolerance question.
    # A low tolerance puts more weight on safety, a high tolerance on fit.
    WEIGHTS_BY_RISK_TOLERANCE = {
        "low": (0.4, 0.6),
        "moderate": (MATCH_WEIGHT, RISK_WEIGHT),
        "high": (0.75, 0.25),
    }

    def rank(self, match_score: float, risk_score: float, confidence: int,
             risk_tolerance: str = None) -> RankResult:
        match_weight, risk_weight = self.WEIGHTS_BY_RISK_TOLERANCE.get(
            risk_tolerance, (self.MATCH_WEIGHT, self.RISK_WEIGHT)
        )
        match_contribution = match_weight * match_score
        risk_contribution = risk_weight * (100 - risk_score)
        confidence_multiplier = 0.5 + 0.5 * confidence / 100

        base_score = match_contribution + risk_contribution
        final_score = round(base_score * confidence_multiplier, 1)

        return RankResult(
            match_contribution=round(match_contribution, 1),
            risk_contribution=round(risk_contribution, 1),
            confidence_multiplier=round(confidence_multiplier, 3),
            base_score=round(base_score, 1),
            final_score=final_score
        )