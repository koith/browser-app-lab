#!/usr/bin/env python3
"""S18: exhaustive queue of independently recorded first-party public SHA seeds.
Research only. No gateway/private/owner ZIP URLs, mirror visits, or file writes.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import argparse
import json
import re
import requests
from official_sample_recovery import _publisher_page, _publisher_photo
from reverse_image_discovery import yandex_query

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"^[0-9a-f]{64}$")


def official_queue(model, owner, official, public, excluded):
    # Yui exclusion manifest uses its historic full label, not the short ID.
    exclusion_models = {"mimmi":{"mimmi"}, "yui":{"yui", "심유이 / 심혜성 / Yui (Korean SWEETBOX / MilkyBomb / Yo-U model)"}}
    if owner.get("model") != model or excluded.get("model") not in exclusion_models[model]:
        raise ValueError("WRONG_MODEL_INVENTORY")
    hidden_sha = set(excluded.get("excluded_image_sha256", []))
    hidden_albums = set(excluded.get("excluded_album_ids", []))
    hidden_sources = set(excluded.get("excluded_source_urls", []))
    owned = {p["sha256"] for a in owner.get("albums", []) if a["id"] not in hidden_albums
             for p in a.get("images", []) if SHA.fullmatch(str(p.get("sha256", "")))
             and type(p.get("bytes")) is int and p["bytes"] > 1024} - hidden_sha
    rows = {}
    def add(a, p, url, origin):
        sha = p.get("sha256")
        if (sha in owned and a["id"] not in hidden_albums
                and origin not in hidden_sources and url not in hidden_sources
                and _publisher_page(origin) and _publisher_photo(url)):
            rows.setdefault(sha, {"model":model, "album_id":a["id"], "sha256":sha,
                                  "source":origin, "public_image_url":url})
    if official.get("model", {}).get("id") == model:
        for a in official.get("albums", []):
            if a.get("model") != model or a.get("publisher") != "DJAWA":
                continue
            for p in a.get("samples", []):
                if p.get("hosting") == "official_publisher":
                    add(a, p, p.get("url"), a.get("source"))
    # Static records with direct first-party provenance also need a SHA match
    # to the existing owner index, not just an arbitrary public gallery URL.
    for a in public.get("albums", []):
        if not _publisher_page(a.get("source")):
            continue
        for p in a.get("images", []):
            if p.get("origin_page") == a.get("source"):
                add(a, p, p.get("source_url"), p.get("origin_page"))
    return sorted(rows.values(), key=lambda r:(r["album_id"],r["sha256"]))


def scan(queue, session, attempted=(), budget=512):
    if type(budget) is not int or not 1 <= budget <= 512:
        raise ValueError("INVALID_BUDGET")
    seen = set(attempted)
    selected = [r for r in queue if r["sha256"] not in seen][:budget]
    statuses, candidates, queried = Counter(), set(), []
    for row in selected:
        if not _publisher_photo(row["public_image_url"]) or not _publisher_page(row["source"]):
            raise ValueError("NON_OFFICIAL_SEED")
        result = yandex_query(session, row["public_image_url"])
        status = result["status"]
        queried.append(row["sha256"])
        qualified = set()
        for link in result.get("links", []):
            # Original publisher work pages only; no mirror navigation.
            if _publisher_page(link.get("url")):
                qualified.add(link["url"])
        candidates.update(qualified)
        if status == "leads_found" and not qualified:
            status = "no_readable_public_matches"
        statuses[status] += 1
        if status in {"http_401","http_403","http_429","captcha_not_bypassed"}:
            break
    return {"eligible_sha":len(queue), "search_queries":len(queried),
            "visited_pages":0, "candidate_pages":len(candidates), "new_sha":0,
            "gallery_displayed":0, "statuses":dict(statuses),
            "attempted":sorted(seen | set(queried)), "candidates":sorted(candidates),
            "remaining":len({r["sha256"] for r in queue} - seen - set(queried))}


def test_s18_exhaustive_official_reverse():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from urllib.parse import urlsplit, parse_qs
    base = "https://djawaphoto.com"
    origin = base + "/portfolio/fixture/"
    photos = [{"sha256":f"{i:064x}", "bytes":2048, "hosting":"official_publisher",
               "url":base + f"/wp-content/uploads/2026/11/fixture-{i}.jpg"} for i in range(14)]
    mirror_only = {**photos[1], "sha256":f"{100:064x}", "url":"https://mirror.example.com/photo.jpg"}
    owner = {"model":"mimmi","albums":[{"id":"fixture","images":photos+[mirror_only]}]}
    official = {"model":{"id":"mimmi"},"albums":[{"id":"fixture","model":"mimmi",
                  "publisher":"DJAWA","source":origin,"samples":photos+[photos[0],mirror_only]}]}
    excluded = {"model":"mimmi","excluded_image_sha256":[photos[13]["sha256"]]}
    queue = official_queue("mimmi",owner,official,{},excluded)
    assert len(queue) == 13
    assert official_queue("yui", {"model":"yui","albums":[]}, {}, {}, {"model":"심유이 / 심혜성 / Yui (Korean SWEETBOX / MilkyBomb / Yo-U model)"}) == []
    received = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append(parse_qs(urlsplit(self.path).query)["url"][0])
            body = (f'<a href="{origin}">Official fixture</a>'
                    '<a href="https://mirror.example.com/paid">Mirror</a>').encode()
            self.send_response(200)
            self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self,*_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread = Thread(target=server.serve_forever,daemon=True)
    thread.start()
    class LoopbackSession(requests.Session):
        def get(self,url,**kw):
            assert url == "https://yandex.com/images/search"
            return super().get(f"http://127.0.0.1:{server.server_port}/search",**kw)
    try:
        with LoopbackSession() as session:
            a = scan(queue,session,budget=8)
            b = scan(queue,session,attempted=a["attempted"],budget=8)
        assert (a["search_queries"],b["search_queries"],b["remaining"]) == (8,5,0)
        assert len(set(received)) == len(received) == 13
        assert a["candidates"] == b["candidates"] == [origin]
        assert all(_publisher_photo(u) for u in received)
        print("S18_FIXTURE",json.dumps({"test":"test_s18_exhaustive_official_reverse",
               "eligible":13,"queried":13,"remaining":0,"mirror_candidates":0}),flush=True)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def read(path, default=None):
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args = parser.parse_args()
    test_s18_exhaustive_official_reverse()
    if not args.live:
        return
    # One bounded diagnostic on independently recorded public sources; no
    # retry/bypass of an access failure and no archive writes.
    with requests.Session() as session:
        for model in ("mimmi","yui"):
            base = ROOT / (model+"-gallery")
            queue = official_queue(model,read(base/"owner-index.json"),
                     read(base/"official-previews.json",{}),
                     read(base/"stored-albums.json"), read(base/"identity-exclusions.json"))
            result = scan(queue,session,budget=1)
            print("S18_LIVE",json.dumps({"model":model,**{k:v for k,v in result.items()
                  if k not in {"attempted","candidates"}}}),flush=True)
            if any(k in result["statuses"] for k in ("http_401","http_403","http_429","captcha_not_bypassed")):
                print("S18_ACCESS_UNAVAILABLE",flush=True)
                break


if __name__ == "__main__":
    main()
