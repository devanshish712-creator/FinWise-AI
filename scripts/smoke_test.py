"""Verify the live Streamlit health endpoint and all user-facing pages."""

import argparse
from math import isfinite
from urllib.error import URLError
from urllib.parse import urljoin, urlparse
from urllib.request import urlopen

_PAGES = {
    "Profile": "Financial profile",
    "Dashboard": "Financial health dashboard",
    "Simulator": "Scenario simulator",
    "Compare": "Scenario comparison",
    "Learn": "Learn",
}


def _check_health(base_url: str, timeout_seconds: float) -> None:
    health_url = urljoin(base_url.rstrip("/") + "/", "_stcore/health")
    try:
        with urlopen(health_url, timeout=timeout_seconds) as response:
            if response.status != 200:
                raise RuntimeError(
                    f"Health endpoint returned HTTP {response.status}: {health_url}"
                )
    except URLError as error:
        raise RuntimeError(f"Health endpoint is unavailable: {error}") from error


def run_smoke_test(base_url: str, timeout_seconds: float) -> None:
    parsed_url = urlparse(base_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Provide a complete http:// or https:// service URL.")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError(
            "Install the smoke-test browser with "
            "'python -m pip install playwright' and "
            "'python -m playwright install chromium'."
        ) from error

    _check_health(base_url, timeout_seconds)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(timeout_seconds * 1000)
        page.goto(base_url, wait_until="domcontentloaded")
        page.locator('[data-testid="stAppViewContainer"]').wait_for()

        for navigation_label, heading in _PAGES.items():
            page.get_by_role("link", name=navigation_label).click()
            page.get_by_role("heading", name=heading, exact=True).wait_for()
            if page.locator('[data-testid="stException"]').count():
                raise RuntimeError(f"The {navigation_label} page rendered an error.")
            print(f"PASS {navigation_label}")

        browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Base URL of the deployed Streamlit app")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if not isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive.")
    try:
        run_smoke_test(args.url, args.timeout)
    except (RuntimeError, ValueError, URLError) as error:
        parser.exit(1, f"FAIL {error}\n")
    print("PASS health endpoint and all five pages")


if __name__ == "__main__":
    main()
