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

Sharper options:
    --mode quad      (default) 2x2 pixels per character - twice the detail of --mode half
    --crop 0.2       trim 20% off the edges so the car fills more of the picture
    --no-enhance     turn off the sharpening/contrast boost (to compare)
    --hires sixel    BIG image as a real picture: Windows Terminal 1.22+, VS Code (images enabled)
    --hires iterm    BIG image as a real picture: VS Code (images enabled), iTerm2, WezTerm
    --thumbs iterm   list thumbnails as real pictures too (or --thumbs sixel)
    --cell 9x18      character size in pixels, if sixel thumbnails come out too big/small
"""

import argparse
import base64
import io
import json
import os
import re
import sys
from pathlib import Path

import requests
from PIL import Image, ImageEnhance, ImageFilter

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

# Settings chosen on the command line (see main()).
SETTINGS = {"mode": "quad", "crop": 0.0, "enhance": True, "hires": None,
            "thumbs": "blocks", "cell": (8, 16)}

# Quadrant characters: bit 1 = top-left, 2 = top-right, 4 = bottom-left, 8 = bottom-right.
QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"


def prepare(image, crop=0.0, enhance=True):
    """Crop away the edges (zooms in on the car) and sharpen before shrinking."""
    img = image.convert("RGB")
    if crop > 0:
        w, h = img.size
        dx, dy = int(w * crop / 2), int(h * crop / 2)
        img = img.crop((dx, dy, w - dx, h - dy))
    if enhance:
        img = ImageEnhance.Contrast(img).enhance(1.15)
        img = ImageEnhance.Color(img).enhance(1.15)
    return img


def shrink(img, width_px, height_px, enhance=True):
    small = img.resize((width_px, height_px), Image.LANCZOS)
    if enhance:  # shrinking blurs edges; a light unsharp mask brings them back
        small = small.filter(ImageFilter.UnsharpMask(radius=1, percent=80, threshold=3))
    return small


def fg_bg(fg, bg):
    return f"\033[38;2;{fg[0]};{fg[1]};{fg[2]}m\033[48;2;{bg[0]};{bg[1]};{bg[2]}m"


def render_half(img, width):
    """1 x 2 pixels per character (upper-half block): colour-accurate, softer edges."""
    rows = max(2, round(width * img.height / img.width))
    rows += rows % 2
    px = shrink(img, width, rows, SETTINGS["enhance"]).load()
    lines = []
    for y in range(0, rows, 2):
        lines.append("".join(fg_bg(px[x, y], px[x, y + 1]) + UPPER_HALF for x in range(width)) + RESET)
    return lines


def render_quad(img, width):
    """2 x 2 pixels per character (quadrant blocks): twice the detail across.

    Each character can only show 2 colours, so for its 4 pixels we try every way of
    splitting them into two groups and keep the split whose average colours fit best.
    """
    # A character is ~twice as tall as it is wide, so each of its 4 sub-pixels is
    # half a character wide and half a character tall (1:2). Sample 2 columns per
    # character but only as many rows as the half-block version, to keep the shape.
    w_px = width * 2
    rows = max(2, round(width * img.height / img.width))
    rows += rows % 2
    px = shrink(img, w_px, rows, SETTINGS["enhance"]).load()
    lines = []
    for y in range(0, rows, 2):
        parts = []
        for x in range(0, w_px, 2):
            quad = [px[x, y], px[x + 1, y], px[x, y + 1], px[x + 1, y + 1]]
            best = None
            for mask in range(1, 8):           # 1..7 covers every split (8..14 are mirror images)
                fg = [quad[i] for i in range(4) if mask >> i & 1]
                bg = [quad[i] for i in range(4) if not mask >> i & 1]
                fgc = tuple(sum(c[k] for c in fg) // len(fg) for k in range(3))
                bgc = tuple(sum(c[k] for c in bg) // len(bg) for k in range(3))
                err = sum((c[k] - fgc[k]) ** 2 for c in fg for k in range(3)) + \
                      sum((c[k] - bgc[k]) ** 2 for c in bg for k in range(3))
                if best is None or err < best[0]:
                    best = (err, mask, fgc, bgc)
            _, mask, fgc, bgc = best
            parts.append(fg_bg(fgc, bgc) + QUADRANTS[mask])
        lines.append("".join(parts) + RESET)
    return lines


def render(image, width):
    """Return a list of strings: the image drawn `width` characters wide."""
    img = prepare(image, SETTINGS["crop"], SETTINGS["enhance"])
    if SETTINGS["mode"] == "half":
        return render_half(img, width)
    return render_quad(img, width)


# ---------------------------------------------------------------------------
# Real images (full resolution) for terminals that support an image protocol
# ---------------------------------------------------------------------------

def iterm_image(image, width_chars):
    """iTerm2 inline-image protocol. Supported by iTerm2, WezTerm and the VS Code
    terminal (setting "terminal.integrated.enableImages": true)."""
    img = prepare(image, SETTINGS["crop"], False)
    img.thumbnail((width_chars * 12, width_chars * 12))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = base64.b64encode(buf.getvalue()).decode()
    return f"\033]1337;File=inline=1;width={width_chars};preserveAspectRatio=1:{data}\a"


def sixel_image(image, width_chars, cell_px=10):
    """Sixel graphics. Supported by Windows Terminal 1.22+, the VS Code terminal
    (images enabled), WezTerm, foot, mlterm, xterm -ti vt340."""
    img = prepare(image, SETTINGS["crop"], False)
    w = width_chars * cell_px
    h = max(6, round(w * img.height / img.width))
    return encode_sixel(img.resize((w, h), Image.LANCZOS))


def encode_sixel(rgb_img):
    """Turn an RGB image (already at its final pixel size) into a sixel string."""
    w, h = rgb_img.size
    img = rgb_img.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    palette = img.getpalette()[: 255 * 3]
    px = img.load()
    out = ["\033Pq", f'"1;1;{w};{h}']
    for i in range(len(palette) // 3):
        r, g, b = palette[i * 3: i * 3 + 3]
        out.append(f"#{i};2;{r * 100 // 255};{g * 100 // 255};{b * 100 // 255}")
    for band in range(0, h, 6):
        rows = range(band, min(band + 6, h))
        colours = {px[x, y] for x in range(w) for y in rows}
        first = True
        for c in sorted(colours):
            if not first:
                out.append("$")                       # back to start of this band
            first = False
            out.append(f"#{c}")
            line, prev, run = [], None, 0
            for x in range(w):
                bits = 0
                for k, y in enumerate(rows):
                    if px[x, y] == c:
                        bits |= 1 << k
                ch = chr(63 + bits)
                if ch == prev:
                    run += 1
                else:
                    if prev is not None:
                        line.append(f"!{run}{prev}" if run > 3 else prev * run)
                    prev, run = ch, 1
            line.append(f"!{run}{prev}" if run > 3 else prev * run)
            out.append("".join(line))
        out.append("-")                               # next band
    out.append("\033\\")
    return "".join(out)


def crop_to_aspect(img, ratio):
    """Centre-crop so width / height == ratio (so nothing gets squashed)."""
    w, h = img.size
    if w / h > ratio:
        new_w = int(h * ratio)
        x = (w - new_w) // 2
        return img.crop((x, 0, x + new_w, h))
    new_h = int(w / ratio)
    y = (h - new_h) // 2
    return img.crop((0, y, w, y + new_h))


def thumb_sequence(image, cols, rows):
    """A real-image thumbnail exactly `cols` x `rows` character cells big."""
    cw, ch = SETTINGS["cell"]
    img = crop_to_aspect(prepare(image, SETTINGS["crop"], False), (cols * cw) / (rows * ch))
    if SETTINGS["thumbs"] == "iterm":
        img = img.resize((cols * cw * 2, rows * ch * 2), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        data = base64.b64encode(buf.getvalue()).decode()
        return f"\033]1337;File=inline=1;width={cols};height={rows};preserveAspectRatio=0:{data}\a"
    return encode_sixel(img.resize((cols * cw, rows * ch), Image.LANCZOS))


def print_card_with_thumb(image, card, cols, gap=3):
    """Print the card shifted right, then go back up and draw the real image in
    the empty space on the left. Save/restore cursor keeps everything aligned."""
    rows = len(card)
    for line in card:
        print(" " * (cols + gap) + line)
    seq = thumb_sequence(image, cols, rows)
    sys.stdout.write("\0337" + f"\033[{rows}A\r" + seq + "\0338")
    sys.stdout.flush()


def print_big(image, width):
    """Details-page image: real image if --hires was given, otherwise blocks."""
    if SETTINGS["hires"] == "iterm":
        print("  " + iterm_image(image, width))
    elif SETTINGS["hires"] == "sixel":
        print(sixel_image(image, width))
    else:
        for line in render(image, width):
            print("  " + line)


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
        if image and SETTINGS["thumbs"] in ("iterm", "sixel"):
            print_card_with_thumb(image, card, thumb_width)
        else:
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
            print_big(image, details_width)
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
    parser.add_argument("--mode", choices=["quad", "half"], default="quad",
                        help="quad = 2x2 pixels per character (sharper), half = 1x2 (smoother colours)")
    parser.add_argument("--crop", type=float, default=0.0,
                        help="trim this fraction off the edges to zoom in, e.g. 0.2")
    parser.add_argument("--no-enhance", action="store_true", help="turn off sharpening/contrast")
    parser.add_argument("--hires", choices=["sixel", "iterm"],
                        help="draw the BIG image as a real picture (terminal must support it)")
    parser.add_argument("--thumbs", choices=["blocks", "iterm", "sixel"], default="blocks",
                        help="how to draw the small list thumbnails (with --results)")
    parser.add_argument("--cell", default="8x16",
                        help="your terminal's character size in pixels, e.g. 9x18 (used for sixel sizing)")
    args = parser.parse_args()
    try:
        cell = tuple(int(n) for n in args.cell.lower().split("x"))
    except ValueError:
        sys.exit("--cell must look like 8x16")
    SETTINGS.update(mode=args.mode, crop=args.crop, enhance=not args.no_enhance, hires=args.hires,
                    thumbs=args.thumbs, cell=cell)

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
        print_big(image, w)
    print()


if __name__ == "__main__":
    main()