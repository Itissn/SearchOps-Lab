# Verification and measurement notes

Verified on **8 December 2026 (New Zealand time)**. This separates historical cloud evidence from repeatable local tests.

## Observed AWS experiment

| Item | Recorded value |
|---|---|
| Instance | EC2 t3.small, Sydney |
| Engine | OpenSearch 3.3.2 in Docker; one node, one primary shard, zero replicas |
| Catalogue | 1,000 generated products across five categories; no customer data |
| Workload | 100 queries, four workers, cycling through five query phrases |
| Responses | 100 successful nonempty; zero failed or empty |
| P50 / P95 | 25.67 / 36.44 ms |
| Observed throughput | 153.39 requests/second in this short run |
| Client placement | Python benchmark on the same EC2 host as OpenSearch |
| Cloud run reference | GitHub Actions 47814807071; both test and publish succeeded |
| User check | Searching `Sunny` returned 200 matches, including `Sunny Wireless headphones Model 0` from the new release |

The benchmark measures client-observed elapsed time, including HTTP/JSON overhead, using `time.perf_counter`. P50 uses the median; P95 uses the nearest-rank value. Query count, worker count and success criteria are implemented in `scripts/lab.py`.

The repeated workload becomes warm. It is not a cold-start test, internet response-time measurement, search-accuracy score or production-capacity assessment. A nonempty response alone does not prove relevance.

## Validation and recovery checks

The 12 unit tests cover valid data, input immutability, duplicate IDs, blank fields, invalid prices, invalid queries, query weighting/filtering, release-name validation, successful alias switching, bulk failures, count mismatches and rejection of an empty rollback target.

GitHub integration uses a real OpenSearch container to index two releases, benchmark searches, roll back and query again. That demonstrates the manual rollback path. No automatic rollback on deployment failure is claimed.

## Public evidence

- `VERIFICATION.json` contains the structured observed results and cleanup status.
- `evidence/cloud-release.txt` is an excerpt of the successful deployment output. AWS identifiers and timestamps are omitted; numeric results are retained.
- The original private audit logs are retained outside this repository. Historical run logs containing account identifiers are removed before public release. The new CI run demonstrates the current public source's test status; it does not rerun the historical AWS benchmark.
- Commit hashes may change when author contact details are replaced with GitHub's noreply address. A private backup preserves the original history. The cloud evidence remains tied to the original run ID, rather than being relabelled as a fresh deployment.

## Cleanup

Terraform destroyed nine application-infrastructure resources and twelve bootstrap resources. Follow-up checks confirmed the instance terminated and the lab disk, VPC, bucket, IAM roles, OIDC provider, log group and CPU alarm were absent. GitHub deployment variables were removed. There is no live cloud demo and no newly provisioned AWS resource in this portfolio update.
