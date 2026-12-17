"""Verify the hosted pilot or create a consistent SQLite backup."""

import argparse
import json
import os
import re
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def backup(database, destination):
    source = Path(database).resolve(strict=True)
    target = Path(destination).absolute()
    with TemporaryDirectory(dir=target.parent) as folder:
        snapshot = Path(folder) / "snapshot.sqlite3"
        snapshot.touch(mode=0o600)
        with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as live:
            with sqlite3.connect(snapshot) as copy:
                live.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Backup integrity check failed")
        os.link(snapshot, target)
    print(f"Created and verified {target}")


def check(origin):
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use the staging HTTPS origin")
    origin = origin.rstrip("/")
    client = build_opener(NoRedirects())

    def get(path):
        with client.open(origin + path, timeout=10) as response:
            return response.read(), response.headers

    if json.loads(get("/api/health")[0]).get("status") != "ok":
        raise RuntimeError("Database health check failed")
    html = get("/")[0]
    asset = re.search(rb'<script[^>]+src="(/assets/[^"]+)"', html)
    if not asset:
        raise RuntimeError("Staging frontend build was not found")
    get(asset[1].decode())

    email = os.getenv("STAGING_SMOKE_EMAIL")
    password = os.getenv("STAGING_SMOKE_PASSWORD")
    if email and password:
        payload = json.dumps({"email": email, "password": password}).encode()
        request = Request(
            urljoin(origin, "/api/auth/login"),
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with client.open(request, timeout=10) as response:
            cookie = response.headers.get("Set-Cookie", "")
            if not {"secure", "httponly", "samesite=lax"}.issubset(
                {part.strip().lower() for part in cookie.split(";")[1:]}
            ):
                raise RuntimeError(
                    "Staging session cookie is missing required protections"
                )
            with client.open(
                Request(origin + "/api/me", headers={"Cookie": cookie.split(";")[0]}),
                timeout=10,
            ) as profile:
                if json.load(profile).get("email") != email.lower():
                    raise RuntimeError(
                        "Staging did not restore the smoke account session"
                    )
        print("Staging asset, database, and HTTPS session checks passed.")
    else:
        print(
            "Staging asset and database checks passed. Set both smoke account variables to check sessions."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check")
    check_parser.add_argument("origin")
    backup_parser = commands.add_parser("backup")
    backup_parser.add_argument("database")
    backup_parser.add_argument("destination")
    args = parser.parse_args()
    if args.command == "check":
        check(args.origin)
    else:
        backup(args.database, args.destination)


if __name__ == "__main__":
    main()
