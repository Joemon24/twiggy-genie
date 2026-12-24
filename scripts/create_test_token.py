"""Generate a short-lived synthetic credential and Inspector config without printing it."""

import argparse
import hashlib
import json
import os
import secrets
import time
from pathlib import Path

from twiggy_genie.config import BootstrapCredential, Settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", default="demo-alice")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--hours", type=int, choices=range(1, 25), default=1)
    args = parser.parse_args()
    settings = Settings(public_base_url=args.base_url)
    token = secrets.token_urlsafe(32)
    credential = BootstrapCredential(
        token_sha256=hashlib.sha256(token.encode()).hexdigest(),
        user_id=args.user_id,
        expires_at=int(time.time()) + args.hours * 3600,
    )
    folder = Path(".inspector")
    folder.mkdir(mode=0o700, exist_ok=True)
    os.chmod(folder, 0o700)
    files = {
        "token.txt": token + "\n",
        "bootstrap.json": json.dumps([credential.model_dump()]) + "\n",
        "client.json": json.dumps({"mcpServers": {"twiggy": {
            "type": "streamable-http",
            "url": settings.mcp_url,
            "headers": {"Authorization": f"Bearer {token}"},
        }}}, indent=2) + "\n",
    }
    for name, content in files.items():
        path = folder / name
        # Exclusive creation avoids overwriting an existing token/config or following a symlink.
        with open(path, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
            file.write(content)
    print("Created protected files in .inspector/; credentials were not printed.")


if __name__ == "__main__":
    main()
