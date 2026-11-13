"""Build the user-facing prompt sent to the LLM."""

BASE_PROMPT = "Recommend 1 to 10 cars from the available listings " \
              "that best matches the users preferences.\n\n"

ASSESSMENT_INSTRUCTIONS_TEMPLATE = (
    "For each recommended car, report these facts from its listing only:\n"
    "- accident_history: true if accidents/collision/crash damage are "
    "mentioned, false only if explicitly accident-free, else null.\n"
    "- service_records: 'full' for complete records, 'partial' for some "
    "servicing, 'none' only if explicitly stated, else null.\n"
    "- num_owners / seats: number if stated, else null.\n"
    "- car_type: one of {car_types}, else null.\n"
    "Use null when unstated; never guess or downplay problems.\n\n"
)


class PromptBuilder:
    """Assemble a prompt from user preferences and formatted listings.

    Depends on a ListingFormatter for the listing block and a budget-filter
    callable so the AI layer owns no business rules.

    Single Responsibility: this class turns preferences and formatted
    listings into prompt text. ListingFormatter owns the listing representation
    and the LLM client owns sending the prompt, so either can change without
    changing this class's prompt assembly.
    """

    def __init__(self, formatter, budget_filter=None):
        self.formatter = formatter
        self.budget_filter = budget_filter or self._default_budget_filter

    def build(self, user_input: dict, listings: list[dict]) -> str:
        car_types = ", ".join(user_input["car_type"])
        instructions = ASSESSMENT_INSTRUCTIONS_TEMPLATE.format(car_types=car_types)

        prompt = (
            BASE_PROMPT
            + instructions
            + self._user_prefs(user_input)
            + f"\n\n== AVAILABLE LISTINGS ==\n "
              f"{self.formatter.format(listings, self.budget_filter(user_input))}\n\n"
            + "== END OF LISTINGS =="
        )
        return prompt

    @staticmethod
    def _user_prefs(user_input: dict) -> str:
        return (
            f"The user is looking for the following car type(s): {', '.join(user_input['car_type'])}.\n"
            f"The user has a maximum budget of SGD {user_input['budget']:,.0f}.\n"
            f"Fuel economy preference: {user_input['fuel_economy']}\n"
            f"Seating preference: {user_input['seater']}\n"
            f"Transmission preference: {user_input['transmission']}\n"
            f"Minimum manufacturing year preference: {user_input['manufacturing_year']}\n"
            f"Remaining COE preference: {user_input['coe']}\n"
            f"Maximum mileage: {user_input['max_mileage'] or 'no limit'} km\n"
            f"Fuel type preference: {user_input['fuel_type']}\n"
            f"Preferred brand: {user_input['brand'] or 'none'}\n"
            f"Other preferences: {user_input['preferences']}\n"
        )

    @staticmethod
    def _default_budget_filter(user_input: dict) -> float | None:
        """Return the budget from user input, or None if missing."""
        return user_input.get("budget")
