#!/usr/bin/env python3
"""Network-free integration regression of the adaptive discovery cycle."""
from collections import Counter
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from source_alias_search import IDENTITIES
from source_frontier import read_state, run_frontier, query_jobs, clean_url, outcome, eligible, merge_peer_hosts, observed_search_forms, register_search_forms, native_jobs, observed_links, enqueue
from verified_source_bridge import eligible_source_pages

MODEL = "mimmi"
WORK = "mimmi:fixture-winter-portrait"
ROOT = "https://catalogue.example.org/portraits/"
NEXT = "https://catalogue.example.org/portraits/?page=2"
DETAIL = "https://catalogue.example.org/portrait/winter"
WRONG = "https://catalogue.example.org/portrait/other"
REVERSE = "https://second.example.org/portrait/winter"
ENGINES = {"fixture": ("https://search.example.org/search", "q")}
IDENTITIES[WORK] = ("winter", "portrait")


def new_db():
    return {"model_names": {MODEL: [{"name": "Mimmi"}, {"name": "밈미"}]},
            "works": {WORK: [{"name": "Winter Portrait", "proof": "catalogue"}]}}


def test_native_catalogue_search():
    from urllib.parse import parse_qs
    root = "https://museum.example.org/catalogue/"
    action = "https://museum.example.org/search"
    listing = (
        '<form method="get" action="/search"><input type="search" name="q"></form>'
        '<form action="/login"><input name="q"><input type="password" name="pw"></form>'
        '<form method="post" action="/search"><input type="search" name="q"></form>'
        '<form action="https://unrelated.example.org/search"><input type="search" name="q"></form>'
        '<form action="/search"><input type="hidden" name="token" value="secret">'
        '<input type="search" name="q"></form>'
        '<form action="/search"><input type="search" name="q">'
        '<button formaction="/account">Go</button></form>')
    assert list(observed_search_forms(listing, root)) == [(action, "q")]
    db = new_db()
    with tempfile.TemporaryDirectory() as tmp:
        checkpoint, report_file = Path(tmp)/"state.json", Path(tmp)/"report.json"
        state = read_state(checkpoint, MODEL)
        assert register_search_forms(state, listing, root) == 1
        assert register_search_forms(state, listing, root) == 0
        targets = list(native_jobs(db, state, [WORK]))
        assert any(parse_qs(urlsplit(u).query)["q"] == ["Winter Portrait"] for u, _ in targets)
        assert any(parse_qs(urlsplit(u).query)["q"] == ["밈미"] for u, _ in targets)
        assert all(urlsplit(u).hostname == "museum.example.org" for u, _ in targets)

        calls = Counter()
        def fetch(_session, url, timeout=8):
            calls[url] += 1
            if url == root:
                return listing, "ok"
            if url.startswith(action + "?"):
                return '<main><p>Catalogue results</p></main>', "ok"
            raise AssertionError("Unexpected request: " + url)

        registry = {"sources": [{"model": MODEL, "id": "museum",
                                 "url": root, "mode": "portfolio"}]}
        # Disable external search in this fixture to isolate the real native
        # search execution path. Every completed URL must survive restart.
        state = read_state(checkpoint, MODEL)
        report = run_frontier(db, MODEL, state, registry=registry, reverse={},
            session=object(), checkpoint=checkpoint, report_path=report_file,
            max_ops=2, fetch=fetch, engines={}, pause=0)
        assert report["frontier"]["native_forms"] == 1
        assert report["frontier"]["native_searches"].get("done") == 1
        first = set(calls)
        state = read_state(checkpoint, MODEL)
        report = run_frontier(new_db(), MODEL, state, registry=registry, reverse={},
            session=object(), checkpoint=checkpoint, report_path=report_file,
            max_ops=20, fetch=fetch, engines={}, pause=0)
        assert all(calls[u] == 1 for u in first)
        assert report["frontier"]["native_searches"]["done"] == len(targets)
        assert not any("/login" in u or "token=" in u for u in calls)
        assert report["physical_originals_stored"] == 0
    print("NATIVE_CATALOGUE_GET_SEARCH_RESUME_PASS")


def test_catalogue_pagination_promotion():
    html = (
        '<head><link rel="next" href="?page=2">'
        '<link rel="canonical" href="/other">'
        '<link rel="next" href="https://outside.example.org/next">'
        '<link rel="next" href="https://catalogue.example.org:444/next">'
        '<link rel="next" href="/login"></head>'
        '<main><a href="?page=2" rel="next">Next</a>'
        '<a href="/account">Mimmi account</a></main>')
    assert set(observed_links(html, ROOT, MODEL, [WORK], True)) == {(NEXT, True)}
    assert list(observed_links(html, ROOT, MODEL, [WORK], False)) == []
    state = read_state(None, MODEL)
    assert enqueue(state, ROOT, "search")
    outcome(state["pages"][ROOT], "ok", 1)
    assert enqueue(state, ROOT, "registered", catalogue=True)
    assert state["pages"][ROOT]["status"] == "pending"
    assert state["pages"][ROOT]["catalogue"] is True
    outcome(state["pages"][ROOT], "ok", 2)
    assert not enqueue(state, ROOT, "registered", catalogue=True)
    assert state["pages"][ROOT]["status"] == "done"
    assert enqueue(state, NEXT, "search")
    outcome(state["pages"][NEXT], "http_403", 2)
    assert not enqueue(state, NEXT, "registered", catalogue=True)
    assert state["pages"][NEXT]["status"] == "blocked"
    print("CATALOGUE_HEAD_PAGINATION_AND_PROMOTION_PASS")


