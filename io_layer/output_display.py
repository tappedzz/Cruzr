import json
import os
import sys
import textwrap
import threading
import time


class OutputDisplay:
    """Colour helpers and everything that prints to the terminal."""

    USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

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
    SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    # ------------------------------------------------------------------
    # Colour helpers
    # ------------------------------------------------------------------

    #refer to validate_input on how to use
    def hyperlink(self, url, text):
            return f"    \033]8;;{url}\033\\{text}\033]8;;\033\\"

    def paint(self, text, *styles):
        if not self.USE_COLOR:
            return str(text)
        codes = ";".join(self.STYLES[s] for s in styles)
        return f"\033[{codes}m{text}\033[0m"

    def bar(self, value, color, width=20):
        filled = round(width * max(0, min(value, 100)) / 100)
        return self.paint("█" * filled, color) + self.paint("░" * (width - filled), "dim")

    def importancecolor(self, weight):
        if weight >=15:
            return "High", "red"
        if weight >=10:
            return "Medium", "yellow"
        else:
            return "Low", "cyan"

    def warning_line(self, text):
        # risk reasons carry their points, e.g. "Accident history (+30)"
        return self.paint(f"      ! {text}", "red" if "(+" in text else "yellow")

    # ------------------------------------------------------------------
    # Headers, questions and errors
    # ------------------------------------------------------------------

    def print_banner(self):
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
            print("  " + self.paint(line, "bold", color))

        print()
        print("  " + self.paint("AI-powered used car recommendations", "bold"))
        print("  " + self.paint("Answer a few questions and we'll shortlist the best listings for you.", "dim"))

    def print_section_header(self, title, color="cyan"):
        """Print a styled section header matching the recommendation display."""
        label = f" {title} "
        linelength = self.WIDTH * 9//10
        print()
        print(
            "  " + self.paint("━━", color)
            + self.paint(label, "bold", color)
            + self.paint("━" * max(0, linelength - 4 - len(label)), color)    )
        # print("\n" + paint("=" * WIDTH, "cyan"))
        # print(paint(f"  {title}", "bold", "cyan"))
        # print(paint("=" * WIDTH, "cyan"))

    def print_question_header(self, question_num, total_questions):
        """Print the question number/progress indicator."""
        bar_width=30
        filled = round(bar_width * question_num / total_questions)
        percent = round(100 * question_num / total_questions)
        print()
        print(
                "  " + self.paint(f"QUESTION {question_num:>2} / {total_questions}", "bold", "cyan")
                + "  " + self.paint("█" * filled, "cyan") + self.paint("░" * (bar_width - filled), "dim") + " "
                + self.paint(f"{percent}%", "dim")
        )

        print(self.paint("  " + "-" * (self.WIDTH - 2), "dim"))

    def print_choices(self, choices, compact=False):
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
                    + self.paint(f"{choice})", "bold", "cyan")
                    + f" {value}"
                )

    def print_input_error(self, message):
        """Print a consistently styled validation error."""
        print(
            self.paint(
                f"      ! {message}",
                "yellow"
            )
        )

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------

    def display_recommendation_details(self, result):
        """Display a detailed breakdown for one recommendation."""

        listing = result.get("listing", {})

        self.__show_header(result)

        # ------------------------------------------------------------------
        # Listing information
        # ------------------------------------------------------------------

        self.print_section_header("LISTING DETAILS")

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

        self.print_section_header("PREFERENCE MATCH")

        print(
            f"    Score: "
            + self.paint(
                f"{result['match_score']:.0f}",
                "bold",
                self.MATCH_COLOR[result["match_band"]]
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
                status = self.paint(f"? Unknown  -{item['unknown_penalty']}", "yellow")
                print(f"    {factor:<18}{status}")
            elif penalty > 0:
                print(
                    f"    {factor:<18}"
                    + self.paint(f"-{penalty:.1f}", "red")
                )
                if flag:
                    print(f"      {flag}")
            elif not item.get("wanted", True):
                print(f"    {factor:<18}" + self.paint("— No preference", "dim"))
            else:
                print(
                    f"    {factor:<18}"
                    + self.paint("✓ Match", "green")
                )

        # ------------------------------------------------------------------
        # Risk
        # ------------------------------------------------------------------

        self.print_section_header("RISK")

        print(
            f"    Score: "
            + self.paint(
                f"{result['risk_score']}",
                "bold",
                self.RISK_COLOR[result["risk_category"]]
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
                        + self.paint("✓", "green")
                        + f" {reason}"
                    )
                elif item.get("unknown"):
                    # not stated in the listing, so a smaller penalty was added
                    print(
                        f"    {factor:<22}"
                        + self.paint(f"? +{points}", "yellow")
                    )
                    print(self.paint(f"      {reason}", "yellow"))
                else:
                    # confirmed problem
                    print(
                        f"    {factor:<22}"
                        + self.paint(f"! +{points}", "red")
                    )
                    print(f"      {reason}")

        # ------------------------------------------------------------------
        # Confidence
        # ------------------------------------------------------------------

        self.print_section_header("CONFIDENCE")


        confidence = result["confidence"]
        color = self.CONFIDENCE_COLOR[result["confidence_band"]]

        breakdown = result.get("confidence_breakdown", [])
        yes = [item for item in breakdown if item.get("verified")]
        no = [item for item in breakdown if not item.get("verified")]

        print()
        print(
            f"    {'Score':<8}{self.bar(confidence, color)}   "
            + self.paint(f"{confidence:>3.0f}", "bold", color)
            + "   " + self.paint(result["confidence_band"], color)
        )

        print(self.paint(f"    {len(yes)} of {len(breakdown)} details stated in the listing", "dim"))

        if yes:
            print()
            print(self.paint("    Stated in listing:", "bold"))
            for item in yes:
                label = self.CONFIDENCE_LABELS.get(item["field"], item["field"].replace("_", " ").capitalize())
                print("    " + self.paint(f"✓ {label}", "green"))

        if no:
                print()
                print(self.paint("    Not stated in listing:", "bold"))
                for item in no:
                    IMPORTANCE={15: "High importance", 10: "Medium importance", 5: "Low importance"}
                    ratings_lost = item["weight"]
                    level, level_color = self.importancecolor(ratings_lost)
                    label = self.CONFIDENCE_LABELS.get(item["field"], item["field"].replace("_", " ").capitalize())
                    print("    " + self.paint(f"• {label:<22}", level_color) + self.paint(f"-{ratings_lost:<4}", level_color) + self.paint(IMPORTANCE.get(ratings_lost), level_color))

        # ------------------------------------------------------------------
        # Rank
        # ------------------------------------------------------------------

        self.print_section_header("RANK SCORE")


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
            self.paint(
                f"    Final rank score: {rank['final_score']:.1f}",
                "bold"
            )
        )

        # ------------------------------------------------------------------
        # AI reasoning
        # ------------------------------------------------------------------

        if result.get("ai_reason"):
            self.print_section_header("WHY THE AI PICKED IT")

            print(
                self.paint(
                    textwrap.fill(
                        result["ai_reason"],
                        width=self.WIDTH - 10,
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

        self.print_section_header("INSURANCE RECOMMENDATION")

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
                    width=self.WIDTH - 10,
                    initial_indent="      - ",
                    subsequent_indent="        "
                )
                print(self.paint(wrapped_reason, "cyan"))

        alternatives = insurance.get("alternatives", [])

        if alternatives:
            print("\n    Alternatives to consider:")

            for alternative in alternatives:
                name = coverage_names.get(alternative, alternative)
                print(f"      - {name}")

        print(
            self.paint(
                "    General guidance only; confirm coverage and "
                "eligibility with an insurer.",
                "dim"
            )
        )

    def __show_header(self, result: dict):
        """Rank banner, title, platform, price and listing link."""
        print("\n" + self.paint("━" * self.WIDTH, "cyan"))
        print(
            self.paint(
                f"  RECOMMENDATION #{result['rank']}",
                "bold",
                "cyan"
            )
        )
        print(self.paint("━" * self.WIDTH, "cyan"))

        print()
        print(f"    {self.paint(result['title'], 'bold')}")

        price = (
            f"S${result['price']:,.0f}"
            if result["price"] is not None
            else "Price unknown"
        )

        print(f"    {self.paint(result['platform'], 'cyan')}  |  {self.paint(price, 'bold')}")

        if result.get("url"):
            print(self.hyperlink(result['url'], "Click here to view "+ self.paint(f"{result['title']}", "bold") + " on " + self.paint(f"{result['platform']}!", "bold")))

    def display(self, results):
        """Display recommendation summary with bars and allow detail selection."""

        if not results:
            print("\n" + self.paint("No suitable cars found. Please start a new search.", "yellow"))
            return "restart" #goes straight back to qn 1

        while True:
            print("\n" + self.paint("=" * self.WIDTH, "cyan"))
            print(
                self.paint(
                    f"  TOP {len(results)} RECOMMENDATIONS",
                    "bold",
                    "cyan"
                )
            )
            print(self.paint("=" * self.WIDTH, "cyan"))

            for result in results:
                price = (
                    f"S${result['price']:,.0f}"
                    if result["price"] is not None
                    else "Price unknown"
                )

                # Each recommendation is a card with a border down the left
                edge = self.paint("│", "dim")

                # Rank badge, gold for the top pick
                badge_color = "yellow" if result["rank"] == 1 else "cyan"
                badge = self.paint(f" #{result['rank']} ", "reverse", "bold", badge_color)

                print()
                print(
                    "  " + self.paint("╭─", "dim") + badge
                    + self.paint("─ ", "dim") + self.paint(result["title"], "bold")
                )

                print(
                    f"  {edge}  {self.paint(result['platform'], 'cyan')}"
                    + self.paint("  ·  ", "dim")
                    + self.paint(price, "bold", "green")
                )
                print(f"  {edge}")

                # Preference, risk and confidence bars
                scores = [
                    ("Preference", result["match_score"], result["match_band"], self.MATCH_COLOR),
                    ("Risk", result["risk_score"], result["risk_category"], self.RISK_COLOR),
                    ("Confidence", result["confidence"], result["confidence_band"], self.CONFIDENCE_COLOR),
                ]

                # a blank bordered line after each bar so the rows don't look crammed
                for label, value, band, colors in scores:
                    color = colors[band]
                    print(
                        f"  {edge}  {label:<14}{self.bar(value, color)}   "
                        + self.paint(f"{value:>3.0f}", "bold", color)
                        + "   " + self.paint(band, color)
                    )
                    print(f"  {edge}")

                # Rank score, set apart by a thin divider
                print(f"  {edge}  " + self.paint("─" * 14, "dim"))
                print(
                    f"  {edge}  {'Rank score':<14}"
                    + self.paint(f"{result['rank_score']:.1f}", "bold", "magenta")
                )
                print("  " + self.paint("╰" + "─" * (self.WIDTH - 3), "dim"))
                print()

            print()
            print(self.paint("-" * self.WIDTH, "dim"))
            print("  Enter a recommendation number to view its details.")
            print("  Enter Q to exit.")
            print("  Enter 'back' to start a new search.")
            print(self.paint("-" * self.WIDTH, "dim"))

            while True:
                choice = input(
                    "  " + self.paint(">", "bold", "cyan") + " "
                ).strip().lower()

                if choice in ("q", "quit", "exit"):
                    return

                elif choice=="back":
                    return "restart"

                try:
                    number = int(choice)
                except ValueError:
                    self.print_input_error(
                        f"Please enter a number from 1 to {len(results)}, Q, or 'back'."
                    )
                    continue

                if not 1 <= number <= len(results):
                    self.print_input_error(
                        f"Please enter a number from 1 to {len(results)}, or Q, or 'back'."
                    )
                    continue

                # Show detailed breakdown for selected car
                self.display_recommendation_details(results[number - 1])

                print()
                print(self.paint("-" * self.WIDTH, "dim"))
                input(
                    "  Press Enter to return to the recommendation list..."
                )
                break

    # ------------------------------------------------------------------
    # Debugging and loading spinner
    # ------------------------------------------------------------------

    def print_json(self, c):
        """Pretty print json for debugging"""
        print(json.dumps(c, indent=4, ensure_ascii=False)) #formatted such that ℄ doesnt appear

    def run_with_loading(self, function, *args, **kwargs):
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
                    "  " + self.paint(self.SPINNER[frame % len(self.SPINNER)], "bold", "cyan")
                    + " " + self.paint("AI is analyzing your preferences", "cyan")
                    + self.paint(f"  {elapsed:4.1f}s", "dim")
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
            "  " + self.paint("✓", "bold", "green") + " "
            + self.paint(f"Analysis complete in {time.time() - start:.1f}s", "green")
        )

        return outcome["result"]


if OutputDisplay.USE_COLOR and os.name == "nt":
    os.system("")  # turns on ANSI colours in older Windows consoles
