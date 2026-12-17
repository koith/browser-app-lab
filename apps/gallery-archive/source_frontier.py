#!/usr/bin/env python3
"""Durable, bounded metadata discovery frontier for permitted public catalogues.

Search jobs are generated lazily from the evolving name ledger. Observed links
and reverse-search leads share the same page queue. No photo bytes, guessed
URLs, authentication, or bypass of existing collector/source gates.
"""
from __future__ import annotations
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from source_name_ledger import queries, observe, key, forms
from source_alias_search import (ENGINES, MODELS, exact_work_in_text, https_page,
                                 page_matches, source_headings, load_html, hits_from_html)
from collector_v2_strategy import verify_identity

VERSION = 1
PROOF = "unique_named_work_page_model_and_edition"
MAX_ATTEMPTS = 3


def read_state(path, model):
    if path is None or not Path(path).is_file():
        return {"version": VERSION, "model": model, "run": 0,
                "queries": {}, "pages": {}, "verified": {}, "hosts": [], "native_forms": {}}
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    if state.get("version") != VERSION or state.get("model") != model:
        raise ValueError("FRONTIER_MODEL_OR_VERSION_MISMATCH")
    for field in ("queries", "pages", "verified"):
        if not isinstance(state.get(field), dict):
            raise ValueError("FRONTIER_INVALID_" + field)
    if not isinstance(state.get("hosts"), list):
        raise ValueError("FRONTIER_INVALID_HOSTS")
    state.setdefault("native_forms", {})
    if not isinstance(state["native_forms"], dict):
        raise ValueError("FRONTIER_INVALID_NATIVE_FORMS")
    return state


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False,
                                    separators=(",", ":")) + "\n", encoding="utf-8")
    temporary.replace(path)


def clean_url(url):
    if not isinstance(url, str):
        return None
    try:
        p = urlsplit(url)
        canonical = urlunsplit((p.scheme, p.netloc.lower(), p.path or "/", p.query, ""))
    except ValueError:
        return None
    return canonical if https_page(canonical) else None


def enqueue(state, url, origin, *, catalogue=False):
    url = clean_url(url)
    if not url:
        return False
    pages = state["pages"]
    if url in pages:
        row = pages[url]
        if catalogue and not row.get("catalogue"):
            row["catalogue"] = True
            # A page previously inspected only as a detail may have skipped
            # pagination and native forms. Replay it once under its new role.
            if row["status"] == "done":
                row.update(status="pending", attempts=0, next_run=0)
                return True
        return False
    pages[url] = {"origin": str(origin)[:500], "catalogue": bool(catalogue),
                  "status": "pending", "attempts": 0, "next_run": 0}
    return True


def eligible(row, run):
    return row is None or (row["status"] in ("pending", "retry")
                            and row.get("next_run", 0) <= run)


def outcome(row, status, run):
    row["attempts"] = row.get("attempts", 0) + 1
    row["last_result"] = status
    if status == "ok":
        row["status"] = "done"
    elif status == "no_hits":
        row["status"] = "empty"
    elif status in ("unsafe", "access_boundary", "http_401", "http_403",
                    "http_404", "http_410", "not_html", "oversized"):
        row["status"] = "blocked"
    elif row["attempts"] >= MAX_ATTEMPTS:
        row["status"] = "failed"
    else:
        row["status"] = "retry"
        row["next_run"] = run + 2 ** row["attempts"]


def seed_reverse(state, report, works):
    if not isinstance(report, dict) or report.get("research_only") is not True:
        return
    for seed in report.get("results", []):
        if seed.get("model") != state["model"]:
            continue
        for hit in seed.get("candidate_pages", []):
            if not isinstance(hit, dict):
                continue
            url = hit.get("url")
            hint = str(hit.get("label", "")) + " " + str(url or "")
            structured = (hit.get("source_engine") in
                          ("yandex_sites", "bing_visual_pages_including")
                          and isinstance(hit.get("matched_image_url"), str)
                          and hit["matched_image_url"].startswith("https://"))
            if structured or any(exact_work_in_text(w, hint) for w in works):
                enqueue(state, url, "reverse:" + str(seed.get("album_id", "")))


