import io_manager as io
import ai_manager as ai
import logic_manager as logic
import data_manager as data
import debug


def main():
    io.print_banner()

    if debug.DEBUG:
        user_input = debug.USER_INPUT
        print("\n[DEBUG] Using predefined user preferences.")
    else:
        user_input = io.collect_input()

    if user_input.get("new_or_load") == "Load Recommendation":
        previous = data.load()

        if previous is None:
            print("\nNo saved recommendations found. Choose B to search for new cars.")
        else:
            io.display(previous)

        return

    data.save_user_input(user_input)

    listings = data.load_listings()

    ai_response = io.run_with_loading(
        ai.enrich,
        user_input,
        listings
    )

    results = logic.evaluate_recommendations(
        ai_response,
        listings,
        user_input
    )

    data.save(results)

    io.display(results)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(
            "\n"
            + io.paint(
                "Thank You for Cruizing with us! Goodbye!",
                "yellow"
            )
        )