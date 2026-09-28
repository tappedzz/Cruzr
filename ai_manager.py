import os
from dotenv import load_dotenv
import requests
import json

load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "openrouter/free"
MAX_ATTEMPTS = 5

BASE_PROMPT = "Recommend 1 to 5 cars from the available listings " \
              "that best matches the users preferences." \
              "OUTPUT HAS TO STRICTLY BE IN JSON FORMAT \n"

def build_prompt(user_input, listings):

    USER_PREFS= f"The user is looking for a {user_input["car_type"]}, " \
                f"has a maximum budget of {user_input["budget"]}\n" \
                f"with Fuel economy that is: {user_input["fuel_economy"]}\n" \
                f"with Seater preference: {user_input["seater"]}\n" \
                f"with Transmission gear of: {user_input["transmission"]}\n" \
                f"manufacturering year of: {user_input["manufacturing_year"]}\n" \
                f"with COE that is: {user_input["coe"]}\n" \
                f"Additional Preferences: {user_input["preferences"]}"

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
    if not isinstance(raw, str):
        raise ValueError("AI response is empty or invalid")
    text = raw.strip()

    if text.startswith("```") and text.endswith("```"):
        lines = text.splitlines()
    raise NotImplementedError  # TODO


def validate_response(data):
    raise NotImplementedError  # TODO


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    response = call_api(prompt)

    print(response)

    response = parse_response(response)
    print(response)
    response = validate_response(response)

    return response