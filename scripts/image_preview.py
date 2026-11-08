"""
image_preview.py - prototype: show a car photo in the terminal with coloured block "pixels".

Each character cell shows TWO pixels stacked vertically using the upper-half block "▀":
the top pixel is the text colour, the bottom pixel is the background colour (24-bit ANSI).

Needs: pip install pillow requests
Works in terminals with true colour: Windows Terminal, VS Code terminal, macOS Terminal, iTerm2.

Run from the project folder:
    python scripts/image_preview.py                      # first photo from data/carousell_listings.json
    python scripts/image_preview.py --listing 5          # 6th Carousell listing
    python scripts/image_preview.py --platform sgcarmart # first sgcarmart listing
    python scripts/image_preview.py path/to/car.jpg      # a local image file
    python scripts/image_preview.py https://...jpg       # any image URL
    python scripts/image_preview.py --widths 18 40 60    # choose the sizes to preview

    python scripts/image_preview.py --results            # YOUR saved recommendations (data/output/results.json)
    python scripts/image_preview.py --results --details 2   # ...plus the big photo for #2
"""

import argparse
import io
import json
import os
import re
import sys
from pathlib import Path

import requests
from PIL import Image

if os.name == "nt":
    os.system("")  # switch on ANSI colour handling in older Windows consoles

PROJECT_DIR = Path(__file__).resolve().parent.parent   # scripts/ -> project root
UPPER_HALF = "▀"
RESET = "\033[0m"
ANSI_RE = re.compile(r"\033\[[0-9;]*m")


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_image(source, timeout=5):
    """Open an image from a URL or a local path. Raises on failure."""
    if source.startswith(("http://", "https://")):
        response = requests.get(source, timeout=timeout,
                                headers={"User-Agent": "Mozilla/5.0 (Cruzr image preview)"})
        response.raise_for_status()
        return Image.open(io.BytesIO(response.content))
    return Image.open(source)


def first_photo_url(platform, index):
    """Pick an image URL from the raw scraped listing files in data/."""
    if platform == "carousell":
        path = PROJECT_DIR / "data" / "carousell_listings.json"
    else:
        path = PROJECT_DIR / "data" / "sgcarmart_listings.json"
    with open(path, encoding="utf-8") as f:
        listings = json.load(f)
    listing = listings[index]
    if platform == "carousell":
        photos = listing.get("photos") or []
        url = photos[0] if photos else None
    else:
        url = listing.get("image")
    title = listing.get("title") or f"{listing.get('make', '')} {listing.get('model', '')}".strip()
    return url, title


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(image, width):
    """Return a list of strings: the image drawn `width` characters wide.

    A terminal character is roughly twice as tall as it is wide, so one character
    holds one pixel across and two pixels down - which keeps the pixels square.
    """
    img = image.convert("RGB")
    w, h = img.size
    pixel_rows = max(2, round(width * h / w))
    pixel_rows += pixel_rows % 2                      # need an even number of pixel rows
    img = img.resize((width, pixel_rows), Image.LANCZOS)
    px = img.load()

    lines = []
    for y in range(0, pixel_rows, 2):
        parts = []
        for x in range(width):
            tr, tg, tb = px[x, y]          # top pixel    -> text colour
            br, bg, bb = px[x, y + 1]      # bottom pixel -> background colour
            parts.append(f"\033[38;2;{tr};{tg};{tb}m\033[48;2;{br};{bg};{bb}m{UPPER_HALF}")
        lines.append("".join(parts) + RESET)
    return lines


def placeholder(width, height, label="no photo"):
    """Grey box the same size as a thumbnail, for listings without a photo."""
    lines = []
    for row in range(height):
        text = label.center(width) if row == height // 2 else " " * width
        lines.append(f"\033[48;2;60;60;60m\033[38;2;170;170;170m{text}{RESET}")
    return lines


