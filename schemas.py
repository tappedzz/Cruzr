"""
Record shapes passed between the four modules.
io_manager -> ai_manager -> logic_manager -> data_manager
each will pass data as a dict. 

Define the boundary so we know what each module expects from another
"""

USER_INPUT_SCHEMA = {
    "car_type": {
        "prompt": "What type of car are you looking for? (e.g. SUV, sedan, hatchback)",
        "type": str, # TODO: change free-text to predefined options
    },
    "budget": {
        "prompt": "What is your maximum budget in SGD? (e.g. 50000)",
        "type": float,
        "min": 1,
        "max": 10_000_000,
    },
    "preferences": {
        "prompt": "Any other preferences?",
        "type": str,
    }
}
# Example of what collect_input() returns:
# {"car_type": "SUV", "budget": 80000.0}



