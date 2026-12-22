import json
import pytest
from classical_senses import acquisition

def test_supported_file_types_include_periodical_text_and_page_images():
    assert acquisition.supported_file("issue-1902.pdf")
    assert acquisition.supported_file("volume.djvu")
    assert acquisition.supported_file("issue_djvu.txt")
    assert acquisition.supported_file("scan.jp2.zip")
    assert acquisition.supported_file("plate.tiff")
    assert not acquisition.supported_file("payload.exe")
    assert not acquisition.supported_file("item.torrent")

def test_file_kind_distinguishes_ocr_inputs_and_text_sidecars():
    assert acquisition.file_kind("scan.pdf") == "ocr_input"
    assert acquisition.file_kind("page.jp2") == "image_or_page_scan"
    assert acquisition.file_kind("book_djvu.txt") == "text_or_structural_sidecar"

def test_search_results_normalize_periodical_and_rights_metadata(monkeypatch):
    monkeypatch.setattr(acquisition, "_json_request", lambda *a, **k: {"response":{"numFound":1,"docs":[{"identifier":"sample-magazine","title":"The Monthly Review","creator":"Various","date":"1901","publisher":"Example Press","volume":"4","issue":"2","mediatype":"texts","licenseurl":"https://example.org/license","collection":["magazine_rack"]}]}})
    record=acquisition.discover("title:monthly","texts",10,1)["results"][0]
    assert record["identifier"]=="sample-magazine" and record["volume"]=="4" and record["issue"]=="2"
    assert record["rights_status"]=="UNVERIFIED"

def test_discovery_rejects_invalid_media_and_empty_query():
    with pytest.raises(ValueError): acquisition.discover("", "texts")
    with pytest.raises(ValueError): acquisition.discover("flowers", "audio")

def test_list_downloadable_files_filters_private_and_unsupported():
    metadata={"files":[{"name":"book.pdf","size":"100","source":"original"},{"name":"book.exe","size":"100","source":"original"},{"name":"private.tif","size":"100","source":"original","private":"true"},{"name":"scan.jp2.zip","size":"200","source":"derivative"},{"name":"book_djvu.txt","size":"50","source":"derivative"}]}
    assert [x["name"] for x in acquisition.list_downloadable_files(metadata)] == ["book.pdf","book_djvu.txt","scan.jp2.zip"]

def test_safe_name_rejects_empty_and_removes_path_components():
    assert acquisition._safe_name("../../unsafe name.pdf") == "unsafe name.pdf"
    with pytest.raises(ValueError): acquisition._safe_name("../..")

def test_download_record_records_checksums_and_unverified_rights(monkeypatch,tmp_path):
    monkeypatch.setattr(acquisition,"get_item_metadata",lambda identifier:{"metadata":{"title":"Example book","date":"1890"},"files":[{"name":"book.pdf","size":"4","source":"original"}]})
    monkeypatch.setattr(acquisition,"_download",lambda url,destination,max_bytes:(destination.write_bytes(b"data") and "3a6eb0790f39ac87c94f3856b2dd2c5d110e6811602261a9a923d3bb23adc8b7",4))
    result=acquisition.download_record({"identifier":"example"},tmp_path)
    assert result["download_status"]=="DOWNLOADED" and result["rights_status"]=="UNVERIFIED"
    assert result["redistribution_eligible"] is False

def test_discover_all_deduplicates_items(monkeypatch):
    monkeypatch.setattr(acquisition,"discover",lambda query,media_type,rows,page:{"results":[{"identifier":"same","media_type":media_type},{"identifier":"unique-"+media_type,"media_type":media_type}]})
    result=acquisition.discover_all("test","all",10)
    assert [x["identifier"] for x in result["results"]] == ["same","unique-texts","unique-image"]

def test_text_sidecar_ingestion_preserves_source_and_emits_review_labels(tmp_path):
    from classical_senses.corpus_cli import _ingest_text_sidecars
    item = tmp_path / "archive-item"
    item.mkdir()
    (item / "download_manifest.json").write_text(json.dumps({
        "identifier": "archive-item", "title": "Historical Cookery",
        "creator": "A. Author", "provider": "internet_archive",
        "source_uri": "https://archive.org/details/archive-item"
    }), encoding="utf-8")
    original = "CHAPTER I. Of Herbs\nThe odour and flavour of the herbs."
    (item / "book_djvu.txt").write_text(original, encoding="utf-8")
    output = tmp_path / "ingested"
    result = _ingest_text_sidecars(tmp_path, output)
    assert len(result) == 1
    payload = json.loads((output / "archive-item" / "book_djvu.ingest.json").read_text(encoding="utf-8"))
    assert payload["text"] == original
    assert payload["book"]["rights_status"] == "UNVERIFIED"
    assert payload["classifications"]
    assert all(x["review_status"] == "REVIEW_REQUIRED" for x in payload["classifications"])
