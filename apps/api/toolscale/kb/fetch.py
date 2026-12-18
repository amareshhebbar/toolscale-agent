from __future__ import annotations

import re
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import httpx

SITEMAPS = ["https://developer.paypal.com/sitemap.xml"]
LLMS_TXT = "https://docs.paypal.ai/llms.txt"
UA = "ToolScaleDocsBot/1.0 (+https://github.com/amareshhebbar)"


def discover(limit: int = 400, include: tuple[str, ...] = ("/docs/", "/api/rest/", "/reference/")) -> list[str]:
    urls: list[str] = []
    with httpx.Client(timeout=20, headers={"User-Agent": UA}, follow_redirects=True) as c:
        try:
            r = c.get(LLMS_TXT)
            if r.status_code == 200:
                urls += re.findall(r"\((https?://[^)\s]+\.md)\)", r.text)
        except httpx.HTTPError:
            pass
        for sm in SITEMAPS:
            try:
                r = c.get(sm)
            except httpx.HTTPError:
                continue
            if r.status_code != 200:
                continue
            locs = re.findall(r"<loc>([^<]+)</loc>", r.text)
            for loc in locs:
                if loc.endswith(".xml"):
                    try:
                        sub = c.get(loc)
                        locs_sub = re.findall(r"<loc>([^<]+)</loc>", sub.text)
                        urls += [u for u in locs_sub if any(x in u for x in include)]
                    except httpx.HTTPError:
                        continue
                elif any(x in loc for x in include):
                    urls.append(loc)
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:limit]


def fetch(urls: list[str], raw_dir: str | Path, clean_dir: str | Path, delay: float = 1.0) -> int:
    import trafilatura

    raw, clean = Path(raw_dir), Path(clean_dir)
    raw.mkdir(parents=True, exist_ok=True)
    clean.mkdir(parents=True, exist_ok=True)
    robots: dict[str, urllib.robotparser.RobotFileParser] = {}
    n = 0
    with httpx.Client(timeout=30, headers={"User-Agent": UA}, follow_redirects=True) as c:
        for u in urls:
            host = urlparse(u).scheme + "://" + urlparse(u).netloc
            if host not in robots:
                rp = urllib.robotparser.RobotFileParser()
                try:
                    rp.parse(c.get(host + "/robots.txt").text.splitlines())
                except httpx.HTTPError:
                    rp.parse([])
                robots[host] = rp
            if not robots[host].can_fetch(UA, u):
                continue
            try:
                r = c.get(u)
            except httpx.HTTPError:
                continue
            if r.status_code != 200:
                continue
            name = re.sub(r"[^A-Za-z0-9]+", "_", urlparse(u).path).strip("_")[:120] or "index"
            (raw / f"{name}.txt").write_text(r.text)
            text = r.text if u.endswith(".md") else (trafilatura.extract(r.text, output_format="markdown", include_tables=True) or "")
            if len(text) > 200:
                (clean / f"{name}.md").write_text(f"source: {u}\n{text}")
                n += 1
            time.sleep(delay)
    return n
