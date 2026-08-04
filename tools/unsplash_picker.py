#!/usr/bin/env python3
"""Search and select Unsplash images without exposing the API key.

The real Access Key must be placed manually in:
    C:\\ProgramData\\readyon\\unsplash.env

Only the official Unsplash API host is allowed. Search candidates and request
history are kept under tools/.runtime/ and excluded from Git. A selected image
is written as public attribution metadata to data/unsplash-images.json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import re


API_ROOT = "https://api.unsplash.com"
ALLOWED_API_HOST = "api.unsplash.com"
ALLOWED_IMAGE_HOST = "images.unsplash.com"
ALLOWED_ATTRIBUTION_HOSTS = {"unsplash.com", "www.unsplash.com"}
ENV_PATH = Path(r"C:\ProgramData\readyon\unsplash.env")
TOOL_DIR = Path(__file__).resolve().parent
PROJECT_DIR = TOOL_DIR.parent
RUNTIME_DIR = TOOL_DIR / ".runtime"
CANDIDATES_PATH = RUNTIME_DIR / "last-search.json"
RATE_HISTORY_PATH = RUNTIME_DIR / "request-history.json"
DEFAULT_MANIFEST_PATH = PROJECT_DIR / "data" / "unsplash-images.json"

MAX_REQUESTS_PER_RUN = 20
MAX_REQUESTS_PER_HOUR = 40
STOP_WHEN_REMAINING_AT_OR_BELOW = 5
UTM_SOURCE = "kyoto_bamboo_council"
UTM_MEDIUM = "referral"


class UnsplashError(RuntimeError):
    """Safe user-facing error that never contains credentials."""


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects so the Authorization header cannot leave the allowlist."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise UnsplashError("Unexpected API redirect was blocked safely.")


def configure_console_encoding() -> None:
    """Make Windows PowerShell output safe for captions containing Unicode."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UnsplashError(f"Runtime file could not be read: {path.name}") from exc


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def load_access_key(
    env: dict[str, str] | None = None,
    env_path: Path = ENV_PATH,
) -> str:
    """Load the key from process environment or the fixed protected env file."""
    source = os.environ if env is None else env
    key = source.get("UNSPLASH_ACCESS_KEY", "").strip()

    if not key and env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == "UNSPLASH_ACCESS_KEY":
                key = value.strip().strip('"').strip("'")
                break

    if not key or key.upper() in {"YOUR_ACCESS_KEY", "REPLACE_ME"}:
        raise UnsplashError(
            "Unsplash Access Key is not configured. Create "
            f"{env_path} manually and add UNSPLASH_ACCESS_KEY=<your key>."
        )
    if any(char.isspace() for char in key):
        raise UnsplashError("Unsplash Access Key has an invalid format.")
    return key


def validate_api_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    allowed_path = parsed.path == "/search/photos" or bool(
        re.fullmatch(r"/photos/[A-Za-z0-9_-]+/download", parsed.path)
    )
    if (
        parsed.scheme != "https"
        or parsed.netloc != ALLOWED_API_HOST
        or not allowed_path
    ):
        raise UnsplashError("Blocked a request outside the official Unsplash API host.")
    return url


def validate_download_url(url: str, photo_id: str) -> str:
    validate_api_url(url)
    parsed = urllib.parse.urlparse(url)
    expected_path = f"/photos/{urllib.parse.quote(photo_id, safe='-_')}/download"
    if parsed.path != expected_path:
        raise UnsplashError("Blocked a download notification for a different photo ID.")
    return url


def validate_image_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != ALLOWED_IMAGE_HOST:
        raise UnsplashError("The selected image URL is not an Unsplash image host.")
    return url


def validate_attribution_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc not in ALLOWED_ATTRIBUTION_HOSTS:
        raise UnsplashError("The selected attribution URL is not an Unsplash page.")
    return url


