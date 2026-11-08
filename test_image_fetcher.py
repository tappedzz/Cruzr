"""Tests for io_layer.image_fetcher.ImageFetcher. No internet needed: downloads are faked."""

from io import BytesIO

import requests
from PIL import Image

from io_layer.image_fetcher import ImageFetcher


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class FakeResponse:
    """Pretends to be a requests.Response."""
    def __init__(self, content=b"", status=200, headers=None):
        self.content = content
        self.status_code = status
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


def png_bytes(size=(4, 3), mode="RGB", colour=(255, 0, 0)):
    """A tiny real PNG image, as bytes."""
    buf = BytesIO()
    Image.new(mode, size, colour).save(buf, format="PNG")
    return buf.getvalue()


def returns(response):
    """A fake getter that always returns `response`."""
    return lambda url, **kwargs: response


# ---------------------------------------------------------------------------
# fetch_image
# ---------------------------------------------------------------------------

def test_fetch_image_returns_rgb_image():
    fetcher = ImageFetcher(getter=returns(FakeResponse(png_bytes())))
    image = fetcher.fetch_image("http://x/car.png")
    assert image.mode == "RGB"
    assert image.size == (4, 3)

def test_transparent_png_is_converted_to_rgb():
    fetcher = ImageFetcher(getter=returns(FakeResponse(png_bytes(mode="RGBA", colour=(0, 0, 255, 128)))))
    assert fetcher.fetch_image("http://x/logo.png").mode == "RGB"

def test_blank_url_returns_none_without_downloading():
    def getter(url, **kwargs):
        raise AssertionError("should not download")
    fetcher = ImageFetcher(getter=getter)
    assert fetcher.fetch_image("") is None
    assert fetcher.fetch_image(None) is None

def test_same_url_is_downloaded_only_once():
    calls = []
    def getter(url, **kwargs):
        calls.append(url)
        return FakeResponse(png_bytes())
    fetcher = ImageFetcher(getter=getter)
    fetcher.fetch_image("http://x/a.png")
    fetcher.fetch_image("http://x/a.png")
    assert calls == ["http://x/a.png"]

def test_clear_forgets_cached_images():
    calls = []
    def getter(url, **kwargs):
        calls.append(url)
        return FakeResponse(png_bytes())
    fetcher = ImageFetcher(getter=getter)
    fetcher.fetch_image("http://x/a.png")
    fetcher.clear()
    fetcher.fetch_image("http://x/a.png")
    assert len(calls) == 2


# ---------------------------------------------------------------------------
# Failures: every one returns None instead of crashing
# ---------------------------------------------------------------------------

def test_http_404_returns_none():
    fetcher = ImageFetcher(getter=returns(FakeResponse(status=404)))
    assert fetcher.fetch_image("http://x/missing.png") is None

def test_timeout_returns_none():
    def getter(url, **kwargs):
        raise requests.Timeout()
    assert ImageFetcher(getter=getter).fetch_image("http://x/slow.png") is None

def test_no_internet_returns_none():
    def getter(url, **kwargs):
        raise requests.ConnectionError()
    assert ImageFetcher(getter=getter).fetch_image("http://x/car.png") is None

def test_not_an_image_returns_none():
    fetcher = ImageFetcher(getter=returns(FakeResponse(b"<html>not a picture</html>")))
    assert fetcher.fetch_image("http://x/page") is None

def test_too_big_by_header_returns_none():
    big = {"Content-Length": str(ImageFetcher.MAX_BYTES + 1)}
    fetcher = ImageFetcher(getter=returns(FakeResponse(png_bytes(), headers=big)))
    assert fetcher.fetch_image("http://x/huge.png") is None

def test_too_big_by_actual_size_returns_none():
    fetcher = ImageFetcher(getter=returns(FakeResponse(b"x" * (ImageFetcher.MAX_BYTES + 1))))
    assert fetcher.fetch_image("http://x/huge.png") is None

def test_failure_is_cached_so_it_is_not_retried():
    calls = []
    def getter(url, **kwargs):
        calls.append(url)
        return FakeResponse(status=500)
    fetcher = ImageFetcher(getter=getter)
    fetcher.fetch_image("http://x/broken.png")
    fetcher.fetch_image("http://x/broken.png")
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# fetch_multiple_images (parallel)
# ---------------------------------------------------------------------------

def test_fetch_multiple_keeps_order_and_skips_blanks():
    fetcher = ImageFetcher(getter=returns(FakeResponse(png_bytes())))
    result = fetcher.fetch_multiple_images(["http://x/1.png", None, "", "http://x/2.png"])
    assert list(result) == ["http://x/1.png", "http://x/2.png"]
    assert all(img.mode == "RGB" for img in result.values())

def test_fetch_multiple_mixes_successes_and_failures():
    def getter(url, **kwargs):
        return FakeResponse(status=404) if "bad" in url else FakeResponse(png_bytes())
    result = ImageFetcher(getter=getter).fetch_multiple_images(["http://x/good.png", "http://x/bad.png"])
    assert result["http://x/good.png"] is not None
    assert result["http://x/bad.png"] is None

def test_fetch_multiple_downloads_duplicates_once():
    calls = []
    def getter(url, **kwargs):
        calls.append(url)
        return FakeResponse(png_bytes())
    ImageFetcher(getter=getter).fetch_multiple_images(["http://x/a.png", "http://x/a.png"])
    assert calls == ["http://x/a.png"]

def test_fetch_multiple_skips_already_cached():
    calls = []
    def getter(url, **kwargs):
        calls.append(url)
        return FakeResponse(png_bytes())
    fetcher = ImageFetcher(getter=getter)
    fetcher.fetch_image("http://x/a.png")
    fetcher.fetch_multiple_images(["http://x/a.png", "http://x/b.png"])
    assert calls == ["http://x/a.png", "http://x/b.png"]