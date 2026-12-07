"""Run from repository root: python -m scripts.lab --help."""
import argparse
import json
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app.catalogue import ALIAS, Engine, index_catalogue, query_body, rollback, validate


def generate(n):
    templates = [
        ("Sunny Wireless headphones", "Noise cancelling Bluetooth audio for travel and work", "electronics", 89),
        ("Hiking backpack", "Water resistant outdoor backpack for walking and camping", "outdoors", 65),
        ("Tennis racket", "Lightweight sports racket for training and weekend tennis", "sports", 110),
        ("Coffee grinder", "Adjustable burr grinder for fresh coffee at home", "kitchen", 75),
        ("USB keyboard", "Compact wired keyboard for desktop office work", "electronics", 35),
    ]
    return [{"id": f"sku-{i:05d}", "title": templates[i % 5][0] + f" Model {i}",
             "description": templates[i % 5][1], "category": templates[i % 5][2],
             "price_nzd": templates[i % 5][3] + i % 17} for i in range(n)]


def benchmark(engine, n, workers):
    queries = ["wireless headphones", "hiking backpack", "tennis racket", "coffee grinder", "USB keyboard"]
    def run(i):
        start = time.perf_counter()
        try:
            result = engine.call("POST", "/" + ALIAS + "/_search", query_body(queries[i % 5]))
            return ((time.perf_counter()-start)*1000, result["hits"]["total"]["value"] > 0)
        except Exception:
            return ((time.perf_counter()-start)*1000, False)
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        values = list(pool.map(run, range(n)))
    elapsed = time.perf_counter()-started
    times = sorted(v[0] for v in values)
    return {"requests": n, "concurrency": workers, "successful_nonempty": sum(v[1] for v in values),
            "failed_or_empty": sum(not v[1] for v in values), "p50_ms": round(statistics.median(times),2),
            "p95_ms": round(times[math.ceil(.95*n)-1],2), "requests_per_second": round(n/elapsed,2),
            "note": "Small synthetic warm-query experiment, client-observed latency; not a production SLA."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:9200")
    sub = parser.add_subparsers(dest="command", required=True)
    g=sub.add_parser("generate"); g.add_argument("--count", type=int, default=1000)
    v=sub.add_parser("validate"); v.add_argument("--file", default="data/products.json")
    i=sub.add_parser("index"); i.add_argument("--release", required=True); i.add_argument("--file",default="data/products.json")
    s=sub.add_parser("search"); s.add_argument("query")
    b=sub.add_parser("benchmark"); b.add_argument("--requests",type=int,default=100); b.add_argument("--workers",type=int,default=4)
    r=sub.add_parser("rollback"); r.add_argument("index")
    sub.add_parser("health")
    args=parser.parse_args(); engine=Engine(args.url)
    if args.command=="generate":
        if not 1<=args.count<=10000: parser.error("Use 1..10000 synthetic records")
        Path("data").mkdir(exist_ok=True)
        Path("data/products.json").write_text(json.dumps(generate(args.count),indent=2)+"\n",encoding="utf-8")
        result={"synthetic_records":args.count}
    elif args.command=="validate": result={"valid_records":len(validate(json.loads(Path(args.file).read_text(encoding="utf-8"))))}
    elif args.command=="index": result=index_catalogue(engine,json.loads(Path(args.file).read_text(encoding="utf-8")),args.release)
    elif args.command=="search": result=engine.call("POST","/"+ALIAS+"/_search",query_body(args.query))
    elif args.command=="rollback": result=rollback(engine,args.index)
    elif args.command=="health": result=engine.call("GET","/_cluster/health")
    else:
        if not 1<=args.requests<=1000 or not 1<=args.workers<=16: parser.error("Limit: 1..1000 requests, 1..16 workers")
        result=benchmark(engine,args.requests,args.workers)
    print(json.dumps(result,indent=2))
    if args.command == "benchmark" and result["failed_or_empty"]:
        raise SystemExit(1)

if __name__=="__main__": main()
