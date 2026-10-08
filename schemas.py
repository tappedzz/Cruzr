"""
Record shapes passed between the four modules.
io_manager -> ai_manager -> logic_manager -> data_manager
each will pass data as a dict. 

Define the boundary so we know what each module expects from another
"""

USER_INPUT_SCHEMA = {

    "new_or_load":{
        "prompt":"Do you want to load your previous recommendations or search for new cars?",
        "choices":{
            'A' : "Load Recommendation",
            'B' : "Search for new recommendations"
        },
        "type": str,
        "len": 1,

    },
    "car_type": {
        "prompt": "What type of car are you looking for? Pick as many following: e.g. 'SUV, MPV'" ,
        "choices":
        {
            '1':"Sedan",
            '2':"Coupe",
            '3':"Sports Car",
            '4':"MPV",
            '5':"SUV",
            '6':"Hatchback",
            '7':"Station Wagon",
            '8':"Convertible"
        }
        # \
        #     "\n1) Sedan, 2) Coupe, 3) Sports Car, 4) MPV, 5) SUV \n" \
        #     "6) Hatchback, 7) Station Wagon, 8) Convertible"
            ,
        "type": str, # TODO: change free-text to predefined options, can change into multiple options
        "multi-choice": True,
        "car_type": True,
        "compact": True
    },
    "budget": {
        "prompt": "What is your maximum budget in SGD? (e.g. 50,000)",
        "type": float,
        "min": 1000, #raised minimum to 1k
        "max": 10_000_000,
    },
    "fuel_economy":{
        "prompt": "What is your primary fuel economy preference?",
        "choices": 
        {
            'A': "High efficiency (35+ MPG / 6.7 L/100km or better) — prioritizing lower fuel costs and environmental impact",
            'B': "Moderate efficiency (25-35 MPG / 8-9.4 L/100km) — balancing fuel economy with performance and features",
            'C': "Standard efficiency (under 25 MPG / over 9.4 L/100km) — prioritizing other factors such as power, size, or capability over fuel economy",
            'D': "No preference"
        },
        "type": str,
        "len": 1,
    },
    "seater": {
        "prompt": "How many seater do you prefer?",
        "choices":
        {
            'A': 'Compact (5-seater)',
            'B': 'Mid-size (7-seater)',
            'C': 'Large (8+ seater)',
            'D': "No preference",
        },
        "type": str,
        "len": 1
    },
    "transmission": {
        "prompt": "What type of transmission do you prefer?",
        "choices":
        {
            'A': 'Automatic transmission',
            'B': 'Manual transmission',
            'C': 'No preference / either is acceptable'
        },        
        "type": str,
        "len": 1
    },
    "manufacturing_year": {
        "prompt": "What is the minimum car manufacturing year you would consider?",
        "choices":
        {
            'A': "Recent models only (2022 and newer)",
            'B': "Mid-range years (2018-2021)",
            'C': "Older models acceptable (2017 and older)",
            'D': "No preference",
        },
        "type": str,
        "len": 1
    },

    "coe": {
        "prompt": "What is your preference regarding remaining COE?",
        "choices":
        {
            'A': "High remaining COE (7+ years remaining)",
            'B': "Moderate remaining COE (4-7 years remaining)",
            'C': "Any remaining COE is acceptable (0-10 years remaining)"
        },
        "type": str,
        "len": 1
    },

    "max_mileage":{
        "prompt": "What's the maximum mileage (in km) you'll accept? Leave '0' for no limit",
        "type": int,
        "min" : 0,
        "max" : 150_000
        

    },

    "fuel_type": {
        "prompt": "Which fuel type do you prefer?",
        "type" : str,
        "choices":{
            'A' : "Petrol",
            'B' : "Hybrid",
            'C' : "Electric",
            'D' : "No preference"
        },
    },

    "brand":{
        "prompt": "Do you have any preferred car brand? Leave blank if none",
        "type": str,
        "multi-choice": True,
        "check_brand": True,
        "choices": {'A': "Petrol", 'B': "Hybrid", 'C': "Electric", 'D': "No preference"},
        "len": 1,
    },
    
    "brand": {
        "prompt": "Do you have any preferred car brand? Leave blank if none",
        "type": str,
        "max_len" : 300
    },

    "preferences": {
        "prompt": "Any other preferences?",
        "type": str,
        "max_len" : 300
        },
}


