class StartupError(Exception):
    """Something the user must fix before the app is able to run.

    Raised while main() wires the app together:
      - a missing API key (AIConfig.from_env)
      - no scraped listings to recommend from (ListingRepository)
    """
