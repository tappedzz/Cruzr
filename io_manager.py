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

#refer to validate_input on how to use
def hyperlink(url, text):
        return f"    \033]8;;{url}\033\\{text}\033]8;;\033\\"


#conidence score mapping
CONFIDENCE_LABELS ={
    "accident_history": "Accident history",
    "service_records": "Service records",
    "coe_left_months": "COE remaining",
    "mileage_km": "Mileage",
    "reg_date": "Registration date",
    "owners": "No. of owners",
    "price": "Price",
    "transmission": "Transmission",
    "fuel_type": "Fuel type",
    "seats":"Seats",
    "car_type":"Car type",
}
STYLES = {"bold": "1", "dim": "2", "reverse": "7", "red": "31", "green": "32",
          "yellow": "33", "cyan": "36", "magenta": "35",
          "blue": "34", "bright_cyan": "96", "bright_blue": "94",
          "bright_magenta": "95"}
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
    return paint("█" * filled, color) + paint("░" * (width - filled), "dim")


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
    # gradient changing
    gradient = ["bright_cyan", "bright_cyan", "cyan", "cyan",
                "bright_blue", "bright_blue", "blue", "blue"]
    lines = BANNER.strip("\n").split("\n")

    print()
    for line, color in zip(lines, gradient):
        print("  " + paint(line, "bold", color))

    print()
    print("  " + paint("AI-powered used car recommendations", "bold"))
    print("  " + paint("Answer a few questions and we'll shortlist the best listings for you.", "dim"))

def print_section_header(title, color="cyan"):
    """Print a styled section header matching the recommendation display."""
    label = f" {title} "
    linelength = WIDTH * 9//10
    print()
    print(
        "  " + paint("━━", color)
        + paint(label, "bold", color)
        + paint("━" * max(0, linelength - 4 - len(label)), color)    )
    # print("\n" + paint("=" * WIDTH, "cyan"))
    # print(paint(f"  {title}", "bold", "cyan"))
    # print(paint("=" * WIDTH, "cyan"))


