# INF1103-Project

Purchasing a used car is a daunting process. Buyers in Singapore face hundreds of listings across different websites, each with different prices, mileage, ages, brands, and conditions. Most people do not even know what they want, and sorting manually is slow and overwhelming, which can lead to poor decisions or overpaying. This is especially true for first-time buyers and seasoned car owners alike, who want a short, trustworthy shortlist instead of a long list to sort through themselves.

Cruzr is an AI-powered application built to solve this. It narrows hundreds of scrapped Singapore used-car listings to a simple top five, each with a risk score, a confidence score, and plain-language warnings. The app analyses the user’s preferences, matches them against currently listed used cars, and explains why it made each recommendation. This saves time, reduces decision fatigue, and helps buyers make more informed decisions, making the car search simpler and more personalized for both first-time and experienced buyers.

## Setup

### Web scraping (sample data)

To get 50 most recent listings from each site
```bash
python scripts/scrape_carousell.py 50
python scripts/scrape_sgcarmart.py 50
```

### Build
```bash
docker build -t inf1103-project .
```

### API endpoint
This application uses [Openrouter](https://openrouter.ai/) as the LLM API provider. It uses a default free model `dots-studio/dots-3-note-preview:free` and fallback `deepseek/deepseek-v4.1-flash`(paid).

Sign up for an account to get an api key. Copy `.env.example` to `.env`
and setup accordingly.


### Run
```bash
docker run --rm -it --env-file .env -v "$(pwd)/data:/app/data" inf1103-project
```