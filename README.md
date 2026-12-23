# INF1103-Project

Purchasing a used car is a daunting process. Buyers in Singapore face hundreds of listings across different websites, each with different prices, mileage, ages, brands, and conditions. Most people do not even know what they want, and sorting manually is slow and overwhelming, which can lead to poor decisions or overpaying. This is especially true for first-time buyers and seasoned car owners alike, who want a short, trustworthy shortlist instead of a long list to sort through themselves.

Cruzr is an AI-powered application built to solve this. It narrows hundreds of scrapped Singapore used-car listings to a simple top five, each with a risk score, a confidence score, and plain-language warnings. The app analyses the user’s preferences, matches them against currently listed used cars, and explains why it made each recommendation. This saves time, reduces decision fatigue, and helps buyers make more informed decisions, making the car search simpler and more personalized for both first-time and experienced buyers.

## My contribution

Cruzr is a 6-person SIT team project. I ([@tappedzz](https://github.com/tappedzz)) built the output layer, including the results and details screens, and the in-terminal car photos with parallel image downloads and caching.

## Setup
pip install -r requirements.txt

### Car photos (optional)
Cruzr shows a photo of each car in the results and details pages. How sharp it looks depends on your terminal:

- **VS Code terminal:** sharp photos. Turn on `terminal.integrated.enableImages` in Settings, then open a new terminal.
- **iTerm2 / WezTerm:** sharp photos, no setup needed.
- **Other terminals:** a pixel-style preview.

Photos need a terminal at least 100 columns wide. To choose a mode yourself, set `CRUZR_IMAGES` to `iterm`, `blocks` or `off`:

```bash
CRUZR_IMAGES=off python main.py            # bash / WSL / macOS
```
```powershell
$env:CRUZR_IMAGES="off"; python main.py    # PowerShell
```
With Docker, the container can't see which terminal you're using, so pass it in with `-e TERM_PROGRAM`:

```bash
docker run --rm -it --env-file .env -e CRUZR_IMAGES=iterm -v "$(pwd)/data:/app/data" inf1103-project
```

```bash
docker run --rm inf1103-project python -m pytest test_logic_layer.py -v
```

Or force a mode with `-e CRUZR_IMAGES=iterm`.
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