def run():
    assert clean_url(ROOT + "#section") == ROOT
    assert clean_url("http://catalogue.example.org/") is None
    assert clean_url("https://127.0.0.1/") is None
    row = {"attempts": 0}
    outcome(row, "http_503", 1)
    assert row["status"] == "retry" and not eligible(row, 2) and eligible(row, 3)
    outcome(row, "http_403", 3)
    assert row["status"] == "blocked" and not eligible(row, 100)
    outcome(row, "no_hits", 4)
    assert row["status"] == "empty"
    calls = Counter()
    def fetch(_session, url, timeout=8):
        calls[url] += 1
        if urlsplit(url).hostname == "search.example.org":
            return "<html>results</html>", "ok"
        if url == ROOT:
            return ('<head><link rel="next" href="?page=2"></head>'
                    '<main><h1>Portrait catalogue</h1>'
                    '<a href="/login">Sign in</a></main>', "ok")
        if url == NEXT:
            return ('<main><a href="/portrait/winter">Mimmi Winter Portrait</a>'
                    '<a href="/portrait/other">Mimmi other portrait</a>'
                    '<a href="/portraits/">Mimmi catalogue</a>'
                    '<a href="https://unrelated.example.org/">Mimmi</a></main>', "ok")
        if url in (DETAIL, REVERSE):
            return ('<title>Mimmi Winter Portrait Studio Edition</title>'
                    '<article><h1>Mimmi Winter Portrait Studio Edition</h1>'
                    '<p>Mimmi portrait series</p></article>', "ok")
        if url == WRONG:
            return ("<title>Other portrait</title><article>Not this work</article>", "ok")
        raise AssertionError("unexpected request " + url)

    def hits(_html, _engine):
        return [{"url": DETAIL + "#first"}, {"url": DETAIL + "#duplicate"}]

    registry = {"sources": [{"model": MODEL, "id": "fixture",
                             "url": ROOT, "mode": "portfolio"}]}
    reverse = {"research_only": True, "results": [{"model": MODEL,
        "album_id": "fixture-winter-portrait", "candidate_pages": [
            {"url": REVERSE, "label": "Winter Portrait"},
            {"url": "https://irrelevant.example.org/", "label": "unrelated"}]}]}
    with tempfile.TemporaryDirectory() as tmp:
        checkpoint, report_file = Path(tmp)/"state.json", Path(tmp)/"report.json"
        db = new_db()
        state = read_state(checkpoint, MODEL)
        run_frontier(db, MODEL, state, registry=registry, reverse=reverse,
            session=object(), checkpoint=checkpoint, report_path=report_file,
            max_ops=2, fetch=fetch, hits=hits, engines=ENGINES, pause=0)
        state = read_state(checkpoint, MODEL)
        assert state["pages"][ROOT]["status"] == "done"
        assert state["pages"][NEXT]["status"] == "pending"
        first_query = next(iter(state["queries"]))
        assert state["queries"][first_query]["status"] == "done"
        old_requests = set(calls)
        db = new_db()  # actual process restart, not same in-memory ledger
        report = run_frontier(db, MODEL, state, registry=registry, reverse=reverse,
            session=object(), checkpoint=checkpoint, report_path=report_file,
            max_ops=60, fetch=fetch, hits=hits, engines=ENGINES, pause=0)
        state = read_state(checkpoint, MODEL)
        assert state["pages"][NEXT]["status"] == "done"
        assert state["pages"][DETAIL]["status"] == "done"
        assert state["pages"][REVERSE]["status"] == "done"
        assert set(state["verified"][WORK]) == {DETAIL, REVERSE}, state["verified"]
        assert calls[ROOT] == calls[NEXT] == calls[DETAIL] == calls[REVERSE] == 1
        assert all(calls[u] == 1 for u in old_requests)
        assert not any("unrelated.example.org" in u or "/login" in u for u in calls)
        assert "second.example.org" in state["hosts"]
        assert any("Studio Edition" in row["name"] for row in db["works"][WORK])
        assert any("site%3Asecond.example.org" in u for _, _, u in query_jobs(
                   db, state, [WORK], ENGINES))
        accepted = eligible_source_pages(report, MODEL, lambda u, m: True)
        assert accepted["fixture-winter-portrait"] == {DETAIL, REVERSE}
        assert report["physical_originals_stored"] == 0
        assert report["frontier"]["complete"] is False
        peer = {"version": 1, "model": "yui", "verified": {"yui:fixture": {
            "https://peer.example.org/portrait": "Public catalogue"}}}
        merge_peer_hosts(state, peer)
        assert "peer.example.org" in state["hosts"]
        assert not any(w.startswith("yui:") for w in state["verified"])
        # Corrupt/cross-model checkpoint must fail rather than reset silently.
        try:
            read_state(checkpoint, "yui")
        except ValueError:
            pass
        else:
            raise AssertionError("cross-model resume accepted")
    print("ADAPTIVE_FRONTIER_RESTART_LINK_EXPANSION_ALIAS_AND_BRIDGE_PASS")


if __name__ == "__main__":
    test_native_catalogue_search()
    test_catalogue_pagination_promotion()
    run()
