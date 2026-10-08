import io_manager as io
import ai_manager as ai
import logic_manager as logic
import data_manager as data

def main():

    
    io.print_banner()
    user_input = io.collect_input()
    if len(user_input) == 1:#if user only input "Load Recommendation" then load the previous recommendation
        io.display(data.load())
        return
    data.save_user_input(user_input) #new

    # io.print_json(user_input)

    listings = data.load_listings()[40:60]

    # io.print_json(listings[0])

    ai_response = ai.enrich(user_input, listings)
    results = logic.evaluate_recommendations(ai_response, listings, user_input)
    data.save(results)
    io.display(results)

if __name__ == "__main__":
    main()
