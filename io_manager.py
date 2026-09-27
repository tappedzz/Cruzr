import schemas
import json


def print_banner():
    # TODO: Come up with app name and use
    # https://patorjk.com/software/taag/
    raise NotImplementedError  # TODO


def collect_input():
    """Prompt the user for what car they want (free text), validate, re-prompt
    on bad input, return a clean typed dict."""

  

    
    # TODO: Are we doing fully free text input or have typed inputs
    # like budget (integer range)
    # Suggestion: we let user make choices, like car type, budget
    # then the last input is free text for any other user preferences
    record = {}

    for field_name, spec in schemas.USER_INPUT_SCHEMA.items():
        while True:
            try:
                raw = input("\n" + spec["prompt"] + "\n")
                value = validate_input(raw, spec)

            except ValueError as e:
                print(e)
                continue

            record[field_name] = value
            break

    return record

def validate_input(raw, spec):
    # TODO: Proper input validation
    value = spec["type"](raw) # test for value type

    length = spec.get("len")
    if length:
        if raw.upper() not in ['A','B','C']:
            raise ValueError(f"Invalid choice '{raw}', Please enter A, B or C.")

    return value


def display(record):
    """Print the recommendations after AI + Business Logic filters"""
    raise NotImplementedError  # TODO


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4))


if __name__ == "__main__":
    collect_input()