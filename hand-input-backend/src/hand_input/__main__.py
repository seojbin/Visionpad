import argparse
from pathlib import Path

import uvicorn

from .app import create_app
from .cameras import apply_choice
from .settings import load_settings


def main():
    parser = argparse.ArgumentParser(
        description="Start the independent hand input service"
    )
    parser.add_argument(
        "--config", type=Path, help="TOML settings file; defaults otherwise"
    )
    args = parser.parse_args()
    settings = load_settings(args.config)
    # The camera chosen in the web page, as with the launcher; else the config's camera.
    apply_choice(settings.camera, log=lambda message: print(message, flush=True))
    uvicorn.run(
        create_app(settings),
        host=settings.server.host,
        port=settings.server.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