def observed_links(html, page, model, works, catalogue):
    """Only observed same-origin links; pagination requires a relevant listing.

    Never invent page numbers, follow archives, login URLs or arbitrary ads.
    Links to another domain enter through independent search evidence instead.
    """
    soup = BeautifulSoup(html, "html.parser")
    origin = urlsplit(page).netloc.lower()
    for node in soup.select("a[href], link[rel][href]"):
        href = clean_url(urljoin(page, node.get("href", "")))
        if not href or urlsplit(href).netloc.lower() != origin or href == page:
            continue
        parts = set(urlsplit(href).path.lower().split("/"))
        if parts & {"login", "signin", "sign-in", "signup", "register",
                    "account", "logout", "checkout", "cart"}:
            continue
        rel = node.get("rel") or []
        if isinstance(rel, str):
            rel = rel.split()
        rel = {str(value).lower() for value in rel}
        if node.name == "link":
            # A canonical/style/feed link is not an observed catalogue page.
            if catalogue and "next" in rel:
                yield href, True
            continue
        pagination = "next" in rel or bool(node.find_parent(
            class_=lambda c: c and any(k in c.split() for k in
                       ("pagination", "nav-links", "page-numbers"))))
        label = " ".join((node.get_text(" ", strip=True),
                          str(node.get("title") or ""), urlsplit(href).path))
        relevant = bool(MODELS[model].search(label)) or any(
            exact_work_in_text(w, label) for w in works)
        path_parts = set(urlsplit(href).path.lower().split("/"))
        is_listing = bool(path_parts & {"tag", "tags", "category", "categories",
                                      "actor", "model", "models", "portfolio-cat"})
        if relevant or (catalogue and pagination):
            yield href, bool((catalogue and pagination) or (relevant and is_listing))


def observed_search_forms(html, page):
    """Discover explicit same-origin, read-only catalogue search forms.

    Only simple public GET search controls are supported. Never submit POST,
    credentials, hidden state, account fields, or invented endpoints.
    """
    soup = BeautifulSoup(html, "html.parser")
    parent = urlsplit(page)
    for form in soup.select("form"):
        if form.get("method", "get").lower() != "get" or form.has_attr("onsubmit"):
            continue
        controls = [x for x in form.select("input,select,textarea")
                    if x.get("name") and not x.has_attr("disabled")]
        fields = [x for x in controls if x.name == "input" and
                  x.get("type", "text").lower() in ("text", "search")]
        if len(fields) != 1 or len(controls) != 1:
            continue
        field = fields[0]
        name = field["name"]
        if not name or len(name) > 40 or not all(c.isalnum() or c in "_-" for c in name):
            continue
        if (field.get("type", "text").lower() != "search" and
                name.lower() not in ("q", "s", "search", "query", "keyword", "keywords")):
            continue
        # Submitter-specific overrides have different semantics; do not use
        # them as if they were a simple read-only search endpoint.
        if form.select_one("[formaction],[formmethod],[formenctype]"):
            continue
        action = clean_url(urljoin(page, form.get("action") or page))
        if not action:
            continue
        p = urlsplit(action)
        if p.netloc != parent.netloc or p.scheme != parent.scheme or p.query:
            continue
        yield action, name


def register_search_forms(state, html, page):
    count = 0
    for action, field in observed_search_forms(html, page):
        fid = sha256((action + "\0" + field).encode()).hexdigest()[:32]
        if fid not in state["native_forms"]:
            state["native_forms"][fid] = {"action": action, "field": field, "source": page}
            count += 1
    return count


def native_jobs(db, state, works):
    """Lazily enumerate observed search endpoints and existing name variants."""
    model = state["model"]
    # The input is an existing catalogue label, never hidden form data.
    names = [x["name"] for x in db["model_names"].get(model, [])]
    per_work = []
    for work in works:
        titles = []
        for row in db["works"][work]:
            titles.extend(forms(row["name"]))
        per_work.append(list(dict.fromkeys(titles)))
    def terms():
        yield from names
        for i in range(max([len(x) for x in per_work] or [0])):
            for variants in per_work:
                if i < len(variants):
                    yield variants[i]
    # Interleave endpoints per term so the first site cannot monopolize
    # the native-search allowance.
    for term in dict.fromkeys(terms()):
        if not isinstance(term, str) or not term.strip() or len(term) > 220:
            continue
        for row in state["native_forms"].values():
            action = clean_url(row.get("action"))
            source = clean_url(row.get("source"))
            field = row.get("field")
            if (not action or not source or not isinstance(field, str) or
                    urlsplit(action).netloc != urlsplit(source).netloc or
                    urlsplit(action).query or not field or len(field) > 40 or
                    not all(c.isalnum() or c in "_-" for c in field)):
                continue
            url = clean_url(action + "?" + urlencode({field: term}))
            if url and url not in state["pages"]:
                yield url, source


