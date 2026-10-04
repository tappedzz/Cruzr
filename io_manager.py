import schemas
import json
import re


def print_banner():
    # TODO: Come up with app name and use
    # https://patorjk.com/software/taag/
    BANNER = r"""
  /$$$$$$                                         
 /$$__  $$                                        
| $$  \__/  /$$$$$$  /$$   /$$ /$$$$$$$$  /$$$$$$ 
| $$       /$$__  $$| $$  | $$|____ /$$/ /$$__  $$
| $$      | $$  \__/| $$  | $$   /$$$$/ | $$  \__/
| $$    $$| $$      | $$  | $$  /$$__/  | $$      
|  $$$$$$/| $$      |  $$$$$$/ /$$$$$$$$| $$      
 \______/ |__/       \______/ |________/|__/      
"""
    print(BANNER)
    print("Welcome to an AI-powered car recommendation system.\n"+"="*80)


def collect_input():
    """Prompt the user for what car they want (free text), validate, re-prompt
    on bad input, return a clean typed dict."""
    # TODO: Are we doing fully free text input or have typed inputs
    # like budget (integer range)
    # Suggestion: we let user make choices, like car type, budget
    # then the last input is free text for any other user preferences
    record = {}

    new_or_load = input("Do you want to load your previous recommendations or search for new cars?" \
                        "\n1) Load recommendations\
                        \n2) Search for new recommendations\n")

    if new_or_load == '1':
        return 0

    for field_name, spec in schemas.USER_INPUT_SCHEMA.items():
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
    # value = spec["type"](raw) # test for value type

    #k and m converter
    if spec["type"] is float:
        value = parse_number(raw)
    else:
        value = spec["type"](raw)

    #set range for number
    if "min" in spec and "max" in spec:
        if not (spec["min"]<=value <= spec["max"]):
            raise ValueError(f"Please enter a valid number between {spec['min']:,} and {spec['max']:,}.")

    # test for MCQs
    length = spec.get("len") 
    if length:
        if raw.upper() not in spec["choices"].keys():
            raise ValueError(f"Invalid choice '{raw}', Please enter one of this {[x for x in spec['choices'].keys()]}")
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


def display(results):
    """Print the recommendations after AI + business logic checks"""
    if not results:
        print("\nNo suitable cars found.")
        return

    for i, r in enumerate(results, 1):
        price = f"S${r['price']:,.0f}" if r["price"] is not None else "price unknown"
        print("\n" + "=" * 60)
        print(f"{i}. {r['title']}  ({r['platform']})")
        print(f"   {price}")
        print(f"   {r['url']}")
        print(f"   Result: {r['route']}  |  Match score: {r['match_score']}")
        print(f"   Risk: {r['risk_category']} ({r['risk_score']})")

        if r["reject_reasons"]:
            print("   Rejected because:")
            for reason in r["reject_reasons"]:
                print(f"     - {reason}")
        if r["match_flags"]:
            print("   Doesn't match your preferences:")
            for flag in r["match_flags"]:
                print(f"     - {flag}")
        if r["risk_reasons"]:
            print("   Risk factors:")
            for reason in r["risk_reasons"]:
                print(f"     - {reason}")
        if r["unknown_fields"]:
            print(f"   Not stated in listing: {', '.join(r['unknown_fields'])}")
        print(f"   AI says: {r['ai_reason']}")


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear


if __name__ == "__main__":
    print(collect_input())