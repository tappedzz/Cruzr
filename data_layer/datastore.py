import json
import os
from abc import ABC, abstractmethod
from typing import Any
 
 
class DataStore(ABC):

    @abstractmethod
    def load(self, path: str) -> Any | None:
        ...
 
    @abstractmethod
    def save(self, record: Any, path: str) -> tuple[bool, str]:
        ...
 
 
class JsonStore(DataStore): # store data in json
    DATA_FILE = "data/output/results.json"
    USER_INPUT_FILE = "data/output/user_input.json"

    def load(self, path: str) -> Any | None:
        """Return the JSON data in path, or None if the file is missing,
        unreadable or not valid JSON (e.g. corrupted or hand-edited)."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
 
    def save(self, record: Any, path: str) -> tuple[bool, str]:

        try:
            payload = json.dumps(record, indent=4, ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError) as e:
            return False, f"Data cannot be stored as JSON: {e}"
 
        try:
            self.__write_atomic(payload, path)
        except OSError as e:  # permission denied, disk full, path is a folder, ...
            return False, f"Could not write {path}: {e}"
        return True, ""
 
    def __write_atomic(self, payload: bytes, path: str) -> None:

        tmp_path = path + ".tmp"
        try:
            folder = os.path.dirname(path)
            if folder:  # a path like "data.json" has no folder part
                os.makedirs(folder, exist_ok=True)
            with open(tmp_path, "wb") as f:
                f.write(payload)
            os.replace(tmp_path, path)
        except OSError:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise