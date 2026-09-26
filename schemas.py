"""
Record shapes passed between the four modules.
io_manager -> ai_manager -> logic_manager -> data_manager
each will pass data as a dict. 

Define the boundary so we know what each module expects from another
"""

USER_INPUT_SCHEMA = {
    "car_type": {
        "prompt": "What type of car are you looking for? (e.g. SUV, sedan, hatchback)",
        "type": str, # TODO: change free-text to predefined options
    },
    "budget": {
        "prompt": "What is your maximum budget in SGD? (e.g. 50000)",
        "type": float,
        "min": 1,
        "max": 10_000_000,
    },
    "preferences": {
        "prompt": "Any other preferences?",
        "type": str,
    }
}


# Scraped data from carousell and sgcarmart have different fields
# We take what we require and normalize the data
# Unique key: platform + id
# Removed contacts, dealer info, likes count, last bump, etc...
# These can be retrieved from the original data by the id.
LISTING_SCHEMA = {
    "platform":  {"type": str,   "required": True, "choices": ["sgcarmart", "carousell"]},
    "id":        {"type": int,   "required": True},
    "title":     {"type": str,   "required": True},
    "make":      {"type": str,   "required": True},
    "model":     {"type": str,   "required": True},
    "car_type":  {"type": str,   "required": False},
    "price":     {"type": float, "required": True, "min": 0},
    "mileage_km":{"type": float, "required": False, "min": 0},
    "age_years": {"type": float, "required": False, "min": 0},
    "coe_left_months": {"type": int, "required": False, "min": 0},
    "depreciation_yr": {"type": float, "required": False, "min": 0},
    "monthly_installment": {"type": float, "required": False, "min": 0},
    "owners":    {"type": int,   "required": False, "min": 0},
    "transmission": {"type": str, "required": False},
    "fuel_type": {"type": str,   "required": False},
    "description": {"type": str, "required": False},
    # Concatenate features and accessories field from sgcarmart to description.
    # "features":    {"type": str, "required": False},
    # "accessories": {"type": str, "required": False},
}

PLATFORM_FIELD_MAP = {
    "sgcarmart": {
        "id":        "url",            # extract trailing id from the url
        "title":     "car_model",
        "car_type": "type_of_vehicle",
        "price":     "price",          # "$47,800" -> 47800.0
        "mileage_km":"mileage",        # "N.A." -> None
        "age_years": "manufactured",   # derive from current year
        "coe_left_months": "coe_left", # "2yrs 3mths 4days COE left" -> 27
        "depreciation_yr": "depreciation",  # "$18,120 /yr" -> 18120.0
        "owners":    "no_of_owners",
        # direct copies: make, model, transmission, fuel_type, description,
        #                features, accessories
    },
    "carousell": {
        "id":        "listing_id",
        "title":     "title",
        "car_type": None,              # can be derived by AI with title/make/model
        "price":     "price_value",    # "179988.00" -> 179988.0
        "mileage_km":"mileage",        # "16,700km" -> 16700.0
        "age_years": "vehicle_age_years",
        "coe_left_months": "coe_left", # "7 years left" -> 84
        "depreciation_yr": "depreciation",  # "S$20,490" -> 20490.0
        "owners":    "owner_count",    # null -> None
        "fuel_type": "specifications",
        # direct copies: make, model, transmission, description
    },
}

# We use the platform + id unique key to retrieve the listing
# for the business logic layer.
AI_RESPONSE_SCHEMA = {
    "recommended": {
        "type": list,
        "required": True,
        "max_len": 5, # no. of recommended listings
        "item_schema": {
            "platform": {"type": str, "required": True},
            "id":       {"type": int, "required": True},
            "reason":   {"type": str, "required": True, "max_len": 200},
        },
    },
    "reasoning": {"type": str, "required": True, "max_len": 500},
}
