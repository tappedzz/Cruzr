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
                print("\n" + spec["prompt"])
                choices = spec.get("choices")
                if choices:
                    for choice, value in choices.items():
                        print(f"\n{choice}) {value}")
                raw = input()
                value = validate_input(raw, spec)

            except ValueError as e:
                print(e)
                continue

            record[field_name] = value
            break

    return record

def validate_input(raw, spec):
    car_types = ('sedan','coupe','sports car','mpv','suv','hatchback','station wagon','convertible')
    # TODO: Proper input validation
    value = spec["type"](raw) # test for value type

    # test for MCQs
    length = spec.get("len") 
    if length:
        if raw.upper() not in ['A','B','C']:
            raise ValueError(f"Invalid choice '{raw}', Please enter A, B or C.")
        else:
            value = spec["choices"][raw.upper()]
            return value
    
    #string to list for multi-select questions
    multi_select = spec.get("multi-choice") 
    if multi_select:
        value = [x.strip().lower() for x in value.split(",")]
        choices = spec.get("choices")
        if choices:
            value = [choices.get(x, x).lower() for x in value]

    #specifically for car_type
    check_car = spec.get("car_type")
    if check_car:
        if not set(value).issubset(car_types):
            raise ValueError(f"Invalid Car Type '{value}'. Please select existing cars type")

    return value


def display(record):
    """Print the recommendations after AI + Business Logic filters"""
    raise NotImplementedError  # TODO


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear


if __name__ == "__main__":
    print(collect_input())