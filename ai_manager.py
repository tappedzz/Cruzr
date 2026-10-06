import os
from dotenv import load_dotenv
import requests
import json
from schemas import AI_RESPONSE_SCHEMA, CAR_TYPES, OTHER_ISSUE_TYPES

load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "dots-studio/dots-3-note-preview:free"
MAX_ATTEMPTS = 5

PROMPT_LISTING_FIELDS = [
    "id", "platform", "title", "make", "model", "car_type", "price",
    "mileage_km", "reg_date", "coe_left_months",
    "owners", "transmission", "fuel_type", # description
]
DESCRIPTION_MAX_LEN = 400

def format_listings(listings):
    """Build a compact listing block instead of a full json dump.
    only relevant fields, nulls dropped, description truncated.
    """
    lines = []
    for listing in listings:
        parts = []
        for key in PROMPT_LISTING_FIELDS:
            value = listing.get(key)
            if value is None: # no data will show as unknown
                parts.append(f"{key}=unknown")
                continue
            if key == "price":
                parts.append(f"price=SGD {value:,.0f}")
            else:
                parts.append(f"{key}={value}")

        description = listing.get("description")
        if description:
            desc = " ".join(str(description).split())  # collapse whitespace
            if len(desc) > DESCRIPTION_MAX_LEN: # truncate if necessary
                desc = desc[:DESCRIPTION_MAX_LEN].rstrip() + "..."
            parts.append(f"description={desc}")

        lines.append("; ".join(parts))
    return "\n".join(lines)

BASE_PROMPT = "Recommend 1 to 5 cars from the available listings " \
              "that best matches the users preferences.\n\n"

ASSESSMENT_INSTRUCTIONS = (
    "For each recommended car, report these facts from its listing only:\n"
    "- accident_history: true if accidents/collision/crash damage are "
    "mentioned, false only if explicitly accident-free, else null.\n"
    "- service_records: 'full' for complete records, 'partial' for some "
    "servicing, 'none' only if explicitly stated, else null.\n"
    "- num_owners / seats: number if stated, else null.\n"
    "- car_type: one of " + ", ".join(CAR_TYPES) + ", else null.\n"
    "- other_issues: any of " + ", ".join(OTHER_ISSUE_TYPES) +
    " mentioned, else empty list.\n"
    "Use null when unstated; never guess or downplay problems.\n\n"
)

def build_prompt(user_input, listings):

    # car_type is a multi-select list of lowercase type strings
    car_types = ", ".join(user_input["car_type"])

    USER_PREFS =f"The user is looking for the following car type(s): {car_types}.\n" \
                f"The user has a maximum budget of SGD {user_input['budget']:,.0f}.\n" \
                f"Fuel economy preference: {user_input['fuel_economy']}\n" \
                f"Seating preference: {user_input['seater']}\n" \
                f"Transmission preference: {user_input['transmission']}\n" \
                f"Minimum manufacturing year preference: {user_input['manufacturing_year']}\n" \
                f"Remaining COE preference: {user_input['coe']}\n" \
                f"Maximum mileage: {user_input['max_mileage'] or 'no limit'} km\n" \
                f"Fuel type preference: {user_input['fuel_type']}\n" \
                f"Preferred brand: {user_input['brand'] or 'none'}\n" \
                f"Other preferences: {user_input['preferences']}\n"

    prompt = BASE_PROMPT + ASSESSMENT_INSTRUCTIONS + USER_PREFS \
    + f"\n\n== AVAILABLE LISTINGS ==\n {format_listings(listings)}\n\n" \
    + "== END OF LISTINGS =="

    return prompt
    


def call_api(prompt):
    response = None
    for _ in range(MAX_ATTEMPTS):
        try:
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {API_KEY}",
                    "Content-Type": "application/json",
                },
                data=json.dumps({
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "reasoning": {"enabled": False},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "car_recommendation",
                            "strict": True,
                            "schema": AI_RESPONSE_SCHEMA,
                        },
                    },
                })
            )
            response = response.json()
            response = response['choices'][0]['message']['content']
            break
        except:
            # TODO proper error handling
            print("[Error] Trying again...")
            continue
    return response


