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


# Real public-source acceptance inputs. ESA is a functional control only,
# wholly unrelated to the two models; never return its URLs for acquisition.
ESA_CONTROL = "https://www.esa.int/media-collection/gateway"
SOCIAL = {
    "yui-x": ("yui", "super_yuisan", "https://x.com/super_yuisan/media"),
    "mimmi-x": ("mimmi", "Mimmi_official", "https://x.com/Mimmi_official/media"),
    "mimmi-instagram": ("mimmi", "mimmissu17", "https://www.instagram.com/mimmissu17/"),
}
FEED_MORE = re.compile(r"^(?:load more|show more|더 보기|더보기)$", re.I)


def esa_candidates(html):
    """Count actual image links, not multiple srcset widths or video links."""
    soup = BeautifulSoup(html, "html.parser")
    out = set()
    for img in soup.select("img"):
        # The image collection renders its title as alt text; video posters
        # and generic decoration do not count.
        alt = img.get("alt", "").strip()
        if not alt or alt.casefold() in {"image", "alternative text", "logo"}:
            continue
        for attr in ("src", "data-src", "data-original"):
            p = urlsplit(urljoin(ESA_CONTROL, img.get(attr, "")))
            if p.scheme == "https" and p.hostname == "media.esa.int":
                out.add(alt)
                break
    return out


def x_candidates(html, account):
    """Exact original-author article and media asset; never retweets/replies."""
    soup = BeautifulSoup(html, "html.parser")
    ids = set()
    own = re.compile(r"^/" + re.escape(account) + r"/status/[0-9]+(?:/photo/[1-4])?/?$", re.I)
    for article in soup.select('article[data-testid="tweet"],article'):
        name = article.select_one('[data-testid="User-Name"]')
        if not name or not any(
                a.get("href", "").rstrip("/").casefold() == "/" + account.casefold()
                or own.fullmatch(a.get("href", ""))
                for a in name.select("a[href]")):
            continue
        if article.select_one('[data-testid="socialContext"]') or not any(
                own.fullmatch(a.get("href", "")) for a in article.select("a[href]")):
            continue
        for img in article.select('[data-testid="tweetPhoto"] img[src]'):
            p = urlsplit(img["src"])
            if p.scheme == "https" and p.hostname == "pbs.twimg.com" and p.path.startswith("/media/"):
                ids.add(re.sub(r"\.(?:jpe?g|png|webp)$", "", p.path, flags=re.I))
    return ids


def instagram_candidates(html, account):
    # A profile grid is metadata only, not proof of original photo bytes.
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("header")
    if not heading or not re.search(r"(?<!\w)" + re.escape(account) + r"(?!\w)", heading.get_text(" ", strip=True), re.I):
        return set()
    out = set()
    for anchor in soup.select("main article a[href],main a[href]"):
        p = urlsplit(urljoin("https://www.instagram.com/", anchor["href"]))
        if p.hostname == "www.instagram.com" and re.fullmatch(r"/p/[A-Za-z0-9_-]+/?", p.path) and anchor.select_one("img"):
            out.add(p.path.rstrip("/"))
    return out


