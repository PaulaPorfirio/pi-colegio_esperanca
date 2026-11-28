"""Estado local do coletor: cursor de retomada, cache anti-duplicidade e heartbeat."""
import json
import os
import time
from collections import OrderedDict


class CursorStore:
    """Guarda o último `time_us` gravado com segurança no HDFS (escrita atômica)."""

    def __init__(self, directory: str):
        self.path = os.path.join(directory, "cursor.json")
        self.heartbeat_path = os.path.join(directory, "heartbeat")
        os.makedirs(directory, exist_ok=True)

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                return int(json.load(fh)["time_us"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, time_us: int) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"time_us": int(time_us), "salvo_em": time.time()}, fh)
        os.replace(tmp, self.path)

    def heartbeat(self) -> None:
        with open(self.heartbeat_path, "w", encoding="utf-8") as fh:
            fh.write(str(time.time()))


class RecentSet:
    """Conjunto LRU de URIs já vistas, para descartar duplicatas em tempo real."""

    def __init__(self, capacity: int = 200_000):
        self.capacity = capacity
        self._items = OrderedDict()

    def add_if_new(self, key: str) -> bool:
        """True se a chave é nova (e a registra); False se já havia sido vista."""
        if key in self._items:
            self._items.move_to_end(key)
            return False
        self._items[key] = None
        if len(self._items) > self.capacity:
            self._items.popitem(last=False)
        return True
