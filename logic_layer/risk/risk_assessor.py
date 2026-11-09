from datetime import date

from logic_layer.risk.accident_risk import AccidentRisk
from logic_layer.risk.car_age_risk import CarAgeRisk
from logic_layer.risk.mileage_risk import MileageRisk
from logic_layer.risk.owners_risk import OwnersRisk
from logic_layer.risk.risk_assessment import RiskAssessment
from logic_layer.risk.risk_factor import RiskFactor
from logic_layer.risk.service_record_risk import ServiceRecordRisk
from shared.car_listing import CarListing


class RiskAssessor:
    """Runs every risk factor on a listing and builds the RiskAssessment.

    The factors are passed in (aggregation), so a new rule can be added
    without changing this class (Open/Closed).
    """

    def __init__(self, factors: list[RiskFactor] = None):
        if factors is None:
            factors = RiskAssessor.default_factors()
        self.__factors = list(factors)

    def assess(self, listing: CarListing, today: date = None) -> RiskAssessment:
        return RiskAssessment([factor.assess(listing, today) for factor in self.__factors])

    @staticmethod
    def default_factors() -> list[RiskFactor]:
        return [
            AccidentRisk("Accident history"),
            ServiceRecordRisk("Service records"),
            MileageRisk("Mileage"),
            OwnersRisk("Previous owners"),
            CarAgeRisk("Car age"),
        ]

    