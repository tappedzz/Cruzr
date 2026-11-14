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
        if mode == "off":
            return None
        renderers = {"blocks": BlockRenderer,
                     "iterm": ItermRenderer}
                    #  "sixel": SixelRenderer,
        return renderers.get(mode, BlockRenderer)(**options)

    # ---------- public: same for every renderer ----------
    def draw_beside(self, image, lines, cols):
        if image is None:
            self._print_side_by_side(self.placeholder(cols, len(lines)), lines)
        else:
            self._draw_image_beside(image, lines, cols)

    def draw(self, image, cols, indent=2):
        if image is None:
            for line in self.placeholder(cols, 4):
                print(" " * indent + line)
        else:
            self._draw_image(image, cols, indent)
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
            dy = int(h * self._crop/2)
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
            new_h = max(1, int(w / ratio))
            top = (h - new_h) // 2
            bottom = top + new_h
            return img.crop((0, top, w, bottom))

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

    def _draw_image(self, image, cols, indent):
        img = self._prepare(image)
        rows = max(1, round(cols * img.height / img.width / 2))
        for line in self.render(img, cols, rows):
            print(" " * indent + line)

    def _draw_image_beside(self, image, lines, cols):
        rows = len(lines)
        img = self._crop_to_aspect(self._prepare(image), cols / (2 * rows))
        self._print_side_by_side(self.render(img, cols, rows), lines)

    def render(self, img, cols, rows):
        small = img.resize((cols * 2, rows * 2), Image.Resampling.BILINEAR)
        if self._enhance:
            small = small.filter(ImageFilter.UnsharpMask(radius=1, percent=80, threshold=3))
        px = small.load()
        lines = []
        for y in range(0, rows * 2, 2):
            parts = []
            for x in range(0, cols * 2, 2):
                quad = [px[x + dx, y + dy] for dy in range(2) for dx in range(2)]
                mask, fg, bg = self.__best_split(quad)
                parts.append(f"\033[38;2;{fg[0]};{fg[1]};{fg[2]}m\033[48;2;{bg[0]};{bg[1]};{bg[2]}m{self.QUADRANTS[mask]}")
            lines.append("".join(parts) + RESET)    

        return lines
    
    @staticmethod
    def __best_split(quad):
        best = None
        for mask in range(1,8):
            fg = [quad[i] for i in range(4) if mask & (1 << i)]
            bg = [quad[i] for i in range(4) if not mask & (1 << i)]
            fg_avg = tuple(sum(c[i] for c in fg) // len(fg) for i in range(3))
            bg_avg = tuple(sum(c[i] for c in bg) // len(bg) for i in range(3))
            err = (sum((c[k] - fg_avg[k]) ** 2 for c in fg for k in range(3)) +
                sum((c[k] - bg_avg[k]) ** 2 for c in bg for k in range(3)))
            if best is None or err < best[0]:
                best = (err, mask, fg_avg, bg_avg)
        return best[1], best[2], best[3]   # mask, fg, bg 


class GraphicsRenderer(ImageRenderer):
    def __init__(self, crop=0.0, enhance=False, cell=(8, 16)):
        super().__init__(crop, enhance)
        self._cell = cell

    def _draw_image_beside(self, image, lines, cols):
        rows = len(lines)
        ratio = (cols * self._cell[0]) / (rows * self._cell[1])
        img = self._crop_to_aspect(self._prepare(image), ratio)

        for line in lines:
            print(" " * (cols + 2) + line)
        sys.stdout.write(
            "\0337"
            + f"\033[{rows}A"
            + "\r"
            + self._encode(img, cols, rows)
            + "\0338"
        )
        sys.stdout.flush()

    def _draw_image(self, image, cols, indent):
        img =  self._prepare(image)
        code = self._encode(img, cols, None)
        sys.stdout.write(" " * indent + code + "\n")
        sys.stdout.flush()

    @abstractmethod
    def _encode(self, img, cols, rows):
        # Rturns escape code that draws variables
        # If row is None, keep the picture's own aspect ratio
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
        img = img.copy()
        img.thumbnail((cols * 24, cols * 24))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        if rows is not None:
            size = f"width={cols};height={rows};preserveAspectRatio=0"
        else:
            size = f"width={cols};preserveAspectRatio=1"
        return f"\033]1337;File=inline=1;{size}:{b64}\a"