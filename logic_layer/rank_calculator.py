from logic_layer.rank_result import RankResult

class RankCalculator:
    """Calculates the final rank score of a listing."""
    
    MATCH_WEIGHT = 0.6
    RISK_WEIGHT = 0.4

    def rank(self, match_score: float, risk_score: int, confidence: int) -> RankResult:
        match_contribution = self.MATCH_WEIGHT * match_score
        risk_contribution = self.RISK_WEIGHT * (100 - risk_score)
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