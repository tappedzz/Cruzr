"""Quick visual check of logic_manager on a few real listings.

Usage:
    python debug_logic.py                          5 random listings
    python debug_logic.py --seed 1                 same listings every time
    python debug_logic.py --count 10               show 10 listings
    python debug_logic.py --set budget=40000       override one saved answer
    python debug_logic.py --set max_mileage=50000 --set fuel_type=Hybrid
    python debug_logic.py --set car_type=suv,mpv --set brand=Toyota

No AI call or API key needed. Only scraped data is used, so the AI-assessment
fields (seats, accident history, service records) show as unknown for now.
User preferences are loaded from data/output/user_input.json (saved each time
main.py runs); if that file does not exist, DEFAULT_USER_INPUT is used.
--set works for budget, max_mileage, fuel_type, brand and car_type. For the
multiple-choice questions use the exact option text, e.g.
    --set "seater=Mid-size (7-seater)"
Listings are shown best-first by rank score, like the real pipeline.
"""
import random
import sys

import data_manager as data
import logic_manager as logic

# Same shape io_manager produces (multiple-choice answers are the option TEXT)
DEFAULT_USER_INPUT = {
    "car_type": ["suv", "sedan"],
    "budget": 80000.0,
    "seater": "Compact (5-seater)",
    "transmission": "Automatic transmission",
    "manufacturing_year": "Mid-range years (2018-2021)",
    "coe": "Moderate remaining COE (4-7 years remaining)",
    "max_mileage": 80000,
    "fuel_type": "Petrol",
    "brand": "",
}


def fmt(value, template="{}"):
    return template.format(value) if value is not None else "unknown"


def apply_overrides(user_input):
    """--set key=value overrides one saved answer, e.g. --set budget=60000"""
    user_input = dict(user_input)
    for i, arg in enumerate(sys.argv):
        if arg == "--set" and i + 1 < len(sys.argv):
            key, _, raw = sys.argv[i + 1].partition("=")
            if key == "car_type":
                value = [x.strip().lower() for x in raw.split(",")]
            else:
                try:
                    value = float(raw)
                except ValueError:
                    value = raw
            user_input[key] = value
    return user_input


def comparison_rows(listing, user_input):
    """(label, wanted, actual) for every preference the logic manager checks.
    Uses the same helpers as logic_manager, so you see exactly what the
    rules see."""
    L = logic
    budget = user_input.get("budget")
    min_year = L.preferred_min_year(user_input)
    min_coe = L.preferred_min_coe_years(user_input)
    max_mileage = L.preferred_max_mileage(user_input)
    coe_years = L.listing_coe_years(listing)
    return [
        ("budget", f"max S${budget:,.0f}" if budget else None,
                   listing.get("price")),
        ("car type", ", ".join(L.preferred_car_types(user_input) or []) or None,
                     listing.get("car_type")),
        ("seats", L.preferred_seats(user_input), listing.get("seats")),
        ("transmission", L.preferred_transmission(user_input),
                         L.listing_transmission(listing)),
        ("reg year", f"{min_year}+" if min_year else None,
                     L.listing_reg_year(listing)),
        ("COE years", f"{min_coe}+" if min_coe else None,
                      round(coe_years, 1) if coe_years is not None else None),
        ("mileage km", f"max {max_mileage:,.0f}" if max_mileage else None,
                       listing.get("mileage_km")),
        ("fuel type", L.preferred_fuel_type(user_input),
                      L.listing_fuel_type(listing)),
        ("brand", L.preferred_brand(user_input), L.listing_brand(listing)),
    ]


def missing_confidence_fields(listing):
    """Which weighted confidence fields the listing does not state,
    with the points each one costs."""
    missing = []
    for field, weight in logic.CONFIDENCE_WEIGHTS.items():
        value = (logic.listing_owners(listing) if field == "owners"
                 else listing.get(field))
        if value is None:
            missing.append(f"{field} (-{weight})")
    return missing


def print_list(label, items):
    print(f"  {label:<17}: " + ("none" if not items else ""))
    for item in items:
        print(f"      - {item}")


def show(n, listing, ev, user_input):
    print("\n" + "=" * 70)
    print(f"SAMPLE {n}: {listing.get('title')}  [{listing.get('platform')}]")
    print(f"  {listing.get('url')}")
    print("-" * 70)

    print(f"  {'FIELD':<14}{'USER WANTS':<22}{'LISTING HAS'}")
    for label, wanted, actual in comparison_rows(listing, user_input):
        wanted_txt = "(no preference)" if wanted is None else str(wanted)
        if actual is None:
            actual_txt = "unknown"
        elif isinstance(actual, float) and actual > 1000:
            actual_txt = f"{actual:,.0f}"
        else:
            actual_txt = str(actual)
        print(f"  {label:<14}{wanted_txt:<22}{actual_txt}")
    print(f"  {'owners':<14}{'-':<22}{fmt(listing.get('owners'))}")

    print("-" * 70)
    print("RESULT")
    print(f"  rank           : #{ev.get('rank', '-')}   (rank score {ev['rank_score']})")
    print(f"  route          : {ev['route']}")
    print(f"  label          : {ev['risk_label']}")
    print(f"  match          : {ev['match_score']}  ({ev['match_band']})")
    print(f"  risk           : {ev['risk_score']}  ({ev['risk_category']})")
    print(f"  confidence     : {ev['confidence']}%  ({ev['confidence_band']})")
    print(f"  rejected       : {ev['rejected']}")
    print_list("reject reasons", ev["reject_reasons"])
    print_list("warnings", ev["warnings"])
    print_list("mismatches", ev["match_flags"])
    print_list("risk reasons", ev["risk_reasons"])
    print_list("unknown fields", ev["unknown_fields"])
    print_list("lowers confidence", missing_confidence_fields(listing))


def get_arg(name, cast, default=None):
    if name in sys.argv:
        return cast(sys.argv[sys.argv.index(name) + 1])
    return default


def main():
    seed = get_arg("--seed", int)
    count = get_arg("--count", int, 5)

    user_input = apply_overrides(
        data.load(data.USER_INPUT_FILE) or DEFAULT_USER_INPUT)
    print("USER PREFERENCES USED:")
    for key, value in user_input.items():
        print(f"  {key}: {value}")

    listings = data.load_listings()
    random.seed(seed)
    sample = random.sample(listings, min(count, len(listings)))

    # Evaluate, then rank best-first the same way evaluate_recommendations does
    evaluated = [(listing, logic.evaluate(listing, user_input))
                 for listing in sample]
    evaluated.sort(key=lambda pair: (pair[1]["rejected"], -pair[1]["rank_score"]))
    for rank, (_, ev) in enumerate(evaluated, 1):
        ev["rank"] = rank

    for n, (listing, ev) in enumerate(evaluated, 1):
        show(n, listing, ev, user_input)

    print("\n" + "=" * 70)
    print("RANKING SUMMARY")
    print(f"  {'#':<3}{'RANK':<7}{'MATCH':<8}{'RISK':<7}{'CONF':<7}{'ROUTE':<15}TITLE")
    for _, ev in evaluated:
        print(f"  {ev['rank']:<3}{ev['rank_score']:<7}{ev['match_score']:<8}"
              f"{ev['risk_score']:<7}{ev['confidence']:<7}{ev['route']:<15}{ev['title']}")


if __name__ == "__main__":
    main()