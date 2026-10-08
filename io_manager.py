import schemas
import json
import re
import data_manager as data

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
            except (KeyboardInterrupt, EOFError):      # NEW if ctrl-c or ctrl-d is pressed, exit gracefully
                print("\nInput cancelled. Goodbye!")
                raise SystemExit(0)
                continue

            record[field_name] = value
            if value == "Load Recommendation": # loading recommendations
                print("Loading previous recommendations...")
                return record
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
    # TODO: Proper input validation
    raw = raw.strip()
    choices = spec.get("choices")
    
    # test for MCQs
    if spec.get("len") :
            if raw.upper() not in spec["choices"].keys():
                raise ValueError(f"Invalid choice '{raw}', Please enter one of this {', '.join(choices)}")
            else:
                value = spec["choices"][raw.upper()]
                return value

    #k and m converter (also used for int fields like mileage, so 80k / 80,000 work)
    if spec["type"] in (int, float):
        value = parse_number(raw)
    else:
        value = spec["type"](raw)

    #set range for number
    if "min" in spec and "max" in spec:
        if not (spec["min"]<=value <= spec["max"]):
            raise ValueError(f"Please enter a valid number between {spec['min']:,} and {spec['max']:,}.")

    #convert to int after the range check so inf/nan are already rejected
    if spec["type"] is int:
        value = int(value)


    #string to list for multi-select questions
    if spec.get("multi-choice") :
        value = [x.strip().lower() for x in value.split(",") if x.strip()]
        if not value:
            raise ValueError("Please pick at least one option, separated by commas, e.g. '1, 5'.")
        if choices:
            value = [choices.get(x, x).lower() for x in value]

    #specifically for car_type
    if spec.get("car_type"):
        invalid = [x for x in value if x not in schemas.CAR_TYPES]     # Row 8
        if invalid:
            raise ValueError(                      # Row 9
                f"Unknown car type: {', '.join(invalid)}. "
                f"Use numbers 1-8 or names, separated by commas."
            )
    
    max_len = spec.get("max_len", 300)
    if len(raw) > max_len:
        raise ValueError(f"Please keep your answer under {max_len} characters.")


    #specifically for brand
    #check for valid brand if within scrapped datalist
    #specifically for brand: one brand, checked against the scraped listings
    if spec.get("check_brand"):
        brand = raw.strip().lower()
        if brand == "":
            return ""
        if "," in brand:
            raise ValueError("Please enter just one brand.")
        lowered_valid = [b.lower() for b in spec.get("valid_brands", [])]
        if brand not in lowered_valid:
            raise ValueError(f"'{raw.strip()}' doesn't match any brand in our listings.")
        return brand

    return value


def display(results):
    """Print the recommendations after AI + business logic checks"""
    # results may come from a saved file, so don't trust its shape
    if not isinstance(results, list):
        results = []
    results = [r for r in results if isinstance(r, dict)]
    if not results:
        print("\nNo suitable cars found.")
        return

    for i, r in enumerate(results, 1):
        price = r.get("price")
        price = f"S${price:,.0f}" if isinstance(price, (int, float)) else "price unknown"
        print("\n" + "=" * 60)
        print(f"{i}. {r.get('title', 'Untitled listing')}  ({r.get('platform', 'unknown platform')})")
        print(f"   {price}")
        print(f"   {r.get('url', 'no link')}")
        print(f"   Result: {r.get('route', 'unknown')}  |  Match score: {r.get('match_score', 'unknown')}")
        print(f"   Risk: {r.get('risk_category', 'unknown')} ({r.get('risk_score', 'unknown')})")

        if r.get("reject_reasons"):
            print("   Rejected because:")
            for reason in r["reject_reasons"]:
                print(f"     - {reason}")
        if r.get("match_flags"):
            print("   Doesn't match your preferences:")
            for flag in r["match_flags"]:
                print(f"     - {flag}")
        if r.get("risk_reasons"):
            print("   Risk factors:")
            for reason in r["risk_reasons"]:
                print(f"     - {reason}")
        if r.get("unknown_fields"):
            print(f"   Not stated in listing: {', '.join(str(f) for f in r['unknown_fields'])}")
        print(f"   AI says: {r.get('ai_reason', 'no reason given')}")


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear

if __name__ == "__main__":
    print(collect_input())