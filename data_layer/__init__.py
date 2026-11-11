from .datastore import DataStore, JsonStore
from .listing_normalizer import (
    CarousellNormalizer,
    ListingNormalizer,
    SgcarmartNormalizer,
)
from .listing_repository import ListingRepository

 
# Where each platform's scraped listings are kept (passed to ListingRepository).
DEFAULT_SOURCES = {
    "carousell": "data/carousell_listings.json",
    "sgcarmart": "data/sgcarmart_listings.json",
}