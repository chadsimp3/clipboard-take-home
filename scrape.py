"""Scrape every Bellhaven location from the website (homepage + directory pages + detail pages)."""
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from common import ROOT, load_config, save_json


def fetch(url):
    """GET a web page and return parsed HTML."""
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


def find_detail_links(cfg):
    """Walk the homepage and every directory page; return ({detail_url: pages_linking_it}, pages)."""
    base, prefix = cfg["base_url"], cfg["detail_prefix"]
    to_visit, seen_pages, links = [urljoin(base, p) for p in cfg["start_pages"]], set(), {}
    while to_visit:
        page = to_visit.pop(0)
        if page in seen_pages:
            continue
        seen_pages.add(page)
        soup = fetch(page)
        for a in soup.find_all("a", href=True):
            href = urljoin(base, a["href"]).split("#")[0]
            path = href[len(base):]
            if path.startswith(prefix) and len(path) > len(prefix):
                links.setdefault(href, set()).add(page[len(base):] or "/")
            elif path.startswith("/communities?page="):
                to_visit.append(href)
    return links, sorted(p[len(base):] or "/" for p in seen_pages)


def parse_detail(url, soup):
    """Pull name, address, care offerings, administrator, phone from a detail page."""
    fields = {}
    for dt in soup.select("dl.detail dt"):
        fields[dt.get_text(strip=True).lower()] = dt.find_next_sibling("dd")
    addr_lines = [s.strip() for s in fields["address"].stripped_strings]
    street, cityline = addr_lines[0], addr_lines[-1]
    city, rest = cityline.rsplit(",", 1)
    state, zip_code = rest.split()
    return {
        "name": soup.h1.get_text(strip=True),
        "street": street,
        "city": city.strip(),
        "state": state,
        "zip": zip_code,
        "care_offerings": [b.get_text(strip=True) for b in fields["care offerings"].select(".badge")],
        "administrator": fields["administrator"].get_text(strip=True) if "administrator" in fields else "",
        "phone": fields["phone"].get_text(strip=True) if "phone" in fields else "",
        "url": url,
    }


def main():
    """Crawl, parse, save data/website_locations.json, print counts."""
    cfg = load_config()
    links, pages = find_detail_links(cfg)
    locations = []
    for url, found_on in sorted(links.items()):
        loc = parse_detail(url, fetch(url))
        loc["found_on"] = sorted(found_on)
        locations.append(loc)
    homepage_only = [l["name"] for l in locations if l["found_on"] == ["/"]]
    save_json(ROOT / "data" / "website_locations.json",
              {"count": len(locations), "scraped_at": datetime.now().astimezone().isoformat(timespec="seconds"),
               "pages_crawled": pages, "locations": locations})
    print(f"Crawled pages: {pages}")
    print(f"Locations: {len(locations)} (linked only from homepage: {homepage_only})")


if __name__ == "__main__":
    main()
