"""Check the hosted frontend, authentication and reviewed model."""

import argparse
import json
import os
import time
from base64 import b64encode
from urllib.error import URLError
from urllib.request import Request, urlopen


def fetch(root: str, path: str, *, authorization: str | None = None, payload=None):
    headers = {"Authorization": authorization} if authorization else {}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(root + path, data=data, headers=headers), timeout=90) as response:
        return response.status, response.read()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()
    root = args.url.rstrip("/")
    for _ in range(60):
        try:
            _, body = fetch(root, "/health")
            if json.loads(body).get("model_ready"):
                break
        except (URLError, ValueError):
            pass
        time.sleep(2)
    else:
        raise SystemExit("Hosted API did not reach model readiness")

    try:
        fetch(root, "/")
    except URLError as exc:
        if getattr(exc, "code", None) != 401 or "Basic" not in exc.headers.get(
            "WWW-Authenticate", ""
        ):
            raise
    else:
        raise SystemExit("Hosted dashboard did not challenge an unauthenticated request")

    secret = os.environ.get("APP_PASSWORD")
    if secret:
        authorization = "Basic " + b64encode(f"reviewer:{secret}".encode()).decode()
        _, html = fetch(root, "/performance", authorization=authorization)
        assert b'<div id="root">' in html
        _, sample = fetch(root, "/api/v1/model/sample", authorization=authorization)
        status, body = fetch(
            root, "/api/v1/predict", authorization=authorization, payload=json.loads(sample)
        )
        prediction = json.loads(body)
        assert status == 201
        assert 0 < prediction["probability"] < 1
        assert prediction["explanation"]["contributions"]
        _, saved = fetch(
            root, f"/api/v1/predictions/{prediction['id']}", authorization=authorization
        )
        assert json.loads(saved)["id"] == prediction["id"]
        print(f"Authenticated prediction persisted with model {prediction['model_version']}.")
    print("Hosted readiness and access verified.")


if __name__ == "__main__":
    main()
