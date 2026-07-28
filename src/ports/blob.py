from pathlib import Path
from typing import Protocol


class BlobStore(Protocol):
    def write_bytes(self, run_id: str, relative_path: str, data: bytes) -> str: ...
    def read_bytes(self, run_id: str, relative_path: str) -> bytes: ...
    def exists(self, run_id: str, relative_path: str) -> bool: ...


class LocalBlobStore:
    def __init__(self, root: Path = Path("data/runs")) -> None:
        self._root = root

    def _path(self, run_id: str, relative_path: str) -> Path:
        return self._root / run_id / relative_path

    def write_bytes(self, run_id: str, relative_path: str, data: bytes) -> str:
        path = self._path(run_id, relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def read_bytes(self, run_id: str, relative_path: str) -> bytes:
        return self._path(run_id, relative_path).read_bytes()

    def exists(self, run_id: str, relative_path: str) -> bool:
        return self._path(run_id, relative_path).exists()
