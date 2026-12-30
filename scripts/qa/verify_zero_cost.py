"""Zero-cost gate: fail if tracked code or config could incur paid usage.

Policy (AGENTS.md "Chính sách chi phí 0 đồng"): the project must run with free,
keyless services only. This scans files tracked by Git (excluding prose docs)
for paid endpoints, paid SDKs, cloud deploy steps and billable CI runners.

Usage: python scripts/qa/verify_zero_cost.py   (exit 1 on any violation)
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/qa/verify_zero_cost.py"

# Prose may describe history; the gate checks what can actually run or deploy.
SKIP_PREFIXES = ("docs/",)
SKIP_SUFFIXES = (".md", ".png", ".jpg", ".jpeg", ".webp", ".pt", ".jar", ".sha256", ".ttf", ".otf")

PAID_PATTERNS = {
    # Paid map, routing, geocoding and place APIs.
    r"googleapis\.com": "Google Maps Platform / Google Cloud API",
    r"X-Goog-Api-Key": "Google API key header",
    r"\bGOOGLE_(?:ROUTES|MAPS|PLACES)_API_KEY\b|\bGOOGLE_CLOUD_PROJECT\b": "Google paid API/cloud configuration",
    r"MAPS_API_KEY": "Google Maps SDK key",
    r"play-services-maps|maps-compose|places:": "Google Maps/Places Android SDK",
    r"api\.mapbox\.com|com\.mapbox\.": "Mapbox (metered)",
    r"api\.maptiler\.com|stadiamaps\.com|tile\.thunderforest\.com": "metered map tiles",
    r"api\.here\.com|graphhopper\.com/api|api\.openrouteservice\.org": "metered routing API",
    # Paid AI APIs.
    r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis": "paid AI API",
    # Cloud deployment and billable infrastructure.
    r"gcloud\s+(?:run|app|functions|builds)\s+deploy": "Google Cloud deployment",
    r"google-github-actions/|aws-actions/|azure/(?:login|webapps-deploy)": "cloud deploy GitHub Action",
    r"serving\.knative\.dev|cloudsql-instances|gcsfuse": "Cloud Run / Cloud SQL / GCS",
    r"\bfirebase\b|com\.google\.firebase": "Firebase (Blaze plan can bill)",
    r"amazonaws\.com|boto3": "AWS",
}
FREE_RUNNERS = {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04"}


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    for name in out.decode("utf-8").split("\0"):
        if not name or name == SELF or name.startswith(SKIP_PREFIXES) or name.lower().endswith(SKIP_SUFFIXES):
            continue
        path = ROOT / name
        if path.is_file():
            yield name, path


def main() -> int:
    compiled = [(re.compile(p, re.IGNORECASE), why) for p, why in PAID_PATTERNS.items()]
    violations = []
    for name, path in tracked_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for pattern, why in compiled:
                if pattern.search(line):
                    violations.append(f"{name}:{number}: {why}: {line.strip()[:120]}")
            if name.startswith(".github/workflows/"):
                runner = re.match(r"\s*runs-on:\s*['\"]?([^'\"#\s]+)", line)
                if runner and runner.group(1) not in FREE_RUNNERS:
                    violations.append(f"{name}:{number}: billable or non-standard runner: {runner.group(1)}")
    if violations:
        print("ZERO_COST: FAIL — remove paid services or replace them with free, keyless ones:")
        print("\n".join(violations))
        return 1
    print("ZERO_COST: PASS — no paid endpoints, SDKs, cloud deploys or billable runners in tracked code/config")
    return 0


if __name__ == "__main__":
    sys.exit(main())
