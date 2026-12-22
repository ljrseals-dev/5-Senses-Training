import json,pytest
from global_catalog.store import Catalog,canonicalize_url,normalize_record
from global_catalog.adapters import read_jsonl
def test_normalization_separates_rights_and_training():
 x=normalize_record({"provider":"bluesky","post_id":"at://did/post/1","url":"https://Bsky.app/profile/a/post/1?x=1#f"})
 assert x["domain"]=="bsky.app" and x["record_type"]=="social_post"
 assert x["rights_status"]=="UNVERIFIED" and x["training_status"]=="NOT_REVIEWED" and x["download_status"]=="NOT_REQUESTED"
def test_url_canonicalization():assert canonicalize_url("HTTPS://Example.COM/a#b")=="https://example.com/a"
def test_catalog_observations_assets_and_validation(tmp_path):
 d=Catalog(tmp_path/"catalog.sqlite");r={"provider":"common_crawl","canonical_id":"cc:1","url":"https://example.org/a","title":"Page","assets":[{"url":"https://example.org/a.pdf","size_bytes":42}]};k=d.upsert(r);d.upsert(r)
 assert d.record(k)["title"]=="Page" and d.db.execute("SELECT COUNT(*) FROM observations").fetchone()[0]==2
 assert d.db.execute("SELECT COUNT(*) FROM assets").fetchone()[0]==1 and d.stats()["domains"]==1
 with pytest.raises(ValueError):d.upsert({**r,"rights_status":"CLEARED"})
 d.close()
def test_jsonl_rejects_non_object(tmp_path):
 p=tmp_path/"bad.jsonl";p.write_text("[]\\n",encoding="utf-8")
 with pytest.raises(ValueError):list(read_jsonl(p))
def test_jsonl_export_roundtrip(tmp_path):
 d=Catalog(tmp_path/"catalog.sqlite");d.upsert({"provider":"mastodon","canonical_id":"m:1","url":"https://social.example/@a/1"});out=tmp_path/"out.jsonl"
 assert d.export_jsonl(out)==1;x=json.loads(out.read_text());assert x["canonical_id"]=="m:1" and x["rights_status"]=="UNVERIFIED";d.close()
