"""SQLite-backed global metadata registry; content acquisition is separate."""
from __future__ import annotations
import hashlib, json, sqlite3
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit, urlunsplit
SCHEMA_VERSION=1
DISCOVERY_STATES={"DISCOVERED","ACCESSIBLE","INACCESSIBLE","UNKNOWN"}
DOWNLOAD_STATES={"NOT_REQUESTED","PENDING","DOWNLOADED","BLOCKED","FAILED"}
RIGHTS_STATES={"UNVERIFIED","REVIEW_REQUIRED","LICENSED","RESTRICTED","PUBLIC_DOMAIN_VERIFIED","UNKNOWN"}
TRAINING_STATES={"NOT_REVIEWED","APPROVED","REJECTED","RESTRICTED"}
def _json(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def canonicalize_url(url):
 if not url:return None
 p=urlsplit(url.strip())
 if p.scheme.lower() not in {"http","https"} or not p.hostname:return url.strip()
 host=p.hostname.lower().encode("idna").decode("ascii")
 if p.port:host=f"{host}:{p.port}"
 return urlunsplit((p.scheme.lower(),host,p.path or "/",p.query,""))
def normalize_record(raw:dict[str,Any])->dict[str,Any]:
 source=str(raw.get("source_repository") or raw.get("provider") or raw.get("source") or "unknown")
 url=canonicalize_url(raw.get("url") or raw.get("source_uri") or raw.get("uri"))
 domain=raw.get("domain") or (urlsplit(url).hostname if url else None)
 rid=str(raw.get("resource_id") or raw.get("post_id") or raw.get("identifier") or raw.get("id") or "")
 identity=raw.get("canonical_id") or (source+":"+rid if rid else url) or hashlib.sha256(_json(raw).encode()).hexdigest()
 return {"canonical_id":str(identity),"source_repository":source,"platform":str(raw.get("platform") or raw.get("platform_name") or source),"record_type":str(raw.get("record_type") or ("social_post" if raw.get("post_id") else "resource")),"domain":str(domain).lower().rstrip(".") if domain else None,"url":url,"title":raw.get("title"),"description":raw.get("description"),"author":raw.get("author") or raw.get("creator"),"language":raw.get("language"),"content_type":raw.get("content_type") or raw.get("media_type") or raw.get("type"),"mime_type":raw.get("mime_type") or raw.get("mimetype"),"first_seen":raw.get("first_seen") or raw.get("discovered_at"),"last_seen":raw.get("last_seen") or raw.get("captured_at"),"published_at":raw.get("published_at") or raw.get("publication_date") or raw.get("created_at"),"file_size_bytes":int(raw["file_size_bytes"]) if str(raw.get("file_size_bytes"," ")).strip().isdigit() else None,"content_hash":raw.get("content_hash") or raw.get("sha256"),"discovery_status":raw.get("discovery_status","DISCOVERED"),"download_status":raw.get("download_status","NOT_REQUESTED"),"rights_status":raw.get("rights_status","UNVERIFIED"),"training_status":raw.get("training_status","NOT_REVIEWED"),"license":raw.get("license") or raw.get("license_url") or raw.get("license_id"),"provenance":raw.get("provenance") or {"source_record":raw},"metadata":raw.get("metadata") or {}}
class Catalog:
 def __init__(self,path):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.db=sqlite3.connect(str(self.path));self.db.row_factory=sqlite3.Row;self.db.execute("PRAGMA foreign_keys=ON")
  self.db.executescript("""
  CREATE TABLE IF NOT EXISTS catalog_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS records(canonical_id TEXT PRIMARY KEY,source_repository TEXT NOT NULL,platform TEXT NOT NULL,record_type TEXT NOT NULL,domain TEXT,url TEXT,title TEXT,description TEXT,author TEXT,language TEXT,content_type TEXT,mime_type TEXT,first_seen TEXT,last_seen TEXT,published_at TEXT,file_size_bytes INTEGER,content_hash TEXT,discovery_status TEXT NOT NULL,download_status TEXT NOT NULL,rights_status TEXT NOT NULL,training_status TEXT NOT NULL,license TEXT,provenance_json TEXT NOT NULL,metadata_json TEXT NOT NULL,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
  CREATE INDEX IF NOT EXISTS idx_records_domain ON records(domain);CREATE INDEX IF NOT EXISTS idx_records_platform ON records(platform);CREATE INDEX IF NOT EXISTS idx_records_type ON records(record_type);CREATE INDEX IF NOT EXISTS idx_records_rights ON records(rights_status,training_status);CREATE INDEX IF NOT EXISTS idx_records_hash ON records(content_hash);
  CREATE TABLE IF NOT EXISTS observations(observation_id INTEGER PRIMARY KEY,canonical_id TEXT NOT NULL REFERENCES records(canonical_id),observed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,source_repository TEXT NOT NULL,source_uri TEXT,payload_json TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS assets(asset_id INTEGER PRIMARY KEY,canonical_id TEXT NOT NULL REFERENCES records(canonical_id),asset_uri TEXT NOT NULL,filename TEXT,mime_type TEXT,size_bytes INTEGER,sha256 TEXT,acquisition_status TEXT NOT NULL DEFAULT 'NOT_REQUESTED',local_path TEXT,metadata_json TEXT NOT NULL DEFAULT '{}',UNIQUE(canonical_id,asset_uri));
  CREATE TABLE IF NOT EXISTS rights_evidence(evidence_id INTEGER PRIMARY KEY,canonical_id TEXT NOT NULL REFERENCES records(canonical_id),layer TEXT NOT NULL,status TEXT NOT NULL,evidence_uri TEXT,notes TEXT,reviewed_by TEXT,reviewed_at TEXT);
  """);self.db.execute("INSERT OR IGNORE INTO catalog_meta VALUES('schema_version',?)",(str(SCHEMA_VERSION),));self.db.commit()
 def close(self):self.db.close()
 def upsert(self,raw):
  x=normalize_record(raw)
  for field,allowed in (("discovery_status",DISCOVERY_STATES),("download_status",DOWNLOAD_STATES),("rights_status",RIGHTS_STATES),("training_status",TRAINING_STATES)):
   if x[field] not in allowed:raise ValueError("invalid "+field+": "+str(x[field]))
  fields=["canonical_id","source_repository","platform","record_type","domain","url","title","description","author","language","content_type","mime_type","first_seen","last_seen","published_at","file_size_bytes","content_hash","discovery_status","download_status","rights_status","training_status","license","provenance_json","metadata_json"]
  values=[x[k] for k in fields[:-2]]+[_json(x["provenance"]),_json(x["metadata"])]
  updates=",".join(k+"=excluded."+k for k in fields[1:])
  self.db.execute("INSERT INTO records("+",".join(fields)+") VALUES("+",".join("?" for _ in fields)+") ON CONFLICT(canonical_id) DO UPDATE SET "+updates+",updated_at=CURRENT_TIMESTAMP",values)
  self.db.execute("INSERT INTO observations(canonical_id,source_repository,source_uri,payload_json) VALUES(?,?,?,?)",(x["canonical_id"],x["source_repository"],x["url"],_json(raw)))
  for a in raw.get("assets",[]) if isinstance(raw.get("assets",[]),list) else []:
   if a.get("url"):self.db.execute("INSERT INTO assets(canonical_id,asset_uri,filename,mime_type,size_bytes,sha256,acquisition_status,metadata_json) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(canonical_id,asset_uri) DO UPDATE SET filename=excluded.filename,mime_type=excluded.mime_type,size_bytes=excluded.size_bytes,sha256=excluded.sha256,metadata_json=excluded.metadata_json",(x["canonical_id"],a["url"],a.get("filename"),a.get("mime_type"),a.get("size_bytes"),a.get("sha256"),a.get("acquisition_status","NOT_REQUESTED"),_json(a)))
  self.db.commit();return x["canonical_id"]
 def ingest(self,records):
  n=0
  for r in records:self.upsert(r);n+=1
  return n
 def stats(self):
  def grouped(c):return {r[0]:r[1] for r in self.db.execute("SELECT "+c+",COUNT(*) FROM records GROUP BY "+c+" ORDER BY COUNT(*) DESC")}
  return {"records":self.db.execute("SELECT COUNT(*) FROM records").fetchone()[0],"domains":self.db.execute("SELECT COUNT(DISTINCT domain) FROM records WHERE domain IS NOT NULL").fetchone()[0],"platforms":grouped("platform"),"record_types":grouped("record_type"),"discovery_status":grouped("discovery_status"),"download_status":grouped("download_status"),"rights_status":grouped("rights_status"),"training_status":grouped("training_status")}
 def export_jsonl(self,path):
  out=Path(path);out.parent.mkdir(parents=True,exist_ok=True);n=0
  with out.open("w",encoding="utf-8") as f:
   for row in self.db.execute("SELECT * FROM records ORDER BY canonical_id"):
    x=dict(row);x["provenance"]=json.loads(x.pop("provenance_json"));x["metadata"]=json.loads(x.pop("metadata_json"));f.write(_json(x)+"\n");n+=1
  return n
 def export_parquet(self,path):
  try:import pyarrow as pa;import pyarrow.parquet as pq
  except ImportError as exc:raise RuntimeError("Parquet export requires pyarrow") from exc
  rows=[dict(r) for r in self.db.execute("SELECT * FROM records ORDER BY canonical_id")];target=Path(path);target.parent.mkdir(parents=True,exist_ok=True);pq.write_table(pa.Table.from_pylist(rows),target,compression="zstd");return len(rows)
 def record(self,key):
  row=self.db.execute("SELECT * FROM records WHERE canonical_id=?",(key,)).fetchone()
  if not row:return None
  x=dict(row);x["provenance"]=json.loads(x.pop("provenance_json"));x["metadata"]=json.loads(x.pop("metadata_json"));return x
