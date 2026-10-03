"""Quick visual check of logic_manager on a few real listings.

Usage:
    python debug_logic.py                 random 3 listings
    python debug_logic.py --seed 1        same 3 listings every time
    python debug_logic.py --fake-ai       also inject made-up AI assessment
                                          fields so the risk rules fire
    python debug_logic.py --count 5       show 5 listings instead of 3

No AI call or API key needed. User preferences are loaded from
data/output/user_input.json (saved each time main.py runs); if that file
does not exist, DEFAULT_USER_INPUT below is used.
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

# Fake AI fields, one set per sample (cycled if --count is above 3)
FAKE_ASSESSMENTS = [
    {},  # untouched: shows how unknown data is handled
    {"seats": 5, "accident_history": True, "service_records": "none",
     "other_issues": ["tyres", "aircon"]},
    {"seats": 7, "accident_history": False, "service_records": "full",
     "num_owners": 4,
     "other_issues": ["flood_damage", "engine_gearbox", "warning_lights"]},
]


def fmt(value, template="{}"):
    return template.format(value) if value is not None else "unknown"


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
        ("mileage km", f"max {max_mileage:,}" if max_mileage else None,
                       listing.get("mileage_km")),
        ("fuel type", L.preferred_fuel_type(user_input),
                      L.listing_fuel_type(listing)),
        ("brand", L.preferred_brand(user_input), L.listing_brand(listing)),
    ]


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
    print(f"  route         : {ev['route']}")
    print(f"  match score   : {ev['match_score']}  ({ev['match_band']})")
    print(f"  confidence    : {ev.get('confidence', 'not added yet')}")
    print(f"  risk          : {ev['risk_score']}  ({ev['risk_category']})")
    print(f"  rejected      : {ev['rejected']}")
    for label, key in [("reject reasons", "reject_reasons"),
                       ("mismatches", "match_flags"),
                       ("risk reasons", "risk_reasons"),
                       ("unknown fields", "unknown_fields")]:
        items = ev[key]
        print(f"  {label:<14}: " + ("none" if not items else ""))
        for item in items:
            print(f"      - {item}")


def get_arg(name, cast, default=None):
    if name in sys.argv:
        return cast(sys.argv[sys.argv.index(name) + 1])
    return default


def main():
    seed = get_arg("--seed", int)
    count = get_arg("--count", int, 3)
    fake_ai = "--fake-ai" in sys.argv

    user_input = data.load(data.USER_INPUT_FILE) or DEFAULT_USER_INPUT
    print("USER PREFERENCES USED:")
    for key, value in user_input.items():
        print(f"  {key}: {value}")

    listings = data.load_listings()
    random.seed(seed)
    sample = random.sample(listings, min(count, len(listings)))

    for n, listing in enumerate(sample, 1):
        record = dict(listing)
        if fake_ai:
            record.update(FAKE_ASSESSMENTS[(n - 1) % len(FAKE_ASSESSMENTS)])
        show(n, record, logic.evaluate(record, user_input), user_input)


if __name__ == "__main__":
    main()