def add_utm(url: str) -> str:
    validate_attribution_url(url)
    parsed = urllib.parse.urlparse(url)
    query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    query.update({"utm_source": UTM_SOURCE, "utm_medium": UTM_MEDIUM})
    return urllib.parse.urlunparse(
        parsed._replace(query=urllib.parse.urlencode(query))
    )


class RateLedger:
    def __init__(
        self,
        path: Path = RATE_HISTORY_PATH,
        now: callable = time.time,
    ) -> None:
        self.path = path
        self.now = now

    def record_request(self) -> None:
        current = float(self.now())
        history = _read_json(self.path, [])
        recent = [float(stamp) for stamp in history if current - float(stamp) < 3600]
        if len(recent) >= MAX_REQUESTS_PER_HOUR:
            raise UnsplashError(
                f"Local safety limit reached ({MAX_REQUESTS_PER_HOUR} requests/hour)."
            )
        recent.append(current)
        _write_json(self.path, recent)


class UnsplashClient:
    def __init__(
        self,
        access_key: str,
        ledger: RateLedger | None = None,
        opener: Any | None = None,
    ) -> None:
        self._access_key = access_key
        self._ledger = ledger or RateLedger()
        self._opener = opener or urllib.request.build_opener(NoRedirectHandler())
        self._requests_this_run = 0
        self._server_remaining: int | None = None

    def _get_json(self, url: str) -> Any:
        validate_api_url(url)
        if self._requests_this_run >= MAX_REQUESTS_PER_RUN:
            raise UnsplashError(
                f"Local safety limit reached ({MAX_REQUESTS_PER_RUN} requests/run)."
            )
        if (
            self._server_remaining is not None
            and self._server_remaining <= STOP_WHEN_REMAINING_AT_OR_BELOW
        ):
            raise UnsplashError("Unsplash rate-limit reserve reached; stopped safely.")

        self._ledger.record_request()
        self._requests_this_run += 1
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Client-ID {self._access_key}",
                "Accept-Version": "v1",
                "User-Agent": "KyotoBambooCouncilImagePicker/1.0",
            },
        )
        try:
            with self._opener.open(request, timeout=20) as response:
                remaining = response.headers.get("X-Ratelimit-Remaining")
                if remaining and remaining.isdigit():
                    self._server_remaining = int(remaining)
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403}:
                message = "Unsplash rejected the credentials or permissions."
            elif exc.code == 429:
                message = "Unsplash rate limit reached; stopped safely."
            else:
                message = f"Unsplash API returned HTTP {exc.code}."
            raise UnsplashError(message) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise UnsplashError("Could not connect to the official Unsplash API.") from exc
        except json.JSONDecodeError as exc:
            raise UnsplashError("Unsplash returned an unreadable response.") from exc

    def search(
        self,
        query: str,
        *,
        orientation: str | None = None,
        color: str | None = None,
        per_page: int = 10,
    ) -> dict[str, Any]:
        params: dict[str, str | int] = {
            "query": query,
            "page": 1,
            "per_page": per_page,
            "content_filter": "high",
        }
        if orientation:
            params["orientation"] = orientation
        if color:
            params["color"] = color
        url = f"{API_ROOT}/search/photos?{urllib.parse.urlencode(params)}"
        payload = self._get_json(url)
        return {
            "query": query,
            "searchedAt": datetime.now(timezone.utc).isoformat(),
            "results": [public_candidate(item) for item in payload.get("results", [])],
        }

    def trigger_download(self, download_location: str, photo_id: str) -> None:
        self._get_json(validate_download_url(download_location, photo_id))


def public_candidate(photo: dict[str, Any]) -> dict[str, Any]:
    user = photo.get("user") or {}
    user_links = user.get("links") or {}
    links = photo.get("links") or {}
    urls = photo.get("urls") or {}
    return {
        "id": photo.get("id"),
        "description": photo.get("description"),
        "altDescription": photo.get("alt_description"),
        "width": photo.get("width"),
        "height": photo.get("height"),
        "color": photo.get("color"),
        "urls": {
            key: urls.get(key)
            for key in ("raw", "full", "regular", "small", "thumb")
            if urls.get(key)
        },
        "photoUrl": add_utm(links["html"]) if links.get("html") else None,
        "downloadLocation": links.get("download_location"),
        "photographer": {
            "name": user.get("name"),
            "username": user.get("username"),
            "profileUrl": add_utm(user_links["html"])
            if user_links.get("html")
            else None,
        },
    }