# Scraped data from carousell and sgcarmart have different fields
# We take what we require and normalize the data
# Unique key: hash(url) and url is preserved to link back to the raw data
# Removed contacts, dealer info, likes count, last bump, etc...
LISTING_SCHEMA = {
    "platform":  {"type": str,   "required": True, "choices": ["sgcarmart", "carousell"]},
    "id":        {"type": int,   "required": True},
    "url":       {"type": str,   "required": True},
    "title":     {"type": str,   "required": True},
    "make":      {"type": str,   "required": True},
    "model":     {"type": str,   "required": True},
    "car_type":  {"type": str,   "required": False},
    "price":     {"type": float, "required": True, "min": 0},
    "mileage_km":{"type": float, "required": False, "min": 0},
    "reg_date":  {"type": str,   "required": False},  # normalized '23 May 2017'
    "coe_left_months": {"type": int, "required": False, "min": 0},
    "depreciation_yr": {"type": float, "required": False, "min": 0},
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
        "title":     "car_model",
        "car_type": "type_of_vehicle",
        "price":     "price",          # "$47,800" -> 47800.0
        "mileage_km":"mileage",        # "N.A." -> None
        "reg_date":  "reg_date",       # "19-Aug-2024" -> "19 Aug 2024" (_parse_reg_date)
        "coe_left_months": "coe_left", # "2yrs 3mths 4days COE left" -> 27
        "depreciation_yr": "depreciation",  # "$18,120 /yr" -> 18120.0
        "owners":    "no_of_owners",
        "fuel_type": "fuel_type",
        # direct copies: make, model, transmission, description,
        #                features, accessories
    },
    "carousell": {
        "title":     "title",
        "car_type": None,              # can be derived by AI with title/make/model
        "price":     "price_value",    # "179988.00" -> 179988.0
        "mileage_km":"mileage",        # "16,700km" -> 16700.0
        "reg_date":  "reg_date",       # "23 May 2017" -> "23 May 2017" (_parse_reg_date)
        "coe_left_months": "coe_left", # "7 years left" -> 84
        "depreciation_yr": "depreciation",  # "S$20,490" -> 20490.0
        "owners":    "owner_count",    # null -> None
        "fuel_type": "specifications",
        # direct copies: make, model, transmission, description
    },
}

# Issues the AI may report under "other_issues". The AI only names the issue;
# the risk points for each one live in logic_manager.
OTHER_ISSUE_TYPES = [
    "flood_damage",         # Flood damage
    "engine_gearbox",       # Engine / gearbox problem
    "warning_lights",       # Warning lights on
    "overheating",          # Overheating / cooling issues
    "rust_body_damage",     # Rust or body damage
    "ageing_battery",       # Ageing hybrid/EV battery
    "ex_phv_taxi",          # Ex-private hire / taxi
    "heavy_modifications",  # Heavy modifications
    "tyres",                # Tyres need changing
    "aircon",               # Aircon not cold
]

CAR_TYPES = [value.lower() for value in USER_INPUT_SCHEMA["car_type"]["choices"].values()]

# Facts the AI extracts about each recommended listing for logic_manager's
# business rules (risk scoring, seat penalties, car-type matching).
# null = the listing does not say. Only use false / "none" when the listing
# explicitly states it (e.g. "accident-free" -> false).
ASSESSMENT_FIELDS = {
    "accident_history": {"type": ["boolean", "null"]},
    "service_records":  {"type": ["string", "null"],
                         "enum": ["full", "partial", "none", None]},
    "num_owners":       {"type": ["integer", "null"]},
    "car_type":         {"type": ["string", "null"],
                         "enum": CAR_TYPES + [None]},
    "seats":            {"type": ["integer", "null"]},  # expect 2-9
    "other_issues":     {"type": "array",
                         "items": {"type": "string",
                                   "enum": OTHER_ISSUE_TYPES}},
}

# We use the hash(url) as unique key to retrieve the listing
# for the business logic layer.
AI_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended": {
            "type": "array",
            "maxItems": 5, # no. of recommended listings
            "items": {
                "type": "object",
                "properties": {
                    "platform": {"type": "string"},
                    "id":       {"type": "string"},
                    "reason":   {"type": "string", "maxLength": 700},
                    **ASSESSMENT_FIELDS,
                },
                "required": ["platform", "id", "reason",
                             "accident_history", "service_records",
                             "num_owners", "car_type", "seats",
                             "other_issues"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["recommended"],
    "additionalProperties": False,
}
