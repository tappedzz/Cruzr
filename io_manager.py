import schemas as schemas
import re
import data_manager as data
from io_layer.output_display import OutputDisplay

# All colour and display code lives in OutputDisplay. The functions below
# are thin wrappers so existing calls like io.display(...) keep working.
_output = OutputDisplay()


def hyperlink(url, text):
    return _output.hyperlink(url, text)

def paint(text, *styles):
    return _output.paint(text, *styles)

def bar(value, color, width=20):
    return _output.bar(value, color, width)

def importancecolor(weight):
    return _output.importancecolor(weight)

def warning_line(text):
    return _output.warning_line(text)

def print_banner():
    return _output.print_banner()

def print_section_header(title, color="cyan"):
    return _output.print_section_header(title, color)

def print_question_header(question_num, total_questions):
    return _output.print_question_header(question_num, total_questions)

def print_choices(choices, compact=False):
    return _output.print_choices(choices, compact)

def print_input_error(message):
    return _output.print_input_error(message)

def display_recommendation_details(result):
    return _output.display_recommendation_details(result)

def display(results):
    return _output.display(results)

def print_json(c):
    return _output.print_json(c)

def run_with_loading(function, *args, **kwargs):
    return _output.run_with_loading(function, *args, **kwargs)


def print_input_prompt():
    """Print the styled input cursor."""
    return input(
        "  "
        + paint(">", "bold", "cyan")
        + " "
    )


def collect_input():
    """Prompt the user for what car they want, validate, re-prompt on bad
    input, and let the user type 'back' to return to the previous question.
    Returns a clean typed dict."""
    listings = data.load_listings()
    valid_brands = data.get_unique_brands(listings)

    record = {}

    fields = list(schemas.USER_INPUT_SCHEMA.items())
    total_questions = len(fields)

    print_section_header("CAR PREFERENCES")

    idx = 0
    while idx < total_questions:
        field_name, spec = fields[idx]
        question_num = idx + 1

        if field_name == "brand":
            spec = {**spec, "valid_brands": valid_brands}

        print_question_header(question_num, total_questions)

        # Question prompt
        print()
        print(paint(f"  {spec['prompt']}", "bold"))

        # Multiple-choice options
        choices = spec.get("choices")
        if choices:
            print()
            print_choices(choices, compact=bool(spec.get("compact")))

        # Hint about going back (not shown on the first question)
        if idx > 0:
            print()
            print(paint("  (type 'back' to return to the previous question, or 'quit' to exit)", "dim"))

        print()

        # only the input line repeats on a bad answer, not the whole question
        go_back = False
        while True:
            try:
                raw = print_input_prompt()

                # Handle 'back' BEFORE validation so it never reaches validate_input
                if raw.strip().lower() == "back":
                    if idx == 0:
                        print_input_error("You're already at the first question.")
                        continue
                    go_back = True
                    break

                if raw.strip().lower() in ("quit", "exit"):
                    return {"new_or_load": "Quit"}

                value = validate_input(raw, spec)

            except ValueError as e:
                print_input_error(str(e))
                continue

            # ctrl c handler removed here so main.py goodbye message is used

            break

        # leave the input loop first, then step back a question
        if go_back:
            idx -= 1
            continue

        record[field_name] = value

        if value =="Quit":
            return record

        if value == "Load Recommendation":
            print()
            print(paint("  Loading previous recommendations...", "cyan"))
            return record

        idx += 1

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
    raw = raw.strip()
    choices = spec.get("choices")
    
    # test for MCQs
    if spec.get("len") :
            # letter
            if raw.upper() in choices:
                return choices[raw.upper()]

            # full option text
            for key, text in choices.items():
                if raw.lower() == text.lower():
                    return text

            # 3) neither matched
            raise ValueError(f"Invalid choice '{raw}', Please enter one of this {', '.join(choices)}")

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


if __name__ == "__main__":
    print(collect_input())
