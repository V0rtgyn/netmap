from abc import ABC, abstractmethod
from typing import Any


class BaseCollector(ABC):
    """Interface semua collector. Tidak boleh melempar exception yang mematikan polling loop."""

    @abstractmethod
    async def collect(self) -> dict[str, Any]:
        ...
