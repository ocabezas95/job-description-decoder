import logging
import os
from pathlib import Path
from typing import Union

logger = logging.getLogger(__name__)


def load_env_file(path: Union[str, Path] = ".env") -> int:
    """Load simple KEY=value pairs from a local .env file without overwriting real env vars."""
    env_path = Path(path)
    if not env_path.exists():
        logger.info("env_file_not_found", extra={"path": str(env_path)})
        return 0

    loaded_count = 0
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key or key in os.environ:
            continue

        os.environ[key] = value
        loaded_count += 1

    logger.info("env_file_loaded", extra={"path": str(env_path), "loaded_count": loaded_count})
    return loaded_count