def manifest_entry(candidate: dict[str, Any]) -> dict[str, Any]:
    photographer = candidate.get("photographer") or {}
    urls = candidate.get("urls") or {}
    image_url = urls.get("regular") or urls.get("full") or urls.get("raw")
    photo_url = candidate.get("photoUrl")
    profile_url = photographer.get("profileUrl")
    if not all(
        [candidate.get("id"), image_url, photo_url, profile_url, photographer.get("name")]
    ):
        raise UnsplashError("The selected photo is missing required attribution data.")
    validate_image_url(image_url)
    return {
        "id": candidate["id"],
        "source": "Unsplash",
        "imageUrl": image_url,
        "alt": candidate.get("altDescription")
        or candidate.get("description")
        or "Unsplash photo",
        "width": candidate.get("width"),
        "height": candidate.get("height"),
        "color": candidate.get("color"),
        "photoUrl": add_utm(photo_url),
        "photographer": {
            "name": photographer["name"],
            "username": photographer.get("username"),
            "profileUrl": add_utm(profile_url),
        },
        "attribution": f"Photo by {photographer['name']} on Unsplash",
        "selectedAt": datetime.now(timezone.utc).isoformat(),
    }


def save_selection(
    client: UnsplashClient,
    photo_id: str,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> dict[str, Any]:
    search = _read_json(CANDIDATES_PATH, {})
    candidate = next(
        (item for item in search.get("results", []) if item.get("id") == photo_id),
        None,
    )
    if candidate is None:
        raise UnsplashError("Photo ID was not found in the latest search results.")
    location = candidate.get("downloadLocation")
    if not location:
        raise UnsplashError("The selected photo has no download notification URL.")

    client.trigger_download(location, photo_id)
    entry = manifest_entry(candidate)
    manifest = _read_json(manifest_path, {"images": []})
    images = [item for item in manifest.get("images", []) if item.get("id") != photo_id]
    images.append(entry)
    _write_json(manifest_path, {"images": images})
    return entry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Search and select photos through the official Unsplash API."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser("search", help="Search photo candidates")
    search_parser.add_argument("query")
    search_parser.add_argument(
        "--orientation", choices=("landscape", "portrait", "squarish")
    )
    search_parser.add_argument(
        "--color",
        choices=(
            "black_and_white",
            "black",
            "white",
            "yellow",
            "orange",
            "red",
            "purple",
            "magenta",
            "green",
            "teal",
            "blue",
        ),
    )
    search_parser.add_argument("--per-page", type=int, default=10, choices=range(1, 21))

    select_parser = subparsers.add_parser(
        "select", help="Record a selected photo and trigger the download event"
    )
    select_parser.add_argument("photo_id")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    args = build_parser().parse_args(argv)
    try:
        client = UnsplashClient(load_access_key())
        if args.command == "search":
            result = client.search(
                args.query,
                orientation=args.orientation,
                color=args.color,
                per_page=args.per_page,
            )
            _write_json(CANDIDATES_PATH, result)
            print(f"Found {len(result['results'])} candidates. IDs:")
            for item in result["results"]:
                name = item.get("photographer", {}).get("name") or "Unknown"
                print(f"- {item.get('id')} | {name} | {item.get('altDescription') or ''}")
            print(f"Candidate metadata: {CANDIDATES_PATH}")
        elif args.command == "select":
            entry = save_selection(client, args.photo_id, DEFAULT_MANIFEST_PATH)
            print(
                f"Selected {entry['id']} by {entry['photographer']['name']}. "
                f"Manifest: {DEFAULT_MANIFEST_PATH}"
            )
        return 0
    except UnsplashError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
