import schemas
import json
import re
import os
import sys
import textwrap
import threading
import time
import data_manager as data

USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
if USE_COLOR and os.name == "nt":
    os.system("")  # turns on ANSI colours in older Windows consoles

STYLES = {"bold": "1", "dim": "2", "red": "31", "green": "32",
          "yellow": "33", "cyan": "36"}
MATCH_COLOR = {"Strong match": "green", "Partial match": "yellow", "Weak match": "red"}
RISK_COLOR = {"Low": "green", "Medium": "yellow", "High": "red"}
CONFIDENCE_COLOR = {"High": "green", "Medium": "yellow", "Low": "red"}
WIDTH = 68


def paint(text, *styles):
    if not USE_COLOR:
        return str(text)
    codes = ";".join(STYLES[s] for s in styles)
    return f"\033[{codes}m{text}\033[0m"


def bar(value, color, width=20):
    filled = round(width * max(0, min(value, 100)) / 100)
    return "[" + paint("#" * filled, color) + paint("-" * (width - filled), "dim") + "]"


def warning_line(text):
    # risk reasons carry their points, e.g. "Accident history (+30)"
    return paint(f"      ! {text}", "red" if "(+" in text else "yellow")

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

def print_section_header(title):
    """Print a styled section header matching the recommendation display."""
    print("\n" + paint("=" * WIDTH, "cyan"))
    print(paint(f"  {title}", "bold", "cyan"))
    print(paint("=" * WIDTH, "cyan"))


def print_question_header(question_num, total_questions):
    """Print the question number/progress indicator."""
    print()
    print(
        paint(
            f"  QUESTION {question_num} / {total_questions}",
            "bold",
            "cyan"
        )
    )
    print(paint("  " + "-" * (WIDTH - 2), "dim"))


def print_choices(choices, compact=False):
    """Print choices in a clean format matching the rest of the UI."""
    if compact:
        items = [
            f"{choice}) {value}"
            for choice, value in choices.items()
        ]

        for i in range(0, len(items), 4):
            print(
                "  "
                + "   ".join(
                    item.ljust(15)
                    for item in items[i:i + 4]
                )
            )
    else:
        for choice, value in choices.items():
            print(
                "  "
                + paint(f"{choice})", "bold", "cyan")
                + f" {value}"
            )


def print_input_prompt():
    """Print the styled input cursor."""
    return input(
        "  "
        + paint(">", "bold", "cyan")
        + " "
    )


def print_input_error(message):
    """Print a consistently styled validation error."""
    print(
        paint(
            f"      ! {message}",
            "yellow"
        )
    )

