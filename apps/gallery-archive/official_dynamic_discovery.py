#!/usr/bin/env python3
"""S17: bounded, read-only dynamic discovery on first-party publisher pages.
Never visit a repost, submit a form, access a paid gallery or publish a file.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from official_sample_recovery import _publisher_page, _publisher_photo

ROOT = Path(__file__).resolve().parents[2]
MIMMI_CATALOGUE = "https://djawaphoto.com/portfolio-cat/mimmi/"
YUI_WORK = "https://djawaphoto.com/portfolio/nikke-privaty-sharp-lesson/"
HOSTS = {"djawaphoto.com", "www.djawaphoto.com"}
MODELS = {"mimmi": re.compile(r"\bmimmi\b|밈미", re.I),
          "yui": re.compile(r"\byui\b|심유이|유이", re.I)}
MORE = re.compile(r"^(?:load more|show more|더 보기|더보기)$", re.I)
BOUNDARY = re.compile(r"sign in to (?:see|view)|log in to (?:see|view)|"
                      r"login to view more|members only|로그인 후 열람|"
                      r"verify you are human|access denied", re.I)
EXCLUDED = re.compile(r"related|recommend|similar|comment|sidebar|footer|product-card", re.I)


def publisher_origin(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in HOSTS
                and not p.username and not p.password and p.port in (None, 443))
    except (ValueError, TypeError):
        return False


def scoped_html(html, url, model):
    soup = BeautifulSoup(html, "html.parser")
    if BOUNDARY.search(soup.get_text(" ", strip=True)):
        return set(), set(), "access_boundary"
    root = (soup.select_one(".portfolio-content") or soup.select_one(".entry-content")
            or soup.select_one("article") or soup.select_one("main")
            or (soup.body if url == MIMMI_CATALOGUE else None))
    if root is None:
        return set(), set(), "no_article"
    heading = " ".join(t.get_text(" ", strip=True) for t in soup.select("title,h1,h2"))
    identity = heading if url == MIMMI_CATALOGUE else heading + " " + root.get_text(" ", strip=True)
    if not MODELS[model].search(identity):
        return set(), set(), "identity_unverified"

    def excluded(node):
        for parent in [node, *node.parents]:
            if parent is root:
                break
            if parent.name in ("aside", "footer", "nav"):
                return True
            if EXCLUDED.search(" ".join(parent.get("class", [])) + " " + str(parent.get("id", ""))):
                return True
        return False

    works, photos = set(), set()
    for a in root.select("a[href]"):
        if not excluded(a) and _publisher_page(urljoin(url, a["href"])):
            image = a.select_one("img")
            description = " ".join((a.get_text(" ", strip=True), str(a.get("title", "")), str(image.get("alt", "") if image else "")))
            if url != MIMMI_CATALOGUE or MODELS[model].search(description):
                works.add(urljoin(url, a["href"]))
    # A catalogue is a work-link source, not a photo source.
    if not _publisher_page(url):
        return works, photos, "ok"
    for tag in root.select("img,source,a[href]"):
        if excluded(tag):
            continue
        attrs = ("href",) if tag.name == "a" else ("src", "data-src", "data-original", "data-full", "srcset", "data-srcset")
        for attr in attrs:
            value = tag.get(attr, "")
            for part in value.split(",") if "srcset" in attr else [value]:
                token = part.strip().split()
                if token:
                    u = urljoin(url, token[0])
                    if _publisher_photo(u) and not re.search(r"logo|banner|avatar|placeholder|favicon", u, re.I):
                        photos.add(u)
    return works, photos, "ok"


def inspect(context, url, model, rounds=4):
    if url != MIMMI_CATALOGUE and not _publisher_page(url):
        raise ValueError("Not an approved publisher page")
    page = context.new_page()
    result = {"visited": 1, "http": None, "status": "unknown",
              "scrolls": 0, "more_clicks": 0, "initial_work_links": 0,
              "dynamic_work_links": 0, "initial_photo_urls": 0,
              "dynamic_photo_urls": 0}
    work_links, photo_urls = set(), set()
    try:
        def guard(route):
            req = route.request
            # Metadata only. No third-party requests, media downloads, or POST.
            if (not publisher_origin(req.url) or req.method not in ("GET", "HEAD")
                    or req.resource_type in ("image", "media", "font")
                    or (req.is_navigation_request() and
                        urlsplit(req.url).path.rstrip("/") != urlsplit(url).path.rstrip("/"))):
                route.abort()
            else:
                route.continue_()
        page.route("**/*", guard)
        response = page.goto(url, wait_until="domcontentloaded", timeout=18000)
        result["http"] = response.status if response else None
        if response is None or response.status >= 400:
            result["status"] = "http_" + str(result["http"])
            return result, work_links, photo_urls
        for i in range(rounds + 1):
            w, p, status = scoped_html(page.content(), url, model)
            if status != "ok":
                doc = BeautifulSoup(page.content(), "html.parser")
                result["public_title"] = doc.title.get_text(" ", strip=True)[:100] if doc.title else ""
                result["heading_count"] = len(doc.select("h1,h2"))
                result["publisher_work_links_in_dom"] = sum(_publisher_page(urljoin(url, a["href"])) for a in doc.select("a[href]"))
                result["status"] = status
                break
            work_links.update(w)
            photo_urls.update(p)
            if i == 0:
                result["initial_work_links"] = len(w)
                result["initial_photo_urls"] = len(p)
            result["status"] = "ok"
            if i == rounds:
                break
            # Only normal scroll or a visible, uniquely identified public
            # load-more button within the article/listing. Never click links,
            # payment controls, forms, or guessed selectors.
            page.evaluate("window.scrollBy(0, window.innerHeight)")
            result["scrolls"] += 1
            page.wait_for_timeout(300)
            if BOUNDARY.search(BeautifulSoup(page.content(), "html.parser").get_text(" ", strip=True)):
                result["status"] = "access_boundary"
                break
            button = page.locator("main, .portfolio-content, .entry-content, article").get_by_role("button", name=MORE)
            if button.count() == 1 and button.is_visible() and button.is_enabled():
                button.click(timeout=2000)
                result["more_clicks"] += 1
            page.wait_for_timeout(500)
        result["dynamic_work_links"] = len(work_links) - result["initial_work_links"]
        result["dynamic_photo_urls"] = len(photo_urls) - result["initial_photo_urls"]
    except Exception as exc:
        result["status"] = "error_" + type(exc).__name__
    finally:
        page.close()
    return result, work_links, photo_urls


def run():
    from playwright.sync_api import sync_playwright
    registry = json.loads((ROOT/"apps/gallery-archive/global_source_registry.json").read_text())
    registered = {(r["model"], r["url"]) for r in registry["sources"] if r.get("tier") == "official"}
    assert ("mimmi", MIMMI_CATALOGUE) in registered and ("yui", YUI_WORK) in registered
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=False, service_workers="block")
        for model, url in [("mimmi", MIMMI_CATALOGUE), ("yui", YUI_WORK)]:
            rows, work_links, photos = [], set(), set()
            r, w, p = inspect(context, url, model)
            rows.append(r)
            work_links.update(w)
            photos.update(p)
            if model == "mimmi" and r["status"] == "ok":
                # Only already registered official works observed on the
                # actual catalogue; one bounded detail page per test.
                known = json.loads((ROOT/"apps/mimmi-gallery/official-previews.json").read_text())
                official = {a.get("source") for a in known["albums"] if a.get("publisher") == "DJAWA"}
                for target in sorted(work_links & official)[:1]:
                    detail, _, candidates = inspect(context, target, model)
                    rows.append(detail)
                    photos.update(candidates)
            print("S17_OFFICIAL_DYNAMIC_EVIDENCE " + json.dumps({
                "model": model, "search_queries": 0,
                "visited_pages": sum(x["visited"] for x in rows),
                "work_link_candidates": len(work_links),
                "public_photo_url_candidates": len(photos),
                "new_sha": 0, "gallery_displayed": 0,
                "metadata_only": True, "pages": rows
            }), flush=True)
        context.close()
        browser.close()


if __name__ == "__main__":
    run()
