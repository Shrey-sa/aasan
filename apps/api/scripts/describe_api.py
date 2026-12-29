"""Saves the API description, from which the TypeScript client is generated.

Run it with "make contracts" after changing the API.
"""

import json
import os
from pathlib import Path

from aasan.main import create_app
from tests.conftest import make_settings

CONTRACT_FILE_VARIABLE = "AASAN_CONTRACT_FILE"


def contract_file() -> Path:
    return Path(os.environ[CONTRACT_FILE_VARIABLE])


def describe_api() -> str:
    """The description does not depend on the settings, so test settings will do."""
    description = create_app(make_settings()).openapi()
    return json.dumps(description, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    contract_file().write_text(describe_api(), encoding="utf-8")
