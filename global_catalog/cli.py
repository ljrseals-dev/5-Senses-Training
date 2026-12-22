"""Command-line interface for global web/social metadata catalog."""
import argparse,json
from pathlib import Path
from .adapters import common_crawl_info,common_crawl_url_lookup,huggingface_dataset,internet_archive_search,read_jsonl
from .store import Catalog
def main(argv=None):
 p=argparse.ArgumentParser(prog="global-catalog",description="Metadata-first web/social registry; no bulk content downloads")
 s=p.add_subparsers(dest="command",required=True)
 for name in ("init","common-crawl-indexes","stats"):
  q=s.add_parser(name);q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"))
 q=s.add_parser("import-jsonl");q.add_argument("input",type=Path);q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"))
 q=s.add_parser("common-crawl-url");q.add_argument("--url-pattern",required=True);q.add_argument("--index-id");q.add_argument("--limit",type=int,default=1000);q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"))
 q=s.add_parser("internet-archive");q.add_argument("--query",required=True);q.add_argument("--media-type",choices=("texts","image"),default="texts");q.add_argument("--rows",type=int,default=50);q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"))
 q=s.add_parser("huggingface-dataset");q.add_argument("--repo-id",required=True);q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"))
 q=s.add_parser("export");q.add_argument("--database",type=Path,default=Path("corpus/global-catalog/catalog.sqlite"));q.add_argument("--output",type=Path,required=True);q.add_argument("--format",choices=("jsonl","parquet"),default="parquet")
 a=p.parse_args(argv)
 if a.command=="init":
  d=Catalog(a.database);d.close();print("Initialized",a.database);return 0
 d=Catalog(a.database)
 try:
  if a.command=="import-jsonl":n=d.ingest(read_jsonl(a.input));print("Imported",n,"records")
  elif a.command=="common-crawl-indexes":n=d.ingest(common_crawl_info());print("Cataloged",n,"crawl indexes")
  elif a.command=="common-crawl-url":n=d.ingest(common_crawl_url_lookup(a.url_pattern,a.index_id,a.limit));print("Cataloged",n,"captures")
  elif a.command=="internet-archive":n=d.ingest(internet_archive_search(a.query,a.rows,a.media_type));print("Cataloged",n,"archive records")
  elif a.command=="huggingface-dataset":d.upsert(huggingface_dataset(a.repo_id));print("Cataloged",a.repo_id)
  elif a.command=="stats":print(json.dumps(d.stats(),indent=2))
  elif a.command=="export":n=d.export_jsonl(a.output) if a.format=="jsonl" else d.export_parquet(a.output);print("Exported",n,"records to",a.output)
 finally:d.close()
 return 0
if __name__=="__main__":raise SystemExit(main())