def public_feed_probe(context, source, url, extract, allowed_hosts, rounds=4, *, _loopback_fixture=False):
    """Compare actual navigation response HTML to rendered/scroll DOM.

    Only a declared source, GET/HEAD and declared first-party asset hosts.
    No login, cookie reuse, media download, API calls or guessed pagination.
    """
    start = urlsplit(url)
    if _loopback_fixture:
        if start.scheme != "http" or start.hostname != "127.0.0.1" or start.port is None:
            raise ValueError("fixture must be a dedicated loopback HTTP server")
    elif start.scheme != "https" or start.hostname not in allowed_hosts:
        raise ValueError("not an approved HTTPS source")
    blocked, failed = set(), set()
    page = context.new_page()
    row = {"source": source, "visited_pages": 1, "http": None, "status": "unknown",
           "static": 0, "initial_render": 0, "after_dynamic": 0,
           "added_after_interaction": 0, "scrolls": 0, "more_clicks": 0,
           "new_sha": 0, "gallery_displayed": 0,
           "functional_control_only": _loopback_fixture or source == "esa-control"}
    try:
        page.on("response", lambda res: failed.add((res.status, urlsplit(res.url).hostname, urlsplit(res.url).path[:160])) if res.status >= 400 and res.request.resource_type in ("xhr", "fetch", "script") else None)
        def guard(route):
            req = route.request
            p = urlsplit(req.url)
            exact = (p.hostname == start.hostname and p.path.rstrip("/") == start.path.rstrip("/"))
            allowed_origin = ((p.scheme, p.hostname, p.port) == (start.scheme, start.hostname, start.port)
                              if _loopback_fixture else
                              p.scheme == "https" and p.hostname in allowed_hosts and p.port in (None, 443))
            if (not allowed_origin or p.username or p.password
                    or req.method not in ("GET", "HEAD")
                    or req.resource_type in ("image", "media", "font")
                    or (req.is_navigation_request() and not exact)):
                if req.resource_type in ("xhr", "fetch", "script"):
                    blocked.add((req.resource_type, req.method, p.hostname or "", p.path[:160]))
                route.abort()
            else:
                route.continue_()
        page.route("**/*", guard)
        response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
        row["http"] = response.status if response else None
        if not response or response.status >= 400:
            row["status"] = "http_" + str(row["http"])
            return row
        static = extract(response.text())
        row["static"] = len(static)
        page.wait_for_timeout(1600)
        def access_boundary():
            text = page.locator("body").inner_text(timeout=3000)
            if BOUNDARY.search(text):
                return True
            if source.endswith("-x"):
                # X's logged-out / error page is not a public media feed.
                return bool(re.search(r"something went wrong|log in to x|sign in to x|don.t miss what.s happening", text, re.I)) and not extract(page.content())
            if source.endswith("instagram"):
                return bool(re.search(r"log in to instagram|log in to see", text, re.I)) and not extract(page.content())
            return False
        if access_boundary():
            row["status"] = "access_boundary"
            return row
        initial = extract(page.content())
        row["initial_render"] = len(initial)
        seen = set(initial)
        if source == "esa-control":
            doc = BeautifulSoup(page.content(), "html.parser")
            row["diagnostic"] = {"title": (doc.title.get_text(strip=True)[:100] if doc.title else ""), "img_count": len(doc.select("img")), "media_img_count": sum("media.esa.int" in str(img) for img in doc.select("img")), "load_more_elements": page.get_by_text(FEED_MORE, exact=True).count(), "image_alt_count": sum(bool(img.get("alt", "").strip()) for img in doc.select("img"))}
        for _ in range(rounds):
            if access_boundary():
                row["status"] = "access_boundary"
                break
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            row["scrolls"] += 1
            page.wait_for_timeout(700)
            if access_boundary():
                row["status"] = "access_boundary"
                break
            seen.update(extract(page.content()))
            # Semantic button, within content, not a submit/payment/link control.
            controls = page.locator("main, article, .portfolio-content, .entry-content").get_by_role("button", name=FEED_MORE)
            visible = [controls.nth(i) for i in range(controls.count()) if controls.nth(i).is_visible()]
            if len(visible) == 1 and visible[0].is_enabled() and visible[0].evaluate(
                    "(el) => !el.closest('form') && !el.closest('a')"):
                visible[0].click(timeout=4000)
                row["more_clicks"] += 1
            page.wait_for_timeout(1000 if _loopback_fixture else 3000)
            if access_boundary():
                row["status"] = "access_boundary"
                break
            seen.update(extract(page.content()))
        row["after_dynamic"] = len(seen)
        row["added_after_interaction"] = len(seen - initial)
        if row["status"] != "access_boundary":
            row["status"] = "dynamic_gain" if len(seen) > len(static) and seen - initial else "no_dynamic_gain"
    except Exception as exc:
        row["status"] = "error_" + type(exc).__name__
    finally:
        row["blocked_metadata_requests"] = sorted(blocked)[:25]
        row["failed_metadata_responses"] = sorted(failed)[:25]
        page.close()
    return row


