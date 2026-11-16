from ai_layer.client import InvalidAPIKeyError, LLMError
from ai_layer import build_engine
from io_layer.questions import QuestionFactory
from io_layer.inputhandler import InputHandler
from io_layer.output_display import OutputDisplay
from data_layer.datastore import JsonStore
from data_layer.listing_repository import ListingRepository
import schemas
from logic_layer.listing_evaluator import ListingEvaluator
from logic_layer.match.budget_check import BudgetCheck
from shared.errors import StartupError
from shared.user_preferences import UserPreferences

def main():
    try:
        output = OutputDisplay()
        ai_engine = build_engine()
        data = JsonStore()
        listings = ListingRepository(data, {
            "carousell": "data/carousell_listings.json",
            "sgcarmart": "data/sgcarmart_listings.json",
        })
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

        data.save(user_input, data.USER_INPUT_FILE)
        all_listings = listings.load_listings()

        try:
            ai_response = output.run_with_loading(
                ai_engine.recommend,
                user_input,
                BudgetCheck.filter_over_budget(all_listings, user_input.get("budget")),
            )
        except InvalidAPIKeyError as exc:
            print("\n" + output.paint(str(exc), "red"))
            break
        except LLMError as exc:
            print("\n" + output.paint(f"AI request failed: {exc}", "red"))
            break
        except ValueError as exc:
            print("\n" + output.paint(
                f"AI returned an unusable response: {exc}", "red"
            ))
            continue

        evaluations = evaluator.evaluate_recommendations(
            ai_response,
            all_listings,
            UserPreferences(user_input)
        )
        results = [evaluation.to_dict() for evaluation in evaluations]

        data.save(results, data.DATA_FILE)
        choice = inputhandler.recommendation_menu(results)
        if choice != "restart":
            break

    print("\n" + output.paint("Thank You for Cruzing with us! Goodbye!", "yellow"))


def debug(): # use this to test for visuals . Remove after main() has implemented the necessary changes 
    import schemas
    import data_manager as data
    from io_layer.questions import QuestionFactory
    from io_layer.inputhandler import InputHandler
    from io_layer.output_display import OutputDisplay
    listings = data.load_listings()
    factory = QuestionFactory(
            valid_brands=data.get_unique_brands(listings),
            car_types=schemas.CAR_TYPES,
        )
    questions = factory.build_all(schemas.USER_INPUT_SCHEMA)
    # print(InputHandler(OutputDisplay(), questions).collect_input())
    previous = data.load(JsonStore.DATA_FILE)
    output = OutputDisplay()
    input = InputHandler(OutputDisplay(), questions)
    test = input.recommendation_menu(previous)



if __name__ == "__main__":
    output = OutputDisplay()
    try:
        # debug()
        main()
    except (KeyboardInterrupt, EOFError):
        print(
            "\n"
            + output.paint(
                "Thank You for Cruzing with us! Goodbye!",
                "yellow"
            )
        )