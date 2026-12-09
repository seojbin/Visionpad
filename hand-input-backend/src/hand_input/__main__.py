import argparse
from pathlib import Path

import uvicorn

from .app import create_app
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
    uvicorn.run(
        create_app(settings),
        host=settings.server.host,
        port=settings.server.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
