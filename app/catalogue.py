"""Synthetic catalogue validation, OpenSearch indexing and search.

This teaching project is independent of PaperLens and uses no customer data.
"""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

ALIAS = "products-live"


class Engine:
    def __init__(self, base="http://127.0.0.1:9200"):
        self.base = base.rstrip("/")

    def call(self, method, path, data=None, ndjson=False):
        body = data.encode() if ndjson else (json.dumps(data).encode() if data is not None else None)
        request = urllib.request.Request(self.base + path, data=body, method=method,
            headers={"Content-Type": "application/x-ndjson" if ndjson else "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)


def validate(records):
    if not isinstance(records, list) or not records:
        raise ValueError("A non-empty list of products is required")
    ids = set()
    cleaned = []
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Every product must be an object")
        required = ("id", "title", "description", "category")
        if any(not isinstance(row.get(k), str) or not row[k].strip() for k in required):
            raise ValueError("Product id, title, description and category must be non-empty strings")
        item = {k: row[k].strip() for k in required}
        if item["id"] in ids:
            raise ValueError("Duplicate product id: " + item["id"])
        ids.add(item["id"])
        price = row.get("price_nzd")
        if isinstance(price, bool) or not isinstance(price, (int, float)) or not 0 <= price <= 1000000:
            raise ValueError("price_nzd must be a finite non-negative number")
        item["price_nzd"] = round(price, 2)
        cleaned.append(item)
    return cleaned


def query_body(query, category=None):
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise ValueError("Enter a search phrase between 1 and 200 characters")
    body = {"size": 20, "query": {"bool": {"must": [{"multi_match": {
        "query": query.strip(), "fields": ["title^3", "description"], "operator": "and"}}]}}}
    if category:
        body["query"]["bool"]["filter"] = [{"term": {"category": category}}]
    return body


def index_catalogue(engine, records, release):
    records = validate(records)  # Validate the entire batch before changing the index.
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", release):
        raise ValueError("Use a short lowercase alphanumeric release name")
    index = "products-" + release
    engine.call("PUT", "/" + index, {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {"dynamic": "strict", "properties": {
            "id": {"type": "keyword"}, "title": {"type": "text"},
            "description": {"type": "text"}, "category": {"type": "keyword"},
            "price_nzd": {"type": "float"}}}})
    lines = []
    for row in records:
        lines.extend((json.dumps({"index": {"_index": index, "_id": row["id"]}}), json.dumps(row)))
    bulk = engine.call("POST", "/_bulk?refresh=wait_for", "\n".join(lines) + "\n", ndjson=True)
    if bulk.get("errors"):
        raise RuntimeError("Bulk indexing failed; the live alias was NOT changed")
    count = engine.call("GET", "/" + index + "/_count")["count"]
    if count != len(records):
        raise RuntimeError("Count mismatch; the live alias was NOT changed")
    previous = current_indexes(engine)
    actions = [{"remove": {"index": old, "alias": ALIAS}} for old in previous]
    actions.append({"add": {"index": index, "alias": ALIAS}})
    engine.call("POST", "/_aliases", {"actions": actions})
    return {"release": release, "index": index, "records": count, "previous_indexes": previous,
            "published_at": datetime.now(timezone.utc).isoformat()}


def current_indexes(engine):
    try:
        return sorted(engine.call("GET", "/_alias/" + ALIAS))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return []
        raise


def rollback(engine, index):
    if not re.fullmatch(r"products-[a-z0-9][a-z0-9-]{0,47}", index):
        raise ValueError("Invalid target index")
    count = engine.call("GET", "/" + index + "/_count")["count"]
    if count < 1:
        raise ValueError("Cannot roll back to an empty index")
    actions = [{"remove": {"index": old, "alias": ALIAS}} for old in current_indexes(engine)]
    actions.append({"add": {"index": index, "alias": ALIAS}})
    engine.call("POST", "/_aliases", {"actions": actions})
    return {"active_index": index, "records": count}
