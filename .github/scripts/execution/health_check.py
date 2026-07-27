#!/usr/bin/env python3
"""
Health check for local service startup.
Polls a URL until it responds or timeout is reached.

Usage:
  python3 health_check.py <url> [--timeout 60] [--interval 2] [--endpoint /health]
"""

import sys
import time
import urllib.request
import urllib.error
import argparse


def check_url(url, timeout, interval):
    """Poll url until HTTP 2xx response or timeout."""
    deadline = time.time() + timeout
    last_error = None

    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, method="HEAD")
            resp = urllib.request.urlopen(req, timeout=min(interval, 10))
            if 200 <= resp.status < 400:
                print(f"OK: {url} responded {resp.status} after {timeout - (deadline - time.time()):.0f}s", file=sys.stderr)
                return True
            last_error = f"HTTP {resp.status}"
        except urllib.error.HTTPError as e:
            last_error = f"HTTP {e.code}"
        except Exception as e:
            last_error = str(e)

        print(f"Waiting... ({last_error})", file=sys.stderr)
        time.sleep(interval)

    print(f"TIMEOUT: {url} did not respond within {timeout}s (last: {last_error})", file=sys.stderr)
    return False


def main():
    parser = argparse.ArgumentParser(description="Health check for local service startup")
    parser.add_argument("url", help="URL to poll (e.g., http://localhost:8080)")
    parser.add_argument("--timeout", type=int, default=60, help="Max wait seconds (default: 60)")
    parser.add_argument("--interval", type=int, default=2, help="Poll interval seconds (default: 2)")
    parser.add_argument("--endpoint", default="/health", help="Health endpoint path to append (default: /health)")

    args = parser.parse_args()

    url = args.url.rstrip("/")
    if not url.endswith(args.endpoint):
        url = url + args.endpoint

    success = check_url(url, args.timeout, args.interval)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
