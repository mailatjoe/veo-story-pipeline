from pathlib import Path
from typing import Protocol


class BlobStore(Protocol):
    def write_bytes(self, run_id: str, relative_path: str, data: bytes) -> str: ...
    def read_bytes(self, uri: str) -> bytes: ...
    def exists(self, uri: str) -> bool: ...


class LocalBlobStore:
    def __init__(self, root: Path = Path("data/runs")) -> None:
        self._root = root

    def write_bytes(self, run_id: str, relative_path: str, data: bytes) -> str:
        path = self._root / run_id / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def read_bytes(self, uri: str) -> bytes:
        return Path(uri).read_bytes()

    def exists(self, uri: str) -> bool:
        return Path(uri).exists()
