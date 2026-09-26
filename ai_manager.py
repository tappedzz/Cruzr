def build_prompt(record, listings):
    raise NotImplementedError  # TODO


def call_api(prompt):
    raise NotImplementedError  # TODO


def parse_response(raw):
    raise NotImplementedError  # TODO


def validate_response(data):
    raise NotImplementedError  # TODO


def enrich(user_input, listings):

    prompt = build_prompt(user_input, listings)
    response = call_api(prompt)
    response = parse_response(response)
    response = validate_response(response)

    return response