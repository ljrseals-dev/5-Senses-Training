"""Metadata-only discovery adapters; no page-body or social scraping."""
from __future__ import annotations
import json,urllib.parse,urllib.request
USER_AGENT="FiveSensesGlobalCatalog/0.1 (metadata discovery)"
def get_json(url,timeout=30):
 req=urllib.request.Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/json"})
 with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read().decode("utf-8"))
def common_crawl_info():
 return [{"provider":"common_crawl","record_type":"crawl_index","canonical_id":"common_crawl:"+str(x.get("id")),"title":x.get("name"),"url":x.get("cdx-api"),"published_at":x.get("from"),"metadata":{"id":x.get("id"),"to":x.get("to"),"collinfo":x},"rights_status":"UNVERIFIED"} for x in get_json("https://index.commoncrawl.org/collinfo.json")]
def common_crawl_url_lookup(url_pattern,index_id=None,limit=1000):
 if not url_pattern.strip() or not 1<=limit<=5000:raise ValueError("provide URL pattern and limit 1..5000")
 if not index_id:
  indexes=common_crawl_info()
  if not indexes:return []
  index_id=indexes[0]["metadata"]["id"]
 endpoint="https://index.commoncrawl.org/"+urllib.parse.quote(index_id,safe="-")+"-index?"+urllib.parse.urlencode({"url":url_pattern,"output":"json","pageSize":limit})
 req=urllib.request.Request(endpoint,headers={"User-Agent":USER_AGENT})
 with urllib.request.urlopen(req,timeout=60) as r:lines=r.read().decode("utf-8",errors="replace").splitlines()
 out=[]
 for line in lines:
  try:x=json.loads(line)
  except json.JSONDecodeError:continue
  out.append({"provider":"common_crawl","record_type":"web_capture","canonical_id":"common_crawl:"+str(x.get("url"))+":"+str(x.get("timestamp"))+":"+str(x.get("digest")),"url":x.get("url"),"mime_type":x.get("mime"),"published_at":x.get("timestamp"),"file_size_bytes":int(x["length"]) if str(x.get("length","")).isdigit() else None,"content_hash":x.get("digest"),"metadata":{"crawl":index_id,"timestamp":x.get("timestamp"),"status":x.get("status"),"filename":x.get("filename"),"offset":x.get("offset"),"length":x.get("length")},"provenance":{"provider":"Common Crawl CDX index","index_id":index_id}})
 return out
def internet_archive_search(query,rows=50,media_type="texts"):
 if not query.strip() or not 1<=rows<=200:raise ValueError("query required; rows 1..200")
 params=[("q","("+query+") AND mediatype:"+media_type),("rows",rows),("page",1),("output","json")]
 for f in ("identifier","title","creator","date","language","mediatype","licenseurl","rights"):params.append(("fl[]",f))
 payload=get_json("https://archive.org/advancedsearch.php?"+urllib.parse.urlencode(params))
 return [{"provider":"internet_archive","record_type":"archival_item","canonical_id":"internet_archive:"+d["identifier"],"identifier":d["identifier"],"url":"https://archive.org/details/"+urllib.parse.quote(d["identifier"]),"title":d.get("title"),"author":d.get("creator"),"publication_date":d.get("date"),"language":d.get("language"),"content_type":d.get("mediatype"),"license_url":d.get("licenseurl"),"rights_status":"UNVERIFIED","metadata":{"rights_statement":d.get("rights"),"raw":d}} for d in payload.get("response",{}).get("docs",[]) if d.get("identifier")]
def huggingface_dataset(repo_id):
 if not repo_id.strip() or "/" not in repo_id:raise ValueError("repo_id must be owner/dataset")
 raw=get_json("https://huggingface.co/api/datasets/"+urllib.parse.quote(repo_id,safe="/"))
 return {"provider":"huggingface","platform":"huggingface","record_type":"dataset","canonical_id":"huggingface:dataset:"+repo_id,"url":"https://huggingface.co/datasets/"+repo_id,"title":repo_id,"description":raw.get("description"),"author":raw.get("author"),"license":raw.get("cardData",{}).get("license"),"rights_status":"UNVERIFIED","metadata":{"repo_id":repo_id,"downloads":raw.get("downloads"),"likes":raw.get("likes"),"tags":raw.get("tags",[]),"created_at":raw.get("createdAt"),"last_modified":raw.get("lastModified"),"siblings":raw.get("siblings",[]),"card_data":raw.get("cardData",{})}}
def read_jsonl(path):
 with open(path,encoding="utf-8") as f:
  for n,line in enumerate(f,1):
   if not line.strip():continue
   try:x=json.loads(line)
   except json.JSONDecodeError as e:raise ValueError(str(path)+":"+str(n)+": invalid JSON") from e
   if not isinstance(x,dict):raise ValueError(str(path)+":"+str(n)+": JSONL rows must be objects")
   yield x
