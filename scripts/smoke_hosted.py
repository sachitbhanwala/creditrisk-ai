"""Verify hosted readiness and the Google sign-in gate."""

import argparse
import json
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, build_opener

import certifi


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    root = parser.parse_args().url.rstrip("/")
    trust = ssl.create_default_context()
    trust.load_verify_locations(certifi.where())
    browser = build_opener(NoRedirect(), HTTPSHandler(context=trust))
    for _ in range(60):
        try:
            with browser.open(root + "/health", timeout=10) as response:
                if json.load(response).get("model_ready"):
                    break
        except (URLError, ValueError):
            pass
        time.sleep(2)
    else:
        raise SystemExit("Hosted API did not reach model readiness")

    for path, expected in [("/", 303), ("/api/v1/predictions", 401)]:
        try:
            with browser.open(root + path, timeout=20):
                raise SystemExit(f"{path} is accessible without signing in")
        except HTTPError as exc:
            if exc.code != expected or "WWW-Authenticate" in exc.headers:
                raise
            if path == "/" and exc.headers.get("Location") != "/login":
                raise SystemExit("Dashboard did not redirect to the sign-in page")

    with browser.open(root + "/login", timeout=20) as page:
        assert b"Sign in with Google" in page.read()
    with browser.open(root + "/google-sign-in.png", timeout=20) as image:
        assert image.read(8) == b"\x89PNG\r\n\x1a\n"
    print("Hosted readiness, Google sign-in page and private API verified.")


if __name__ == "__main__":
    main()
