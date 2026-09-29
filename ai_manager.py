import os
from dotenv import load_dotenv
import requests
import json

load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "openrouter/free"
MAX_ATTEMPTS = 5

BASE_PROMPT = "Recommend 1 to 5 cars from the available listings " \
              "that best matches the users preferences.\n"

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

    # TODO: optimize listings prompt, currently a full json dump
    prompt = BASE_PROMPT + USER_PREFS \
    + f"\n\n== AVAILABLE LISTINGS ==\n {listings}\n\n" \
    + "== END OF LISTINGS =="

    return prompt
    


def call_api(prompt):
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
                    "reasoning": {"enabled": False}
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
    raise NotImplementedError  # TODO


def validate_response(data):
    raise NotImplementedError  # TODO


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    response = call_api(prompt)

    print(response)

    response = parse_response(response)
    response = validate_response(response)

    return response