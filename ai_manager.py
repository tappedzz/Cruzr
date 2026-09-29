import os
from dotenv import load_dotenv
import requests
import json
from schemas import AI_RESPONSE_SCHEMA

load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "dots-studio/dots-3-note-preview:free"
MAX_ATTEMPTS = 5

PROMPT_LISTING_FIELDS = [
    "id", "platform", "title", "make", "model", "car_type", "price",
    "mileage_km", "age_years", "coe_left_months",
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
            if value is None: # if not provided simply not included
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

def build_prompt(user_input, listings):

    # car_type is a multi-select list of lowercase type strings
    car_types = ", ".join(user_input["car_type"])

    USER_PREFS = f"The user is looking for the following car type(s): {car_types}.\n" \
                 f"The user has a maximum budget of SGD {user_input['budget']:,.0f}.\n" \
                 f"Fuel economy preference: {user_input['fuel_economy']}\n" \
                 f"Seating preference: {user_input['seater']}\n" \
                 f"Transmission preference: {user_input['transmission']}\n" \
                 f"Minimum manufacturing year preference: {user_input['manufacturing_year']}\n" \
                 f"Remaining COE preference: {user_input['coe']}\n" \
                 f"Other preferences: {user_input['preferences']}\n"

    prompt = BASE_PROMPT + USER_PREFS \
    + f"\n\n== AVAILABLE LISTINGS ==\n {format_listings(listings)}\n\n" \
    + "== END OF LISTINGS =="

    return prompt
    


def call_api(prompt):
    # TODO: timeouts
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
        except:
            # TODO proper error handling
            print("[Error] Trying again...")
            continue
    return response


def parse_response(raw):
    if not isinstance(raw, str):
        raise ValueError("AI response is empty or invalid")
    text = raw.strip()
    if not text:
        raise ValueError("AI response is empty or invalid")

    try:
        return json.loads(text)
    except json.JSONDecodeError as direct_error:
        decoder = json.JSONDecoder()
        for index, character in enumerate(text):
            if character not in "[{":
                continue
            try:
                data, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            return data

        raise ValueError("AI response does not contain valid JSON") from direct_error



def validate_response(data):
    raise NotImplementedError  # TODO: validate against AI_RESPONSE_SCHEMA


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    response = call_api(prompt)

    print("API response: " + response)

    response = parse_response(response)
    print("parse: " + str(response))
    response = validate_response(response)
    print("validation: " + str(response))

    return response