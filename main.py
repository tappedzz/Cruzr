import io_manager as io
import logic_manager as logic
import data_manager as data
from ai_layer.client import InvalidAPIKeyError, LLMError
from ai_layer import build_engine



def main():
    ai_engine = build_engine()

    while True:
        io.print_banner()

        user_input = io.collect_input()

        if user_input.get("new_or_load") == "Quit":
            break
            
        if user_input.get("new_or_load") == "Load Recommendation":
            previous = data.load()

            if previous is None:
                print("\nNo saved recommendations found. Choose B to search for new cars.")
                continue
            else:
                choice=io.display(previous)
                if choice != "restart":
                    break
            continue

        data.save_user_input(user_input)

        listings = data.load_listings()
        try:
            ai_response = io.run_with_loading(
                ai_engine.recommend,
                user_input,
                listings
            )
        except InvalidAPIKeyError as exc:
            print("\n" + io.paint(str(exc), "red"))
            break
        except LLMError as exc:
            print("\n" + io.paint(f"AI request failed: {exc}", "red"))
            break

        results = logic.evaluate_recommendations(
            ai_response,
            listings,
            user_input
        )

        data.save(results)
        choice=io.display(results)
        if choice != "restart":
            break

    print("\n" + io.paint("Thank You for Cruzing with us! Goodbye!", "yellow"))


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
    print(InputHandler(OutputDisplay(), questions).collect_input())


if __name__ == "__main__":
    try:
        # debug()
        main()
    except (KeyboardInterrupt, EOFError):
        print(
            "\n"
            + io.paint(
                "Thank You for Cruzing with us! Goodbye!",
                "yellow"
            )
        )