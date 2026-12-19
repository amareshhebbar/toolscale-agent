import os
from pathlib import Path

__version__ = "1.1.0"


def _load_env() -> None:
    for path in (Path.cwd() / ".env", Path(__file__).resolve().parents[3] / ".env"):
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip().removeprefix("export ").strip()
            value = value.strip().strip('"').strip("'")
            if key and value and key not in os.environ:
                os.environ[key] = value
        break


if not os.environ.get("TOOLSCALE_SKIP_DOTENV"):
    _load_env()
