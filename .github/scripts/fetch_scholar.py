"""Fetch citation stats from a public Google Scholar profile and write them as JSON.

Exits non-zero (without writing) if the page can't be parsed, so a blocked
request never overwrites the last good numbers.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone

USER = "gojQWGIAAAAJ"
URL = f"https://scholar.google.com/citations?user={USER}&hl=en"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def main(out_path: str) -> int:
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", "replace")

    # Stats table: [citations all, since, h all, since, i10 all, since]
    nums = [int(n) for n in re.findall(r'class="gsc_rsb_std">(\d+)<', html)]
    if len(nums) < 6:
        print("Could not parse Scholar stats (blocked or layout changed).", file=sys.stderr)
        return 1

    data = {
        "citations": nums[0],
        "h_index": nums[2],
        "i10_index": nums[4],
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(out_path, "w") as f:
        json.dump(data, f, indent=2)
    print(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "scholar.json"))
