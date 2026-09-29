import io_manager as io
import ai_manager as ai
import logic_manager as logic
import data_manager as data

def main():
    user_input = io.collect_input()
    data.save_user_input(user_input) #new

    # io.print_json(user_input)

    listings = data.load_listings()[40:60]

    # io.print_json(listings[0])

    ai_response = ai.enrich(user_input, listings)
    record = logic.evaluate(ai_response)
    data.save(record)
    io.display(record)

if __name__ == "__main__":
    main()