def print_question_header(question_num, total_questions):
    """Print the question number/progress indicator."""
    bar_width=30
    filled = round(bar_width * question_num / total_questions)
    percent = round(100 * question_num / total_questions)
    print()
    print(
            "  " + paint(f"QUESTION {question_num:>2} / {total_questions}", "bold", "cyan")
            + "  " + paint("█" * filled, "cyan") + paint("░" * (bar_width - filled), "dim") + " "
            + paint(f"{percent}%", "dim")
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
    # TODO: Proper input validation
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

def display_recommendation_details(result):
    """Display a detailed breakdown for one recommendation."""

    listing = result.get("listing", {})

    print("\n" + paint("━" * WIDTH, "cyan"))
    print(
        paint(
            f"  RECOMMENDATION #{result['rank']}",
            "bold",
            "cyan"
        )
    )
    print(paint("━" * WIDTH, "cyan"))

    print()
    print(f"    {paint(result['title'], 'bold')}")

    price = (
        f"S${result['price']:,.0f}"
        if result["price"] is not None
        else "Price unknown"
    )

    print(f"    {paint(result['platform'], 'cyan')}  |  {paint(price, 'bold')}")

    if result.get("url"):
        print(hyperlink(result['url'], "Click here to view "+ paint(f"{result['title']}", "bold") + " on " + paint(f"{result['platform']}!", "bold")))

    # ------------------------------------------------------------------
    # Listing information
    # ------------------------------------------------------------------

    print_section_header("LISTING DETAILS")

    listing_fields = [
        ("Make", listing.get("make")),
        ("Model", listing.get("model")),
        ("Car type", listing.get("car_type")),
        ("Mileage", listing.get("mileage_km")),
        ("Registration", listing.get("reg_date")),
        ("COE left", listing.get("coe_left_months")),
        ("Depreciation", listing.get("depreciation_yr")),
        ("Owners", listing.get("owners")),
        ("Transmission", listing.get("transmission")),
        ("Fuel type", listing.get("fuel_type"))
    ]

    for label, value in listing_fields:
        if value is not None:
            if label == "Mileage":
                value = f"{value:,.0f} km"
            elif label == "COE left":
                value = f"{value} months"

            print(f"    {label:<16}{value}")

    # ------------------------------------------------------------------
    # Preference
    # ------------------------------------------------------------------

    print_section_header("PREFERENCE MATCH")

    print(
        f"    Score: "
        + paint(
            f"{result['match_score']:.0f}",
            "bold",
            MATCH_COLOR[result["match_band"]]
        )
        + f"  {result['match_band']}"
    )

    print()

    for item in result.get("match_breakdown", []):
        factor = item["factor"]
        penalty = item["penalty"]
        unknown = item["unknown"]
        flag = item["flag"]

        if unknown:
            status = paint(f"? Unknown  -{item['unknown_penalty']}", "yellow")
            print(f"    {factor:<18}{status}")
        elif penalty > 0:
            print(
                f"    {factor:<18}"
                + paint(f"-{penalty:.1f}", "red")
            )
            if flag:
                print(f"      {flag}")
        elif not item.get("wanted", True):
            print(f"    {factor:<18}" + paint("— No preference", "dim"))
        else:
            print(
                f"    {factor:<18}"
                + paint("✓ Match", "green")
            )

    # ------------------------------------------------------------------
    # Risk
    # ------------------------------------------------------------------

    print_section_header("RISK")

    print(
        f"    Score: "
        + paint(
            f"{result['risk_score']}",
            "bold",
            RISK_COLOR[result["risk_category"]]
        )
        + f"  {result['risk_category']}"
    )

    print()

    for item in result.get("risk_breakdown", []):
            factor = item["factor"]
            points = item["points"]
            reason = item["reason"]

            if points == 0:
                # confirmed fine
                print(
                    f"    {factor:<22}"
                    + paint("✓", "green")
                    + f" {reason}"
                )
            elif item.get("unknown"):
                # not stated in the listing, so a smaller penalty was added
                print(
                    f"    {factor:<22}"
                    + paint(f"? +{points}", "yellow")
                )
                print(paint(f"      {reason}", "yellow"))
            else:
                # confirmed problem
                print(
                    f"    {factor:<22}"
                    + paint(f"! +{points}", "red")
                )
                print(f"      {reason}")

    # ------------------------------------------------------------------
    # Confidence
    # ------------------------------------------------------------------

    print_section_header("CONFIDENCE")


    confidence = result["confidence"]
    color = CONFIDENCE_COLOR[result["confidence_band"]]
    stars = round(confidence / 20)

    breakdown = result.get("confidence_breakdown", [])
    yes = [item for item in breakdown if item.get("verified")]
    no = [item for item in breakdown if not item.get("verified")]

    print()
    print(
        "    " + paint("★" * stars, "bold", color)
        + paint("☆" * (5 - stars), "dim")
        + "    " + paint(f"{confidence} / 100", "bold", color)
        + "    " + paint(f"{result['confidence_band']}", color)
    )

    print(paint(f"    {len(yes)} of {len(breakdown)} details stated in the listing", "dim"))

    if yes:
        print()
        print(paint("     Stated in listing:", "bold"))
        for item in yes:
            label = CONFIDENCE_LABELS.get(item["field"], item["field"].replace("_", " ").capitalize())
            print("     " + paint(f"✓ {label}", "green"))

    if no:
        print()
        print(paint("     Not stated in listing:", "bold"))
        for item in no:
            stars_lost = item["weight"]/20
            label = CONFIDENCE_LABELS.get(item["field"], item["field"].replace("_", " ").capitalize())
            print("     " + paint(f"☆ {label:<22}", "yellow") + paint(f"-{stars_lost:g} ★", "yellow"))
    # print(
    #     f"    Score: "
    #     + paint(
    #         f"{result['confidence']}",
    #         "bold",
    #         CONFIDENCE_COLOR[result["confidence_band"]]
    #     )
    #     + f"  {result['confidence_band']}"
    # )

    # print()

    # for item in result.get("confidence_breakdown", []):
    #     field = CONFIDENCE_LABELS.get(item["field"], item["field"].replace("_", " ").capitalize())
    #     weight = item["weight"]

    #     if item["verified"]:
    #         print(
    #             f"    {field:<22}"
    #             + paint("✓ Verified", "green")
    #         )
    #     else:
    #         print(
    #             f"    {field:<22}"
    #             + paint(f"? Missing  -{weight}", "yellow")
    #         )

    # ------------------------------------------------------------------
    # Rank
    # ------------------------------------------------------------------

    print_section_header("RANK SCORE")


    rank = result["rank_breakdown"]

    print(
        f"    Preference contribution    {rank['match_contribution']:.1f}"
    )
    print(
        f"    Risk contribution          {rank['risk_contribution']:.1f}"
    )
    print(
        f"    Base score                 {rank['base_score']:.1f}"
    )
    print(
        f"    Confidence multiplier      {rank['confidence_multiplier']:.3f}"
    )

    print()
    print(
        paint(
            f"    Final rank score: {rank['final_score']:.1f}",
            "bold"
        )
    )

    # ------------------------------------------------------------------
    # AI reasoning
    # ------------------------------------------------------------------

    if result.get("ai_reason"):
        print_section_header("WHY THE AI PICKED IT")

        print(
            paint(
                textwrap.fill(
                    result["ai_reason"],
                    width=WIDTH - 10,
                    initial_indent="    ",
                    subsequent_indent="    "
                ),
                "cyan"
            )
        )

    # ------------------------------------------------------------------
    # Insurance recommendation
    # ------------------------------------------------------------------

    insurance = result.get("insurance", {})

    print_section_header("INSURANCE RECOMMENDATION")

    coverage_names = {
        "comprehensive": "Comprehensive",
        "third_party_fire_theft": "Third Party, Fire & Theft (TPFT)",
        "third_party_only": "Third Party Only (TPO)",
    }

    coverage = insurance.get("recommended_coverage")

    if coverage:
        print(
            f"    Recommended coverage: "
            f"{coverage_names.get(coverage, coverage)}"
        )
    else:
        print("    Recommended coverage: Insufficient information")

    reasons = insurance.get("reason", [])

    if reasons:
        print("\n    Why:")

        for reason in reasons:
            wrapped_reason = textwrap.fill(
                reason,
                width=WIDTH - 10,
                initial_indent="      - ",
                subsequent_indent="        "
            )
            print(paint(wrapped_reason, "cyan"))

    alternatives = insurance.get("alternatives", [])

    if alternatives:
        print("\n    Alternatives to consider:")

        for alternative in alternatives:
            name = coverage_names.get(alternative, alternative)
            print(f"      - {name}")

    print(
        paint(
            "    General guidance only; confirm coverage and "
            "eligibility with an insurer.",
            "dim"
        )
    )


def display(results):
    """Display recommendation summary with bars and allow detail selection."""

    if not results:
        print("\n" + paint("No suitable cars found. Please start a new search.", "yellow"))
        return "restart" #goes straight back to qn 1

    while True:
        print("\n" + paint("=" * WIDTH, "cyan"))
        print(
            paint(
                f"  TOP {len(results)} RECOMMENDATIONS",
                "bold",
                "cyan"
            )
        )
        print(paint("=" * WIDTH, "cyan"))

        for result in results:
            price = (
                f"S${result['price']:,.0f}"
                if result["price"] is not None
                else "Price unknown"
            )

            # Each recommendation is a card with a border down the left
            edge = paint("│", "dim")

            # Rank badge, gold for the top pick
            badge_color = "yellow" if result["rank"] == 1 else "cyan"
            badge = paint(f" #{result['rank']} ", "reverse", "bold", badge_color)

            print()
            print(
                "  " + paint("╭─", "dim") + badge
                + paint("─ ", "dim") + paint(result["title"], "bold")
            )

            print(
                f"  {edge}  {paint(result['platform'], 'cyan')}"
                + paint("  ·  ", "dim")
                + paint(price, "bold", "green")
            )
            print(f"  {edge}")

            # Preference, risk and confidence bars
            scores = [
                ("Preference", result["match_score"], result["match_band"], MATCH_COLOR),
                ("Risk", result["risk_score"], result["risk_category"], RISK_COLOR),
                ("Confidence", result["confidence"], result["confidence_band"], CONFIDENCE_COLOR),
            ]

            # a blank bordered line after each bar so the rows don't look crammed
            for label, value, band, colors in scores:
                color = colors[band]
                print(
                    f"  {edge}  {label:<14}{bar(value, color)}   "
                    + paint(f"{value:>3.0f}", "bold", color)
                    + "   " + paint(band, color)
                )
                print(f"  {edge}")

            # Rank score, set apart by a thin divider
            print(f"  {edge}  " + paint("─" * 14, "dim"))
            print(
                f"  {edge}  {'Rank score':<14}"
                + paint(f"{result['rank_score']:.1f}", "bold", "magenta")
            )
            print("  " + paint("╰" + "─" * (WIDTH - 3), "dim"))
            print()

        print()
        print(paint("-" * WIDTH, "dim"))
        print("  Enter a recommendation number to view its details.")
        print("  Enter Q to exit.")
        print("  Enter 'back' to start a new search.")
        print(paint("-" * WIDTH, "dim"))

        while True:
            choice = input(
                "  " + paint(">", "bold", "cyan") + " "
            ).strip().lower()

            if choice in ("q", "quit", "exit"):
                return

            elif choice=="back":
                return "restart"

            try:
                number = int(choice)
            except ValueError:
                print_input_error(
                    f"Please enter a number from 1 to {len(results)}, Q, or 'back'."
                )
                continue

            if not 1 <= number <= len(results):
                print_input_error(
                    f"Please enter a number from 1 to {len(results)}, or Q, or 'back'."
                )
                continue

            # Show detailed breakdown for selected car
            display_recommendation_details(results[number - 1])

            print()
            print(paint("-" * WIDTH, "dim"))
            input(
                "  Press Enter to return to the recommendation list..."
            )
            break


def print_json(c):
    """Pretty print json for debugging"""
    print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that \u2104 doesnt appear

if __name__ == "__main__":
    print(collect_input())

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def run_with_loading(function, *args, **kwargs):
    """Run a function in the background while showing a spinner.
    The main thread only animates, so Ctrl+C works immediately."""
    outcome = {}

    def worker():
        try:
            outcome["result"] = function(*args, **kwargs)
        except Exception as e:
            outcome["error"] = e

    thread = threading.Thread(
        target=worker,
        daemon=True
    )

    thread.start()

    start = time.time()
    frame = 0
    print("\033[?25l", end="")  # hide the cursor while spinning

    try:
        while thread.is_alive():
            elapsed = time.time() - start
            message = (
                "  " + paint(SPINNER[frame % len(SPINNER)], "bold", "cyan")
                + " " + paint("AI is analyzing your preferences", "cyan")
                + paint(f"  {elapsed:4.1f}s", "dim")
            )

            # Clear the entire line, then print the updated message
            print("\033[2K\r" + message, end="", flush=True)

            frame += 1
            time.sleep(0.1)
    finally:
        # clear the loading line and show the cursor again
        print("\033[2K\r\033[?25h", end="", flush=True)

    if "error" in outcome:
        raise outcome["error"]

    print(
        "  " + paint("✓", "bold", "green") + " "
        + paint(f"Analysis complete in {time.time() - start:.1f}s", "green")
    )

    return outcome["result"]
