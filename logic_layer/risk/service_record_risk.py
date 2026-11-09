from logic_layer.risk.risk_factor import RiskFactor


class ServiceRecordRisk(RiskFactor):
    """Add risk for missing or partial servicing records."""

    NO_RECORD_RISK = 20
    PARTIAL_RISK = 7
    UNKNOWN_RISK = 10.0   # half of NO_RECORD_RISK

    def assess(self, listing, today=None):
        records = listing.service_records
        if records == "none":
            return self._item(self.NO_RECORD_RISK, "No servicing records")
        if records == "partial":
            return self._item(self.PARTIAL_RISK, "Only partial servicing records")
        if records is None:
            return self._item(self.UNKNOWN_RISK, "Service records not stated", unknown=True)
        return self._item(0, "Full servicing records")