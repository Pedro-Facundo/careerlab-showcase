from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    database_path: Path = Path("data/careerlab.db")
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_path=Path(os.getenv("CAREERLAB_DB_PATH", "data/careerlab.db")),
            log_level=os.getenv("CAREERLAB_LOG_LEVEL", "INFO").upper(),
        )