def visible_len(text):
    """Length as seen on screen - colour codes take no space."""
    return len(ANSI_RE.sub("", text))


def side_by_side(left, right, gap=3):
    """Join two blocks of lines row by row, padding by VISIBLE width."""
    left_w = max((visible_len(l) for l in left), default=0)
    rows = max(len(left), len(right))
    out = []
    for i in range(rows):
        l = left[i] if i < len(left) else ""
        r = right[i] if i < len(right) else ""
        out.append(l + " " * (left_w - visible_len(l) + gap) + r)
    return out


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def demo_card(title):
    """A fake recommendation card, just to preview the thumbnail layout."""
    g, y, d, b, r = "\033[32m", "\033[33m", "\033[2m", "\033[1m", RESET
    return [
        f"{d}╭─{r} \033[7;1;33m #1 {r} {b}{title[:40]}{r}",
        f"{d}│{r}  \033[36mCarousell{r} · {g}S$48,800{r}",
        f"{d}│{r}",
        f"{d}│{r}  Preference  {g}{'█' * 15}{r}{d}{'░' * 5}{r}  {g}78  Strong{r}",
        f"{d}│{r}  Risk        {g}{'█' * 4}{r}{d}{'░' * 16}{r}  {g}22  Low{r}",
        f"{d}│{r}  Confidence  {y}{'█' * 12}{r}{d}{'░' * 8}{r}  {y}60  Medium{r}",
        f"{d}│{r}  \033[35mRank score  71.4{r}",
        f"{d}╰{'─' * 40}{r}",
    ]


# ---------------------------------------------------------------------------
# Real recommendations: data/output/results.json
# ---------------------------------------------------------------------------

def photo_lookup():
    """Map listing URL -> first photo URL, from the raw scraped files.

    The normalised listings drop the photos, so for now we look them up by URL.
    (The real feature would keep an image_url field during normalising instead.)
    """
    lookup = {}
    for name, field in (("carousell_listings.json", "photos"), ("sgcarmart_listings.json", "image")):
        try:
            with open(PROJECT_DIR / "data" / name, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        for item in raw:
            photo = item.get(field)
            if isinstance(photo, list):
                photo = photo[0] if photo else None
            if item.get("url") and photo:
                lookup[item["url"].strip()] = photo
    return lookup


def fetch_all(urls, timeout=5):
    """Download every photo at the same time (threads); returns {url: Image or None}."""
    from concurrent.futures import ThreadPoolExecutor

    def fetch(url):
        try:
            return url, load_image(url, timeout)
        except Exception:
            return url, None

    unique = [u for u in dict.fromkeys(urls) if u]
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(pool.map(fetch, unique))


BAND_COLOR = {"Strong": 32, "Partial": 33, "Weak": 31, "Low": 32, "Medium": 33, "High": 31}


def score_line(label, value, band, invert=False):
    """'Preference  ███████░░░  78  Strong' with the band's colour."""
    value = float(value or 0)
    code = BAND_COLOR.get(str(band).split()[0], 37)
    filled = round(20 * max(0, min(value, 100)) / 100)
    return (f"\033[2m│\033[0m  {label:<11} \033[{code}m{'█' * filled}\033[0m\033[2m{'░' * (20 - filled)}"
            f"\033[0m  \033[{code}m{value:>3.0f}  {band}\033[0m")


def result_card(result):
    rank = int(result.get("rank", 0))
    badge = 33 if rank == 1 else 36
    price = result.get("price")
    price_text = f"S${float(price):,.0f}" if price not in (None, "") else "Price unknown"
    return [
        f"\033[2m╭─\033[0m \033[7;1;{badge}m #{rank} \033[0m \033[1m{str(result.get('title', ''))[:42]}\033[0m",
        f"\033[2m│\033[0m  \033[36m{str(result.get('platform', '')).title()}\033[0m · \033[32m{price_text}\033[0m",
        "\033[2m│\033[0m",
        score_line("Preference", result.get("match_score"), result.get("match_band", "")),
        score_line("Risk", result.get("risk_score"), result.get("risk_category", "")),
        score_line("Confidence", result.get("confidence"), result.get("confidence_band", "")),
        f"\033[2m│\033[0m  \033[35mRank score  {float(result.get('rank_score') or 0):.1f}\033[0m",
        f"\033[2m╰{'─' * 44}\033[0m",
    ]


def show_results(thumb_width, details_rank=None, details_width=60):
    path = PROJECT_DIR / "data" / "output" / "results.json"
    try:
        with open(path, encoding="utf-8") as f:
            results = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"Couldn't read {path}: {e}\nRun a search in the app first.")

    lookup = photo_lookup()
    photos = {r.get("id"): lookup.get(str(r.get("url", "")).strip()) for r in results}
    print("Loading photos...", end="", flush=True)
    images = fetch_all(photos.values())
    print("\r" + " " * 20 + "\r", end="")

    print(f"\033[1m  TOP {len(results)} RECOMMENDATIONS\033[0m\n")
    for result in results:
        image = images.get(photos.get(result.get("id")))
        card = result_card(result)
        thumb = render(image, thumb_width) if image else placeholder(thumb_width, len(card) - 2)
        for line in side_by_side(["", *thumb], card):
            print(line)
        print()

    if details_rank:
        match = next((r for r in results if int(r.get("rank", 0)) == details_rank), None)
        if not match:
            print(f"No recommendation #{details_rank}.")
            return
        image = images.get(photos.get(match.get("id")))
        print(f"\033[1m  RECOMMENDATION #{details_rank} - {match.get('title')}\033[0m\n")
        if image:
            for line in render(image, details_width):
                print("  " + line)
        else:
            print("  (no photo available)")
        print()


