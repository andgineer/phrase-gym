import json
import os
import tempfile
from pathlib import Path

from phrase_gym.server.app import create_app


def main() -> None:
    # The contract never depends on, or creates, a learner data directory.
    with tempfile.TemporaryDirectory(prefix="phrase-gym-contract-") as data_dir:
        os.environ["PHRASE_GYM_DATA_DIR"] = data_dir
        contract = create_app().openapi()
    # The package version comes from Git, so a committed copy would change with every commit.
    contract["info"]["version"] = "0.0.0"
    document = json.dumps(contract, indent=2, sort_keys=True) + "\n"
    Path("frontend/openapi.json").write_text(document, encoding="utf-8")


if __name__ == "__main__":
    main()