def merge_peer_hosts(state, peer):
    """Share only verified discovery host names, never peer work identities."""
    if not isinstance(peer, dict) or peer.get("version") != VERSION:
        return
    if peer.get("model") not in MODELS or peer["model"] == state["model"]:
        return
    for sources in peer.get("verified", {}).values():
        for url in sources:
            canonical = clean_url(url)
            if canonical:
                host = urlsplit(canonical).hostname
                if host not in state["hosts"]:
                    state["hosts"].append(host)


def query_jobs(db, state, works, engines):
    """Breadth-first across every work and spelling; engine order interleaves.

    Completed query identities are independent of list position, so learning
    new names cannot restart the old search or strand earlier pending jobs.
    """
    model = state["model"]
    per_work = [queries(db, model, w.split(":", 1)[1], cap=None) for w in works]
    site_terms = ['site:' + host + ' "' + n["name"].replace('"', " ") + '"'
                  for host in sorted(set(state["hosts"]))
                  for n in db["model_names"].get(model, [])]
    seen = set()
    for i in range(max([len(site_terms)] + [len(q) for q in per_work])):
        terms = ([site_terms[i]] if i < len(site_terms) else [])
        terms.extend(q[i] for q in per_work if i < len(q))
        for term in terms:
            for engine, (endpoint, param) in engines.items():
                qid = sha256((engine + "\0" + term).encode()).hexdigest()[:32]
                if qid not in seen:
                    seen.add(qid)
                    yield qid, engine, endpoint + "?" + urlencode({param: term})


def learn_from_state(db, state, works):
    for work, sources in state["verified"].items():
        if work not in works:
            continue
        for url, title in sources.items():
            if clean_url(url) and 3 <= len(title) <= 220:
                observe(db, state["model"], work.split(":", 1)[1], title,
                        url, PROOF, confirmed=True)


def build_report(db, state, works, stats):
    rows = []
    model = state["model"]
    for work in works:
        sources = state["verified"].get(work, {})
        urls = sorted(sources)
        if not urls:
            continue
        # Downstream collector accepts up to 8 per work. Rotate rather than
        # permanently dropping the lexically ninth source. All evidence stays
        # in the durable frontier for later batches.
        start = ((state["run"] - 1) * 8) % len(urls)
        selected = (urls[start:] + urls[:start])[:8]
        album = work.split(":", 1)[1]
        rows.append({"id": album, "title": db["works"][work][0]["name"],
                     "urls": selected,
                     "observations": [{"model": model, "album_id": album,
                       "source": url, "name": sources[url], "proof": PROOF}
                       for url in selected]})
    page_counts = Counter(x["status"] for x in state["pages"].values())
    native_counts = Counter(x["status"] for x in state["pages"].values()
                            if x.get("origin", "").startswith("native:"))
    query_counts = Counter(x["status"] for x in state["queries"].values())
    return {"schema_version": 1, "model": model,
            "targets": [{"id": r["id"], "title": r["title"], "urls": r["urls"]}
                        for r in rows],
            "search_results": rows, "new_site_hosts": sorted(set(state["hosts"])),
            "frontier": {"run": state["run"], "pages": dict(page_counts),
                         "queries": dict(query_counts),
                         "native_forms": len(state.get("native_forms", {})),
                         "native_searches": dict(native_counts),
                         "verified_sources": sum(len(v) for v in state["verified"].values()),
                         "operations_this_run": dict(stats),
                         "complete": False},
            "research_only_not_yet_saved": True, "physical_originals_stored": 0,
            "gallery_visible_added": 0}