def parse_response(raw):
    # The API should return its message content as text
    if not isinstance(raw, str):
        raise ValueError("AI response is empty or invalid")

    # Remove whitespace around the response before examining its format
    text = raw.strip()
    if not text:
        raise ValueError("AI response is empty or invalid")

    # parse markdown code if have like ```json or ~~~json and remove them
    lines = text.splitlines()
    if len(lines) >= 3:
        opening_fence = lines[0].strip()
        closing_fence = lines[-1].strip()
        if opening_fence.startswith(("```", "~~~")) and closing_fence.startswith(
            opening_fence[:3]
        ):
            text = "\n".join(lines[1:-1]).strip()

    try:
        # check for valid JSON 
        return json.loads(text)
    except json.JSONDecodeError as direct_error:
        # If extra text surrounds the JSON, try decoding from the first { or [.
        decoder = json.JSONDecoder()
        candidate_positions = [
            position
            for position in (text.find("{"), text.find("["))
            if position >= 0
        ]
        if candidate_positions:
            try:
                # if theres brackets, try to decode from the first bracket found
                data, _ = decoder.raw_decode(text[min(candidate_positions):])
            except json.JSONDecodeError as error:
                raise ValueError("AI response does not contain valid JSON") from error
            return data

        # No JSON opening token was found in the response.
        raise ValueError("AI response does not contain valid JSON") from direct_error



def validate_response(data):

    #check that the response is a dict and contains the required fields from the parse_response function
    if not isinstance(data, dict):
        raise ValueError("AI response must be a JSON object")
    
    #strictly check that the response contains the required fields from the AI_RESPONSE_SCHEMA
    for field in AI_RESPONSE_SCHEMA["required"]:
        if field not in data:
            raise ValueError(f"AI response is missing required field: {field}")
    recommended = data["recommended"]
    if not isinstance(recommended, list):
        raise ValueError("AI response 'recommended' must be a list")
    
    #check that each recommendation is a valid object
    item_schema = AI_RESPONSE_SCHEMA["properties"]["recommended"]["items"]
    for index, item in enumerate(recommended):
        if not isinstance(item, dict):
            raise ValueError(f"Recommendation {index} must be an object")
        
        #check for missing required fields and that each field is a string
        for field in item_schema["required"]:
            if field not in item:
                raise ValueError(f"Recommendation {index} is missing required field: {field}")

        #core fields are strings
        for field in ("platform", "id", "reason"):
            if not isinstance(item[field], str):
                raise ValueError(f"Recommendation {index} field '{field}' must be a string")

        # assessment fields
        # If not null, check type matches schema
        if item["accident_history"] is not None \
                and not isinstance(item["accident_history"], bool):
            raise ValueError(f"Recommendation {index} field 'accident_history' must be a boolean or null")

        if item["service_records"] is not None \
                and item["service_records"] not in ("full", "partial", "none"):
            raise ValueError(f"Recommendation {index} field 'service_records' must be 'full', 'partial', 'none' or null")

        if item["num_owners"] is not None \
                and not (isinstance(item["num_owners"], int) and not isinstance(item["num_owners"], bool)):
            raise ValueError(f"Recommendation {index} field 'num_owners' must be an integer or null")

        if item["car_type"] is not None and item["car_type"] not in CAR_TYPES:
            raise ValueError(f"Recommendation {index} field 'car_type' must be one of {CAR_TYPES} or null")

        if item["seats"] is not None \
                and not (isinstance(item["seats"], int) and not isinstance(item["seats"], bool)):
            raise ValueError(f"Recommendation {index} field 'seats' must be an integer or null")

        other_issues = item["other_issues"]
        if not isinstance(other_issues, list) \
                or any(not isinstance(issue, str) for issue in other_issues):
            raise ValueError(f"Recommendation {index} field 'other_issues' must be a list of strings")
        unknown_issues = [issue for issue in other_issues if issue not in OTHER_ISSUE_TYPES]
        if unknown_issues:
            raise ValueError(f"Recommendation {index} has unknown other_issues: {unknown_issues}")

    return data


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    response = call_api(prompt)

    print("API response: " + response)

    response = parse_response(response)
    print("parse: " + str(response))
    response = validate_response(response)
    print("validation: " + str(response))

    return response