def collect_input():
    """Prompt the user for what car they want (free text), validate, re-prompt
    on bad input, return a clean typed dict."""
    # TODO: Are we doing fully free text input or have typed inputs
    # like budget (integer range)
    # Suggestion: we let user make choices, like car type, budget
    # then the last input is free text for any other user preferences
    listings = data.load_listings()
    valid_brands = data.get_unique_brands(listings)

    record = {}

    fields = list(schemas.USER_INPUT_SCHEMA.items())
    total_questions = len(fields)

    print_section_header("CAR PREFERENCES")

    for question_num, (field_name, spec) in enumerate(fields, start=1):

        if field_name == "brand":
            spec = {
                **spec,
                "valid_brands": valid_brands
            }

        while True:
            print_question_header(question_num, total_questions)

            # Question prompt
            print()
            print(
                paint(
                    f"  {spec['prompt']}",
                    "bold"
                )
            )

            # Multiple-choice options
            choices = spec.get("choices")

            if choices:
                print()

                if spec.get("compact"):
                    print_choices(
                        choices,
                        compact=True
                    )
                else:
                    print_choices(
                        choices,
                        compact=False
                    )

            print()

            try:
                raw = print_input_prompt()
                value = validate_input(raw, spec)

            except ValueError as e:
                print_input_error(str(e))
                continue

            except (KeyboardInterrupt, EOFError):
                print(
                    "\n"
                    + paint(
                        "  Input cancelled. Goodbye!",
                        "yellow"
                    )
                )
                raise SystemExit(0)

            record[field_name] = value

            if value == "Load Recommendation":
                print()
                print(
                    paint(
                        "  Loading previous recommendations...",
                        "cyan"
                    )
                )
                return record

            break

    print()
    print(paint("=" * WIDTH, "cyan"))
    print(
        paint(
            "  PREFERENCES COMPLETE",
            "bold",
            "green"
        )
    )
    print(paint("=" * WIDTH, "cyan"))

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
    """Print the ranked recommendations with colour."""
    if not results:
        print("\n" + paint("No suitable cars found.", "yellow"))
        return

    print("\n" + paint("=" * WIDTH, "cyan"))
    print(paint(f"  TOP {len(results)} RECOMMENDATIONS", "bold", "cyan"))
    print(paint("=" * WIDTH, "cyan"))

    print(paint(f"  {'#':<3}{'RANK':<7}{'MATCH':<7}{'RISK':<6}{'CONF':<6}CAR", "dim"))
    for r in results:
        title = r["title"] if len(r["title"]) <= 34 else r["title"][:31] + "..."
        print(f"  {r['rank']:<3}"
              + paint(f"{r['rank_score']:<7}", "bold")
              + paint(f"{r['match_score']:<7.0f}", MATCH_COLOR[r["match_band"]])
              + paint(f"{r['risk_score']:<6}", RISK_COLOR[r["risk_category"]])
              + paint(f"{r['confidence']:<6}", CONFIDENCE_COLOR[r["confidence_band"]])
              + title)

    for r in results:
        price = f"S${r['price']:,.0f}" if r["price"] is not None else "price unknown"
        pick = paint("  [AI pick]", "cyan") if r.get("ai_picked") else ""
        print("\n" + paint("-" * WIDTH, "dim"))
        print(paint(f"#{r['rank']}  {r['title']}", "bold") + pick)
        print(f"    {paint(r['platform'], 'cyan')}  |  {paint(price, 'bold')}")
        print(paint(f"    {r['url']}", "dim"))

        print()
        print(f"    {'Overall':<12}" + paint(r["risk_label"], "bold", RISK_COLOR[r["risk_category"]]))
        print(f"    {'Preference':<12}{bar(r['match_score'], MATCH_COLOR[r['match_band']])} "
              f"{r['match_score']:>5.0f}  " + paint(r["match_band"], MATCH_COLOR[r["match_band"]]))
        print(f"    {'Risk':<12}{bar(r['risk_score'], RISK_COLOR[r['risk_category']])} "
              f"{r['risk_score']:>5}  " + paint(r["risk_category"], RISK_COLOR[r["risk_category"]]))
        print(f"    {'Confidence':<12}{bar(r['confidence'], CONFIDENCE_COLOR[r['confidence_band']])} "
              f"{r['confidence']:>5}  " + paint(r["confidence_band"], CONFIDENCE_COLOR[r["confidence_band"]]))
        print(f"    {'Rank score':<12}" + paint(r["rank_score"], "bold"))

        if r.get("reject_reasons"):
            print("\n" + paint("    Rejected because:", "bold", "red"))
            for reason in r["reject_reasons"]:
                print(paint(f"      - {reason}", "red"))

        if r.get("warnings"):
            print("\n    Warnings:")
            for warning in r["warnings"]:
                print(warning_line(warning))

        if r.get("unknown_fields"):
            print(paint("\n    Could not verify: " + ", ".join(r["unknown_fields"]), "dim"))

        if r.get("ai_reason"):
            print("\n    Why the AI picked it:")
            print(paint(textwrap.fill(r["ai_reason"], width=WIDTH - 10,
                                      initial_indent="      ",
                                      subsequent_indent="      "), "cyan"))

    print("\n" + paint("=" * WIDTH, "cyan"))


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear

if __name__ == "__main__":
    print(collect_input())

def loading_animation(stop_event):
    """Display an animated three-dot loading message."""
    dots = 0

    while not stop_event.is_set():
        dots = (dots % 3) + 1

        message = "  AI is analyzing your preferences" + "." * dots

        # Clear the entire line, then print the updated message
        print(
            "\033[2K\r" + paint(message, "cyan"),
            end="",
            flush=True
        )

        time.sleep(0.4)

    # Clear the loading line when finished
    print("\033[2K\r", end="", flush=True)


def run_with_loading(function, *args, **kwargs):
    """Run a function while displaying the loading animation."""
    stop_event = threading.Event()

    thread = threading.Thread(
        target=loading_animation,
        args=(stop_event,),
        daemon=True
    )

    thread.start()

    try:
        result = function(*args, **kwargs)
    finally:
        stop_event.set()
        thread.join()

    return result