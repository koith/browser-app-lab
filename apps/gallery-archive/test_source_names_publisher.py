#!/usr/bin/env python3
"""Offline source-name accumulation and publisher target regression."""
import hashlib
import json
import tempfile
from pathlib import Path
from source_name_ledger import LEDGER,observe,ingest_discovery,queries,key,forms,model_forms
from publisher_completion import TARGETS,evaluate

def main():
    db=json.loads(LEDGER.read_text(encoding="utf-8"))
    assert len(db["works"])>=8
    all_queries=queries(db,"mimmi","djawa-pop-kitty-party")
    assert any("Ceyatic" in q for q in all_queries)
    assert any("밈미" in q for q in all_queries)
    assert any("沈慧圣" in q for q in queries(db,"yui","yui-meow-public-samples"))
    assert not queries(db,"yui","unknown-work")
    # Synthetic multilingual photo-catalogue names exercise exact, partial
    # and unquoted queries without external requests or image acquisition.
    sample={"model_names":{"demo":[{"name":n} for n in
        ("Alex Kim","김알렉스","アレックス","阿历克斯","alex_studio")]},
        "works":{"demo:book":[{"name":"ArtGravia Vol. 663 Blue Winter Portrait"},
                              {"name":"Winter Studio Edition"},
                              {"name":"冬のポートレート"}]}}
    small=queries(sample,"demo","book",cap=8)
    assert len(small)==8 and len(set(small))==8
    for alias in ("Alex Kim","김알렉스","アレックス","阿历克斯","alex_studio"):
        assert any('"'+alias+'"' in q for q in small),small
    for title in ("ArtGravia Vol. 663 Blue Winter Portrait","Winter Studio Edition","冬のポートレート"):
        assert any('"'+title+'"' in q for q in small),small
    full=queries(sample,"demo","book",cap=72)
    assert any('ArtGravia 663' in q for q in full),full
    assert any('Blue Winter' in q for q in full),full
    assert any('"AlexKim"' in q for q in full),full
    assert any('"Alex"' in q for q in full),full
    assert 'alex studio' in model_forms('alex_studio')
    assert 'ArtGravia 663' in forms('ArtGravia Vol. 663 Blue Winter Portrait')
    assert queries(sample,"demo","book",cap=0)==[]
    assert not any(q.count('"') not in (2,4) for q in full)
    # Owner-catalogue entries are allowed to have no previously observed URL.
    sample["works"]["demo:book"][0]["proof"]="owner_catalog_work_title"
    assert observe(sample,"demo","book","ArtGravia Vol. 663 Blue Winter Portrait",
        "https://example.org/book","verified",True)=="existing"
    assert sample["works"]["demo:book"][0]["source"]=="https://example.org/book"
    assert sample["works"]["demo:book"][0]["proof"]=="verified"

    n=len(db["works"]["mimmi:djawa-pop-kitty-party"])
    assert observe(db,"mimmi","djawa-pop-kitty-party","Mimmi Kitty Party",
                   "https://example.org/album/1","unverified",False)=="pending"
    assert len(db["works"]["mimmi:djawa-pop-kitty-party"])==n
    assert observe(db,"mimmi","djawa-pop-kitty-party","Mimmi Kitty Party",
                   "https://example.org/album/1","sha_overlap",True)=="added"
    assert observe(db,"mimmi","djawa-pop-kitty-party","mimmi  kitty party",
                   "https://other.example.org/","sha_overlap",True)=="existing"
    assert key("Ｐｏｐ Kitty Party")==key("Pop Kitty Party")
    reports={"leads":[{"model":"mimmi","title":"DJAWA Pop Kitty Party",
        "exact_stored_title_matches":[{"id":"djawa-pop-kitty-party"}],
        "sources":[{"url":"https://example.org/title","tier":"catalogue"}]},
        {"model":"yui","title":"Yui","exact_stored_title_matches":[{"id":"one"},{"id":"two"}],
        "sources":[{"url":"https://example.org/suspect"}]}]}
    result=ingest_discovery(db,reports)
    assert result["added"]==1 and result["skipped_ambiguous"]==1,result
    specifications=json.loads(TARGETS.read_text(encoding="utf-8"))["works"]
    assert {x["album_id"]:x["declared_photo_count"] for x in specifications}=={
        "djawa-pop-kitty-party":123,"djawa-nikke-yuni":213,
        "djawa-janus-scary-lantern-night":88}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        home=root/"apps/mimmi-gallery"
        photo=home/"stored-albums/work/1.jpg"
        photo.parent.mkdir(parents=True)
        raw=b"test physical bytes"
        photo.write_bytes(raw)
        digest=hashlib.sha256(raw).hexdigest()
        row={"sha256":digest,"url":"stored-albums/work/1.jpg","width":8640,
             "height":5760,"watermark_status":"verified_none"}
        (home/"stored-albums.json").write_text(json.dumps({"albums":[{"id":"work","images":[row]}]}))
        spec=dict(specifications[0],album_id="work",declared_photo_count=1)
        result=evaluate(root,spec)
        assert result["repo_sha_verified_photos"]==1
        assert result["checks"]["official_quantity_verified_with_real_unique_files"]
        assert not result["complete"] and result["checks"]["official_package_size_if_declared_verified"]
        assert result["package_size_evidence_status"]=="NOT_DECLARED_BY_PUBLISHER"
        photo.write_bytes(b"tampered")
        assert evaluate(root,spec)["repo_sha_verified_photos"]==0
    print("CUMULATIVE_SITE_ALIAS_AND_PUBLISHER_COMPLETION_TEST_PASS")

if __name__=="__main__":main()