def run_frontier(db, model, state, *, registry, reverse, session,
                 checkpoint, report_path, max_ops=96, seconds=420,
                 fetch=load_html, hits=hits_from_html, engines=None, pause=.5, peer=None):
    engines = ENGINES if engines is None else engines
    works = [w for w in db["works"] if w.startswith(model + ":")]
    state["run"] += 1
    learn_from_state(db, state, works)
    merge_peer_hosts(state, peer)
    for row in registry.get("sources", []):
        if row.get("model") == model:
            enqueue(state, row.get("url"), "registered:" + str(row.get("id")),
                    catalogue=row.get("mode") != "single")
    seed_reverse(state, reverse, works)
    for work in works:
        for item in db["works"][work]:
            enqueue(state, item.get("source"), "name-ledger:" + work)
    stats = Counter()
    start = time.monotonic()

    def persist():
        atomic_json(checkpoint, state)
        atomic_json(report_path, build_report(db, state, works, stats))

    persist()
    jobs = iter(query_jobs(db, state, works, engines))
    native = iter(native_jobs(db, state, works))
    for i in range(max_ops):
        if time.monotonic() - start >= seconds:
            break
        page = next((url for url, row in state["pages"].items()
                     if eligible(row, state["run"])), None)
        # Alternate external search, queued catalogue pages and native search.
        # Native jobs have ordinary page state, including retry and resume.
        if i % 3 == 2 or page is None:
            candidate = next(native, None)
            if candidate is not None:
                url, origin = candidate
                if enqueue(state, url, "native:" + origin, catalogue=True):
                    page = url
                    stats["native_search_jobs"] += 1
        job = None
        if i % 3 == 0 or page is None:
            job = next((j for j in jobs if eligible(state["queries"].get(j[0]),
                                                   state["run"])), None)
        if job is None and page is None:
            break
        if job is not None:
            qid, engine, url = job
            row = state["queries"].setdefault(qid, {"attempts": 0})
            html, status = fetch(session, url, timeout=8)
            found = list(hits(html, engine)) if html is not None else []
            outcome(row, "no_hits" if status == "ok" and not found else status, state["run"])
            stats["search_requests"] += 1
            if not found:
                stats["search_without_parsed_hits"] += 1
            if html is not None:
                for hit in found:
                    if enqueue(state, hit.get("url"), "search:" + qid):
                        stats["new_page_jobs"] += 1
        else:
            row = state["pages"][page]
            html, status = fetch(session, page, timeout=8)
            outcome(row, status, state["run"])
            stats["page_requests"] += 1
            if html is not None:
                # Forms are discovered only on registered/known catalogue
                # origins, not arbitrary unverified search-hit pages.
                if row.get("catalogue") or urlsplit(page).hostname in state["hosts"]:
                    added = register_search_forms(state, html, page)
                    if added:
                        stats["new_native_forms"] += added
                        native = iter(native_jobs(db, state, works))
                heading, context = source_headings(html)
                matched = [w for w in works if page_matches(w, heading, context)]
                # Never promote a listing or ambiguous model/edition as a
                # verified photo source. Use the collector's stricter identity
                # check before learning a name or handing off a source page.
                if len(matched) == 1:
                    w = matched[0]
                    album = w.split(":", 1)[1]
                    ok, _ = verify_identity(html, {"id": album,
                        "title": db["works"][w][0]["name"]}, model, discovered=True)
                    if ok:
                        soup = BeautifulSoup(html, "html.parser")
                        # Learn one actual edition label, not the concatenation
                        # of the page title, repeated H1 and unrelated H2s.
                        labels = [n.get_text(" ", strip=True) for n in soup.select("article h1,main h1,h1")]
                        labels += [n.get("content", "") for n in soup.select('meta[property="og:title"]')]
                        if soup.title:
                            labels.append(soup.title.get_text(" ", strip=True))
                        title = next((v for v in labels if 3 <= len(v) <= 220 and
                                      page_matches(w, v, context)), db["works"][w][0]["name"][:220])
                        state["verified"].setdefault(w, {})[page] = title
                        if 3 <= len(title) <= 220:
                            observe(db, model, album, title, page, PROOF, True)
                        host = urlsplit(page).hostname
                        if host not in state["hosts"]:
                            state["hosts"].append(host)
                        stats["verified_pages"] += 1
                        # Newly learned names/hosts become search inputs now.
                        jobs = iter(query_jobs(db, state, works, engines))
                        native = iter(native_jobs(db, state, works))
                for link, catalogue in observed_links(
                        html, page, model, works, row.get("catalogue", False) or
                        bool(MODELS[model].search(heading) and not matched)):
                    if enqueue(state, link, page, catalogue=catalogue):
                        stats["new_page_jobs"] += 1
        persist()
        if pause:
            time.sleep(pause)
    persist()
    return build_report(db, state, works, stats)