def test_s17_local_dynamic(browser):
    """Actual HTTP + Chromium DOM, not static HTML simulation or mocked browser."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread

    script = """
let batch = 0, busy = false;
async function load() {
  if (busy || batch >= (mode === 'more' ? 1 : 2)) return;
  busy = true;
  const response = await fetch('/batch/' + (batch + 1));
  if (!response.ok) throw Error('fixture fetch failed');
  const ids = await response.json();
  for (const id of ids) {
    const img = document.createElement('img');
    img.src = '/wp-content/uploads/2026/11/fixture-' + id + '.jpg';
    img.alt = 'Fixture ' + id;
    document.querySelector('#photos').append(img);
  }
  batch++;
  busy = false;
  if (mode === 'more') document.querySelector('button').disabled = true;
}
if (mode === 'more') document.querySelector('button').addEventListener('click', load);
else window.addEventListener('scroll', () => {
  if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4) load();
});
"""
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            if self.path in ("/more", "/scroll"):
                mode = self.path[1:]
                button = '<button type="button">Load more</button>' if mode == "more" else ""
                body = ('<!doctype html><title>Yui</title><style>img{display:block;width:200px;height:680px}</style>'
                        '<main><h1>Yui</h1><div id="photos">'
                        '<img src="/wp-content/uploads/2026/11/fixture-1.jpg">'
                        '<img src="/wp-content/uploads/2026/11/fixture-2.jpg">'
                        '</div>' + button + '</main><script>const mode=' + json.dumps(mode) + ';' + script + '</script>')
                content_type = "text/html"
            elif self.path in ("/batch/1", "/batch/2"):
                n = int(self.path[-1])
                body = json.dumps(list(range(3 + (n-1)*5, 8 + (n-1)*5)))
                content_type = "application/json"
            else:
                self.send_error(404)
                return
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        for mode, expected, expected_batches in (("more", 7, 1), ("scroll", 12, 2)):
            requests.clear()
            context = browser.new_context(accept_downloads=False, service_workers="block", viewport={"width":800,"height":600})
            try:
                row = public_feed_probe(
                    context, "fixture-" + mode,
                    f"http://127.0.0.1:{server.server_port}/{mode}",
                    lambda html: scoped_html(html, YUI_WORK, "yui")[1],
                    {"127.0.0.1"}, rounds=2, _loopback_fixture=True)
            finally:
                context.close()
            row["test"] = "test_s17_" + ("load_more" if mode == "more" else "infinite_scroll")
            row["metadata_fetches"] = sum(p.startswith("/batch/") for p in requests)
            print("S17_FIXTURE " + json.dumps(row), flush=True)
            assert row["status"] == "dynamic_gain", row
            assert (row["static"], row["initial_render"], row["after_dynamic"]) == (2, 2, expected), row
            assert row["metadata_fetches"] == expected_batches, row
            assert row["more_clicks"] == (1 if mode == "more" else 0), row
            assert not any(p.endswith(".jpg") for p in requests), requests
    finally:
        server.shutdown()
        worker.join()
        server.server_close()


def run():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            test_s17_local_dynamic(browser)
            # Known access failures: 50008191876; do not retry or use mirrors.
            for source, http in (("yui-x", 403), ("mimmi-x", 403), ("mimmi-instagram", 429)):
                print("S17_ACCESS " + json.dumps({"source":source, "http":http,
                      "status":"access_unavailable", "prior_run":50008191876, "visited_pages":0}), flush=True)
            # One live run on the approved official publisher only. Metadata
            # is not stored-photo proof; no archive writes in this diagnostic.
            for model, url in (("yui", YUI_WORK), ("mimmi", MIMMI_CATALOGUE)):
                context = browser.new_context(accept_downloads=False, service_workers="block")
                try:
                    row = public_feed_probe(context, model + "-official", url,
                               lambda html: scoped_html(html, url, model)[1],
                               HOSTS, rounds=2)
                    print("S17_DYNAMIC_COMPARISON " + json.dumps(row), flush=True)
                finally:
                    context.close()
        finally:
            browser.close()


if __name__ == "__main__":
    run()
