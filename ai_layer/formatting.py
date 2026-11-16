DEFAULT_PROMPT_LISTING_FIELDS = [
    "id", "platform", "title", "make", "model", "car_type", "price",
    "mileage_km", "reg_date", "coe_left_months",
    "owners", "transmission", "fuel_type",
]
DEFAULT_DESCRIPTION_MAX_LEN = 800


class ListingFormatter:
    """Builds a compact listing block instead of a full JSON dump.

    Only relevant fields, nulls dropped, description truncated. The field
    list and description length are configurable (Open/Closed: change the
    formatter's output by editing its config, not its code).
    """

    def __init__(
        self,
        fields: list[str] | None = None,
        description_max_len: int = DEFAULT_DESCRIPTION_MAX_LEN,
    ):
        self.fields = fields if fields is not None else DEFAULT_PROMPT_LISTING_FIELDS
        self.description_max_len = description_max_len

    def format(self, listings: list[dict]) -> str:
        """Format every listing as one line of the prompt's listing block."""
        return "\n".join(self._format_listing(listing) for listing in listings)

    def _format_listing(self, listing: dict) -> str:
        parts = []
        for key in self.fields:
            value = listing.get(key)
            if value is None:
                parts.append(f"{key}=unknown")
                continue
            if key == "price":
                parts.append(f"price=SGD {value:,.0f}")
            else:
                parts.append(f"{key}={value}")

        description = listing.get("description")
        if description:
            desc = " ".join(str(description).split())  # collapse whitespace
            if len(desc) > self.description_max_len:
                desc = desc[:self.description_max_len].rstrip() + "..."
            parts.append(f"description={desc}")

        return "; ".join(parts)
