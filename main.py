import io_manager as io
import ai_manager as ai
import logic_manager as logic
import data_manager as data

def main():
    record = io.collect_input()

    io.print_json(record)

    listings = data.load(data.CAROUSELL_LISTINGS)

    io.print_json(listings[0])

    record = ai.enrich(record, listings)
    record = logic.evaluate(record)
    data.save(record)
    io.display(record)

if __name__ == "__main__":
    main()
