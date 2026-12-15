"""Checks a settings file before it is used on a server (DEV-004):

    python -m scripts.check_settings deploy/env/staging.env

Loads it the way the app does, then runs the same checks the app runs at startup (app/core/config.py). Prints
every problem at once, never a secret value. Exit code 0 when the app would start, 1 when it would refuse.
"""

import sys

from pydantic import ValidationError

from app.core.config import Settings, UnsafeSettingsError, check_settings


def main(path: str) -> int:
    try:
        loaded = Settings(_env_file=path)
        check_settings(loaded)
    except UnsafeSettingsError as exc:
        print(exc)
        return 1
    except ValidationError as exc:  # a wrong type or value; show which variables, not the values
        names = sorted({str(e["loc"][0]).upper() for e in exc.errors()})
        print(f"{path}: invalid values for {', '.join(names)}")
        return 1
    print(f"{path}: ENVIRONMENT={loaded.environment}, the app would start with these settings")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
