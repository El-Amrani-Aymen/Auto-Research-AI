"""Small content-addressed disk cache with atomic writes."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


class DiskCache:
    def __init__(self, root: Path, namespace: str) -> None:
        self.root = root / namespace
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def key(value: object) -> str:
        serialized = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def get_bytes(self, key: str) -> bytes | None:
        path = self._path(key)
        try:
            return path.read_bytes()
        except FileNotFoundError:
            return None

    def set_bytes(self, key: str, value: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{key}.", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(value)
        try:
            os.replace(temporary_path, path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def get_json(self, key: str) -> Any | None:
        raw = self.get_bytes(key)
        return json.loads(raw) if raw is not None else None

    def set_json(self, key: str, value: object) -> None:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.set_bytes(key, raw.encode("utf-8"))

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"
