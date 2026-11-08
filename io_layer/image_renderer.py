"""io_layer/image_renderer.py: draw car photos in the terminal."""

import base64
import io
import re
import sys
from abc import ABC, abstractmethod

from PIL import Image, ImageEnhance, ImageFilter

RESET = "\033[0m"
ANSI_RE = re.compile(r"\033\[[0-9;]*m")    # matches colour codes like \033[38;2;255;0;0m


class ImageRenderer(ABC):
    GAP = 3   # spaces between a thumbnail and the card beside it

    def __init__(self, crop=0.0, enhance=True):
        self._crop = crop
        self._enhance = enhance
        pass

    @staticmethod
    def create(mode, **options):
        # TODO: "off" -> return None
        # TODO: build a dict {"blocks": BlockRenderer, "sixel": ..., "iterm": ...}
        # TODO: return dict.get(mode, BlockRenderer)(**options)   <- unknown mode = safe default
        pass

    # ---------- public: same for every renderer ----------
    def draw_beside(self, image, lines, cols):
        # TODO: if image is None -> print a placeholder box beside the lines
        #       (use self.placeholder(...) and self._print_side_by_side(...))
        # TODO: else -> call self._draw_image_beside(...)
        pass

    def draw(self, image, cols, indent=2):
        # TODO: if image is None -> print "(no photo available)" indented
        # TODO: else -> call self._draw_image(...)
        pass

    # ---------- children must fill these in ----------
    @abstractmethod
    def _draw_image_beside(self, image, lines, cols):
        pass

    @abstractmethod
    def _draw_image(self, image, cols, indent):
        pass

    # ---------- shared helpers ----------
    def _prepare(self, image):
        img = image.convert("RGB")

        if self._crop > 0:
            w, h = img.size
            dx = int(w * self._crop/2)
            dy = int(h * self._crop)
            img = img.crop((dx, dy, w - dx, h - dy))

        if self._enhance:
            img = ImageEnhance.Contrast(img).enhance(1.15)
            img = ImageEnhance.Sharpness(img).enhance(1.15)
        return img

    @staticmethod
    def _crop_to_aspect(img, ratio):
        w,h = img.size
        if w / h > ratio:   # too wide
            new_w = max(1, int(h * ratio))
            left = (w - new_w) // 2
            right = left + new_w
            return img.crop((left, 0, right, h))
        else:               # too tall
            new_h = max(1, int(w * ratio))
            top = (h - new_h) // 2
            bottom = top + new_h
            return img.crop((0, top, w, bottom))
        # TODO: if the image is wider than ratio -> cut the left/right equally
        # TODO: else -> cut the top/bottom equally
        # Hint: new_w = int(h * ratio)  or  new_h = int(w / ratio)
        pass

    @staticmethod
    def visible_len(text):
        return len(ANSI_RE.sub("", text))   # strip colour codes before counting
        pass

    @classmethod
    def _print_side_by_side(cls, left, right):
        width = max((cls.visible_len(l) for l in left), default=0)
        for i in range(max(len(left), len(right))):
            l = left[i] if i < len(left) else ""
            r = right[i] if i < len(right) else ""
            print(f"{l}{' ' * (width - cls.visible_len(l) + cls.GAP)}{r}")

    @staticmethod
    def placeholder(cols, rows, label="No photo"):   
        lines=[]
        for r in range(rows):
            if r == rows // 2:
                text = label.center(cols)
            else:
                text = " " * cols
            lines.append(f"\033[48;2;60;60;60m\033[38;2;170;170;170m{text}{RESET}") 
        return lines



class BlockRenderer(ImageRenderer):
    QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"   # index = bitmask: 1 top-left, 2 top-right, 4 bottom-left, 8 bottom-right

    def _draw_image_beside(self, image, lines, cols):
        # TODO: rows = len(lines)
        # TODO: crop to aspect cols / (2 * rows)    <- a character is ~twice as tall as wide
        # TODO: print render(...) side by side with lines
        pass

    def _draw_image(self, image, cols, indent):
        # TODO: rows = round(cols * height / width / 2)
        # TODO: print each line of render(...) with indent spaces in front
        pass

    def render(self, img, cols, rows):
        # TODO: resize to (cols * 2, rows * 2)   <- 2x2 pixels per character
        # TODO: if enhance: .filter(ImageFilter.UnsharpMask(radius=1, percent=80, threshold=3))
        # TODO: for every 2x2 block of pixels:
        #         mask, fg, bg = self.__best_split([top-left, top-right, bottom-left, bottom-right])
        #         text colour  \033[38;2;R;G;Bm  = fg
        #         background   \033[48;2;R;G;Bm  = bg
        #         character    QUADRANTS[mask]
        # TODO: end each line with RESET, return the list of lines
        pass

    @staticmethod
    def __best_split(quad):
        # quad = 4 (r, g, b) tuples. A character can only show 2 colours.
        # TODO: for mask in 1..7:
        #         fg pixels = those whose bit is set in mask, bg = the rest
        #         average each group's colour
        #         error = sum of squared differences from each group's average
        # TODO: return (mask, fg_colour, bg_colour) with the smallest error
        pass


class GraphicsRenderer(ImageRenderer):
    def __init__(self, crop=0.0, enhance=False, cell=(8, 16)):
        # TODO: call the parent __init__ with super(), store cell (character size in pixels)
        pass

    def _draw_image_beside(self, image, lines, cols):
        # TODO: rows = len(lines)
        # TODO: print every line shifted right by cols + GAP spaces
        # TODO: crop to aspect (cols * cell_w) / (rows * cell_h)
        # TODO: write  "\0337"  (save cursor)
        #            + f"\033[{rows}A\r"  (up rows lines, to column 0)
        #            + self._encode(img, cols, rows)
        #            + "\0338"  (restore cursor)
        #       with sys.stdout.write, then sys.stdout.flush()
        pass

    def _draw_image(self, image, cols, indent):
        # TODO: write indent spaces + self._encode(prepared image, cols, None) + newline
        pass

    @abstractmethod
    def _encode(self, img, cols, rows):
        # rows=None means "keep the image's own shape"
        pass


class SixelRenderer(GraphicsRenderer):
    def _encode(self, img, cols, rows):
        # TODO: width_px = cols * cell_w
        # TODO: height_px = rows * cell_h, or from the aspect ratio if rows is None
        # TODO: return self.encode(img.resize((width_px, height_px)))
        pass

    @staticmethod
    def encode(rgb_img):
        # The hardest part: you can copy encode_sixel() from scripts/image_preview.py.
        # Format: "\033Pq" + '"1;1;W;H' + palette "#i;2;R%;G%;B%" + bands of 6 rows + "\033\\"
        pass


class ItermRenderer(GraphicsRenderer):
    def _encode(self, img, cols, rows):
        # TODO: shrink a copy (img.thumbnail) so it isn't huge, save as PNG into io.BytesIO()
        # TODO: base64-encode the bytes
        # TODO: size = "width=COLS;height=ROWS;preserveAspectRatio=0" if rows else "width=COLS;preserveAspectRatio=1"
        # TODO: return f"\033]1337;File=inline=1;{size}:{data}\a"
        pass