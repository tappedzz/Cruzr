# Dev notes

Currently using `openrouter/free` for the AI endpoint
which routes to any available free model. Some models are guardrail
models(nemotron-3.5-content-safety:free) so output can appear confusing, you can fix the model to one listed here to prevent this:
- https://openrouter.ai/models?max_price=0&output_modalities=text

- dots-studio/dots-3-note-preview:free is 512k context, with json structured_output.
- We can use more reliable, dsv4f/glm5.3f for actual demo.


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

```bash
docker run --rm -it --env-file .env -v "$(pwd)/data:/app/data" inf1103-project
```