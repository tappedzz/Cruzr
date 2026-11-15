import io 
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image, UnidentifiedImageError, ImageOps

class ImageFetcher:
    DEFAULT_TIMEOUT = 5 
    MAX_WORKERS = 8
    MAX_BYTES = 10 * 1024 * 1024  # 10 MB
    HEADERS = {"User-Agent": "Mozilla/5.0 (Cruzr Car Recommender)"}

    def __init__(self, timeout=DEFAULT_TIMEOUT, max_workers=MAX_WORKERS, getter=None):
        self.__max_workers = max_workers
        self.__timeout = timeout
        self.__getter = getter or requests.get
        self.__cache = {}


    def fetch_image(self, url):
        if not url:
            return None
        if  url not in self.__cache:
            self.__cache[url] = self.__download(url)
        return self.__cache[url]

    def fetch_multiple_images(self, urls):
        todo = [u for u in dict.fromkeys(urls) if u and u not in self.__cache]
        if todo:
            workers = min(self.__max_workers, len(todo))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for url, image in zip(todo, pool.map(self.__download, todo)):
                    self.__cache[url] = image          # written by the main thread only
        return {u: self.__cache.get(u) for u in urls if u}

    def clear(self):
        self.__cache.clear()

    def __download(self, url):
        try:
            response = self.__getter(url, headers=self.HEADERS, timeout=self.__timeout)
            response.raise_for_status()
            if int(response.headers.get("Content-Length", 0)) > self.MAX_BYTES:
                return None
            image_data = response.content
            if len(image_data) > self.MAX_BYTES:
                return None
            image = Image.open(io.BytesIO(image_data))
            img = ImageOps.exif_transpose(image)
            img.load()
            return img.convert("RGB")
        except (requests.RequestException, UnidentifiedImageError,
                Image.DecompressionBombError, OSError, ValueError):
            return None