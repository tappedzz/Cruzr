import os
import traceback

from ai_layer import build_engine
from io_layer.questions import QuestionFactory
from io_layer.inputhandler import InputHandler
from io_layer.output_display import OutputDisplay
from data_layer.datastore import JsonStore
from data_layer.listing_repository import ListingRepository
import schemas
from logic_layer.listing_evaluator import ListingEvaluator
from logic_layer.match.budget_check import BudgetCheck
from shared.errors import (
    AppError,
    InvalidAPIKeyError,
    LLMError,
    PersistenceError,
    StartupError,
)
from shared.user_preferences import UserPreferences

def main():
    output = OutputDisplay()
    try:
        ai_engine = build_engine()
        data = JsonStore()
        listings = ListingRepository(data, {
            "carousell": "data/carousell_listings.json",
            "sgcarmart": "data/sgcarmart_listings.json",
        })
        all_listings = listings.load_listings()
        factory = QuestionFactory(
            valid_brands=listings.get_unique_brands(),
            car_types=schemas.CAR_TYPES,
        )
        evaluator = ListingEvaluator()
        questions = factory.build_all(schemas.USER_INPUT_SCHEMA)
        inputhandler = InputHandler(output, questions)
    except StartupError as exc:
        print("\n" + output.paint(str(exc), "red"))
        return


    while True:
        output.print_banner()
        user_input = inputhandler.collect_input()

        if user_input.get("new_or_load") == "Quit":
            break
            
        if user_input.get("new_or_load") == "Load Recommendation":
            previous = data.load(JsonStore.DATA_FILE)

            if previous is None:
                print("\nNo saved recommendations found. Choose B to search for new cars.")
                continue
            else:
                if inputhandler.recommendation_menu(previous) != "restart":
                    break
            continue

        try:
            ai_response = output.run_with_loading(
                ai_engine.recommend,
                user_input,
                BudgetCheck.filter_over_budget(all_listings, user_input.get("budget")),
            )
        except InvalidAPIKeyError as exc:
            print("\n" + output.paint(f"{exc}. Please ensure a valid API key to use "
                "AI recommendation engine."                      
                , "red"))
            continue # allow user to load existing recommendations; instead of exit
        except (LLMError, ValueError) as exc:
            print("\n" + output.paint(
                f"{exc}. AI functionality is unavailable right now; "
                "you can load existing recommendations, or try searching again.",
                "red",
            ))
            continue

        evaluations = evaluator.evaluate_recommendations(
            ai_response,
            all_listings,
            UserPreferences(user_input)
        )
        results = [evaluation.to_dict() for evaluation in evaluations]

        try:
            data.save(results, data.DATA_FILE)
        except PersistenceError as exc:
            print("\n" + output.paint(
                f"Failed to save: {exc}", "yellow"
            ))
        choice = inputhandler.recommendation_menu(results)
        if choice != "restart":
            break

    print("\n" + output.paint("Thank You for Cruzing with us! Goodbye!", "yellow"))


if __name__ == "__main__":
    output = OutputDisplay()
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(
            "\n"
            + output.paint(
                "Thank You for Cruzing with us! Goodbye!",
                "yellow"
            )
        )
    except AppError as exc:
        print("\n" + output.paint(str(exc), "red"), flush=True)
        raise SystemExit(1)
    except Exception as exc:
        print("\n" + output.paint(
            f"Something went wrong: {type(exc).__name__}: {exc}", "red"
        ), flush=True)
        print(output.paint(
            "  Run again with CRUZR_DEBUG=1 to see the full traceback.", "dim"
        ), flush=True)
        if os.getenv("CRUZR_DEBUG"):
            traceback.print_exc()
        raise SystemExit(1)
