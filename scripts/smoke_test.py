#!/usr/bin/env python3
"""Check the local Compose stack without external Python dependencies."""

import argparse
import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch(url, timeout):
    with urlopen(url, timeout=timeout) as response:
        return response.read().decode("utf-8")


def check_stack(timeout=5):
    """Return a list of (check name, error) tuples; an empty error means pass."""
    checks = {
        "demo app": ("http://localhost:4000/api/health", lambda body: json.loads(body)["status"] == "healthy"),
        "collector health": ("http://localhost:13133/", lambda body: True),
        "prometheus readiness": ("http://localhost:9090/-/ready", lambda body: True),
        "collector scrape": (
            'http://localhost:9090/api/v1/query?query=up%7Bjob%3D%22otel-collector%22%7D',
            lambda body: collector_up(json.loads(body)),
        ),
        "grafana": ("http://localhost:3001/api/health", lambda body: json.loads(body)["database"] == "ok"),
        "loki": ("http://localhost:3100/ready", lambda body: True),
        "tempo": ("http://localhost:3200/ready", lambda body: True),
        "alertmanager": ("http://localhost:9093/-/ready", lambda body: True),
    }
    results = []
    for name, (url, validate) in checks.items():
        try:
            if not validate(fetch(url, timeout)):
                raise ValueError("unexpected response or unhealthy scrape target")
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            results.append((name, str(exc)))
        else:
            results.append((name, ""))
    return results


def collector_up(payload):
    if payload["status"] != "success":
        return False
    targets = payload["data"]["result"]
    return bool(targets) and all(float(target["value"][1]) == 1 for target in targets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempts", type=int, default=12, help="maximum check rounds")
    parser.add_argument("--interval", type=float, default=5, help="seconds between check rounds")
    parser.add_argument("--timeout", type=float, default=3, help="seconds per HTTP check")
    args = parser.parse_args()
    if args.attempts < 1 or args.interval < 0 or args.timeout <= 0:
        parser.error("attempts and timeout must be positive; interval cannot be negative")
    for attempt in range(1, args.attempts + 1):
        results = check_stack(args.timeout)
        print(f"Check round {attempt}/{args.attempts}")
        for name, error in results:
            print(f"  {'FAIL' if error else 'PASS'} {name}{': ' + error if error else ''}")
        if not any(error for _, error in results):
            return 0
        if attempt < args.attempts:
            time.sleep(args.interval)
    return 1


if __name__ == "__main__":
    sys.exit(main())