def main():
    parser = argparse.ArgumentParser(description="Preview a car photo in the terminal.")
    parser.add_argument("source", nargs="?", help="image URL or file path (default: a listing photo)")
    parser.add_argument("--platform", choices=["carousell", "sgcarmart"], default="carousell")
    parser.add_argument("--listing", type=int, default=0, help="which listing to use (0 = first)")
    parser.add_argument("--widths", type=int, nargs="+", default=[18, 60])
    parser.add_argument("--results", action="store_true",
                        help="show your saved recommendations with thumbnails")
    parser.add_argument("--details", type=int, help="with --results: big photo for this rank")
    args = parser.parse_args()

    if args.results:
        show_results(args.widths[0], args.details, args.widths[-1] if len(args.widths) > 1 else 60)
        return

    title = "Sample car"
    source = args.source
    if source is None:
        try:
            source, title = first_photo_url(args.platform, args.listing)
        except (OSError, json.JSONDecodeError, IndexError) as e:
            sys.exit(f"Couldn't read the listing files: {e}")
        if not source:
            sys.exit("That listing has no photo URL.")
    print(f"Source: {source}\n")

    try:
        image = load_image(source)
    except Exception as e:  # prototype: show why, and how the fallback would look
        print(f"Couldn't load the image ({type(e).__name__}: {e}).")
        print("This is what the fallback placeholder would look like:\n")
        for line in side_by_side(placeholder(18, 8), demo_card(title)):
            print(line)
        return

    print(f"Original size: {image.size[0]}x{image.size[1]}\n")

    # 1) thumbnail beside a fake card - the results-list layout
    thumb = render(image, args.widths[0])
    print(f"== Thumbnail ({args.widths[0]} chars wide) beside a card ==\n")
    for line in side_by_side(thumb, demo_card(title)):
        print(line)

    # 2) each requested size on its own - the details-page layout
    for w in args.widths[1:]:
        print(f"\n== Details-page size ({w} chars wide) ==\n")
        for line in render(image, w):
            print("  " + line)
    print()


if __name__ == "__main__":
    main()