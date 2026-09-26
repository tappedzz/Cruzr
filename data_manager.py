import json

DATA_FILE = "data/output/results.json"
CAROUSELL_LISTINGS = "data/carousell_listings.json"
SGCARMART_LISTINGS = "data/sgcarmart_listings.json"

def load(path=DATA_FILE):
    with open(path, 'r') as f:
        contents = json.load(f)
    # TODO: Error Handling
    return contents


def save(record, path=DATA_FILE):
    raise NotImplementedError  # TODO


def query(listings, filter_fn):
    raise NotImplementedError  # TODO
