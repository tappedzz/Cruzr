BASE_PROMPT = "Recommend 1 to 5 cars from the available listings " \
              "that best matches the users preferences.\n"

def build_prompt(user_input, listings):

    USER_PREFS= f"The user is looking for a {user_input["car_type"]}, " \
                f"has a maximum budget of {user_input["budget"]}\n" \
                f"Preferences: {user_input["preferences"]}"

    # TODO: optimize listings prompt, currently a full json dump
    prompt = BASE_PROMPT + USER_PREFS \
    + f"\n\n== AVAILABLE LISTINGS ==\n {listings}\n\n" \
    + "== END OF LISTINGS =="

    return prompt
    


def call_api(prompt):
    raise NotImplementedError  # TODO


def parse_response(raw):
    raise NotImplementedError  # TODO


def validate_response(data):
    raise NotImplementedError  # TODO


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    print(prompt)
    response = call_api(prompt)
    response = parse_response(response)
    response = validate_response(response)

    return response