"""Fetch citation stats for a Google Scholar profile and write them as JSON.

Google Scholar blocks most requests from cloud IPs (GitHub Actions runners
get HTTP 429 / CAPTCHA pages), so the primary source is SerpApi's
google_scholar_author engine when a SERPAPI_KEY is set (free plan: 250
searches/month; this job uses ~30). Without a key, or if SerpApi fails, it
falls back to fetching the public profile page directly.

Exits non-zero (without writing) if no source works, so a blocked request
never overwrites the last good numbers.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USER = "gojQWGIAAAAJ"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def _get(url: str, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def from_serpapi(key: str) -> dict:
    q = urllib.parse.urlencode({
        "engine": "google_scholar_author",
        "author_id": USER,
        "hl": "en",
        "api_key": key,
    })
    data = json.loads(_get(f"https://serpapi.com/search.json?{q}"))
    if "error" in data:
        raise RuntimeError(data["error"])
    stats = {}
    for row in data["cited_by"]["table"]:
        stats.update({k: v["all"] for k, v in row.items()})
    return {
        "citations": int(stats["citations"]),
        "h_index": int(stats["h_index"]),
        "i10_index": int(stats["i10_index"]),
    }


def from_scholar() -> dict:
    html = _get(f"https://scholar.google.com/citations?user={USER}&hl=en",
                {"User-Agent": UA, "Accept-Language": "en"})
    # Stats table: [citations all, since, h all, since, i10 all, since]
    nums = [int(n) for n in re.findall(r'class="gsc_rsb_std">(\d+)<', html)]
    if len(nums) < 6:
        raise RuntimeError("could not parse stats (blocked or layout changed)")
    return {"citations": nums[0], "h_index": nums[2], "i10_index": nums[4]}


def main(out_path: str) -> int:
    sources = []
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if key:
        sources.append(("SerpApi", lambda: from_serpapi(key)))
    sources.append(("Google Scholar", from_scholar))

    for name, fetch in sources:
        try:
            stats = fetch()
        except Exception as e:  # noqa: BLE001 - try the next source
            print(f"{name}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        stats["source"] = name
        stats["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(out_path, "w") as f:
            json.dump(stats, f, indent=2)
        print(stats)
        return 0

    print("All sources failed; keeping the previous numbers.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "scholar.json"))
