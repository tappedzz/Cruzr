import schemas
import json
import re
import data_manager as data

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
    listings = data.load_listings()
    valid_brands = data.get_unique_brands(listings)

    for field_name, spec in schemas.USER_INPUT_SCHEMA.items():
        if field_name == "brand":
            spec = {**spec, "valid_brands": valid_brands}
        while True:
            try:
                print("\n" + spec["prompt"])
                choices = spec.get("choices")
                if choices:
                    if spec.get("compact"): #formatting for first question
                        items=[f"{choice}){value}" for choice, value in choices.items()]
                        for i in range(0,len(items), 4):
                            print("  ".join(item.ljust(15) for item in items[i:i+4]))
                    else:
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

def parse_number(raw):
    # Turn things like 50k, 1.2m, 1.2 million or $50,000 into float
    text = raw.strip().lower().replace("$", "")

    multiplier = 1
    if text.endswith("million"):
        multiplier = 1_000_000
        text = text[:-len("million")]
    elif text.endswith("mil"):
        multiplier = 1_000_000
        text = text[:-len("mil")]
    elif text.endswith("m"):
        multiplier = 1_000_000
        text = text[:-1]
    elif text.endswith("k"):
        multiplier = 1_000
        text = text[:-1]

    text = text.strip()

    # comma error handling
    if "," in text:
        if not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", text):
            raise ValueError("Please enter a number like 50000, 50,000, 50k or 1.2m.")
        text = text.replace(",", "")

    try:
        return round(float(text) * multiplier, 2)
    except ValueError:
        raise ValueError("Please enter a number like 50000, 50,000, 50k or 1.2m.")
    

def validate_input(raw, spec):
    car_types = ('sedan','coupe','sports car','mpv','suv','hatchback','station wagon','convertible')
    # TODO: Proper input validation

    #k and m converter
    if spec["type"] is float:
        value = parse_number(raw)
    else:
        value = spec["type"](raw)

    #set range for number
    if "min" in spec and "max" in spec:
        if not (spec["min"]<=value <= spec["max"]):
            raise ValueError(f"Please enter a valid number between {spec["min"]:,} and {spec["max"]:,}.")

    # test for MCQs
    length = spec.get("len") 
    if length:
        if raw.upper() not in spec["choices"].keys():
            raise ValueError(f"Invalid choice '{raw}', Please enter one of this {[x for x in spec["choices"].keys()]}")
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

    #specifically for brand
    #check for valid brand if within scrapped datalist
    value = spec["type"](raw) # test for value type
    check_brand = spec.get("check_brand")
    if check_brand:
        if isinstance(value, str):
            value = [v.strip().lower() for v in value.split(",") if v.strip()]
        if value == [""]:
            return []
        valid_brands = spec.get("valid_brands", [])
        lowered_valid = [b.lower() for b in valid_brands]
        if not set(value).issubset(lowered_valid):
            raise ValueError(f"'{value}' doesn't match any existing brands. Please select an existing brand.")

    return value


def display(record):
    """Print the recommendations after AI + Business Logic filters"""
    raise NotImplementedError  # TODO


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear

if __name__ == "__main__":
    print(collect_input())