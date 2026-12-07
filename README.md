# SearchOps Lab — Automated Search Deployment on AWS

**Python · OpenSearch · Terraform · GitHub Actions · AWS · Docker**

A working product-search service with an automated release workflow: validate synthetic catalogue data, build a new search index, switch the live search alias, and verify the deployed result.

The project connects application development, data quality, cloud infrastructure and automated testing in one reproducible engineering exercise.

| Verified outcome | Evidence |
|---|---|
| 1,000 synthetic products indexed on AWS | Full catalogue passed validation and indexing |
| 12 unit tests passed | Data validation, query construction and index-switch safeguards |
| GitHub test **and** cloud publish jobs passed | Real Docker/OpenSearch integration followed by an AWS release |
| 100/100 benchmark queries returned results | 4 concurrent workers; no failed or empty responses |
| P50 **25.67 ms** · P95 **36.44 ms** | Short repeated-query test; Python client and OpenSearch on the same EC2 host |

**Deployment status:** the AWS experiment has finished and its cloud resources have been removed. Run the application locally using the commands below; there is no live public cloud endpoint. The benchmark is not an internet-latency or production-capacity result.

## What problem does it solve?

Updating a search catalogue involves more than copying new data. Invalid records can break indexing, an incomplete load can produce missing results, and a failed release needs a recovery path.

SearchOps Lab makes these steps explicit and testable:

- **Validate first:** reject missing fields, duplicate IDs and invalid prices before writing an index.
- **Keep releases separate:** create a versioned index and verify the loaded document count before switching `products-live`.
- **Automate delivery:** GitHub Actions tests the application, checks Terraform drift, packages a release and deploys through AWS Systems Manager.
- **Provide a way back:** retain the previous index and support an explicit, tested manual rollback command.

## Release workflow

<img src="docs/images/workflow.png" width="650" alt="Four-stage workflow: commit code, run tests, publish to AWS, verify search; versioned indexes support switching and manual rollback.">

| Layer | Implementation |
|---|---|
| Search application | Python HTTP UI/API; OpenSearch multi-field queries with title weighting and optional category filtering |
| Data pipeline | Synthetic catalogue generation, whole-batch validation, strict mappings, bulk indexing and count checks |
| Infrastructure as code | Terraform-managed VPC, EC2, private S3, IAM, log group and CPU alarm |
| Continuous integration | Python unit tests, Terraform formatting/validation and real OpenSearch indexing/search/rollback checks |
| Cloud delivery | Branch-restricted GitHub OIDC → temporary AWS credentials → S3 release package → SSM deployment |
| Recovery | Stable search alias; manual switch back to an existing, non-empty index |

## Engineering decisions

- **Check before switching.** Failed bulk indexing or a document-count mismatch leaves the live alias unchanged. A later failed health check does not automatically roll back; recovery is an explicit operator action.
- **Separate code releases from infrastructure changes.** CI previews infrastructure. A non-empty Terraform plan stops publication so a person can review and apply the change.
- **Avoid permanent cloud keys.** GitHub uses OIDC scoped to this repository's `main` branch. Deployment permissions target the dedicated lab.
- **Keep services private.** OpenSearch and the Python UI bind to loopback. The EC2 security group has no inbound rules; cloud access uses authenticated SSM.
- **Finish with cleanup.** A two-hour stop timer limits unattended runtime. Terraform destruction removes the remaining lab storage and infrastructure after verification.

## Measured results

<img src="docs/images/results.png" width="650" alt="AWS lab results: 1,000 synthetic products, 100 successful nonempty queries, four workers, P50 25.67 milliseconds and P95 36.44 milliseconds; automated test and publish succeeded.">

See [the results and test method](docs/RESULTS.md) and [machine-readable verification](VERIFICATION.json). A [sanitized deployment excerpt](docs/evidence/cloud-release.txt) preserves the observed output without AWS account or resource identifiers.

**What these results mean:** the release path worked and the small synthetic workload returned results. They do not measure relevance accuracy, high availability, cold-start performance or production throughput.

## Try it locally

Requirements: Python 3.11+ and Docker with enough memory for the search container. The application uses Python's standard library. Terraform is needed for infrastructure work, not for the local search demo.

```powershell
docker compose up -d
python -m unittest discover -s tests -v
python -m scripts.lab generate
python -m scripts.lab health
```

Wait until the health command succeeds, then:

```powershell
python -m scripts.lab index --release demo-v1
python -m app.server
```

Open **http://127.0.0.1:8095** and search for `wireless headphones`, `hiking backpack` or `tennis racket`. If `demo-v1` already exists, choose another release name.

In a second terminal:

```powershell
python -m scripts.lab search "wireless headphones"
python -m scripts.lab benchmark --requests 100 --workers 4
python -m scripts.lab index --release demo-v2
python -m scripts.lab rollback products-demo-v1
```

Stop the UI with Ctrl+C. Stop the local container with `docker compose down`; add `-v` only when you also want to discard its generated search data.

## Where to inspect the code

| File | What to look for |
|---|---|
| [app/catalogue.py](app/catalogue.py) | Validation, query construction, strict index mappings, alias switch and rollback |
| [tests/test_catalogue.py](tests/test_catalogue.py) | Failure cases that must not switch the live alias |
| [scripts/lab.py](scripts/lab.py) | Synthetic data generator, CLI and benchmark implementation |
| [app/server.py](app/server.py) | Local search UI/API |
| [scripts/deploy.py](scripts/deploy.py) | Release packaging, checksum verification and SSM commands |
| [.github/workflows/searchops.yml](.github/workflows/searchops.yml) | Unit/integration checks and conditional cloud publication |
| [bootstrap/main.tf](bootstrap/main.tf) | Private storage, scoped IAM and OIDC trust |
| [infra/main.tf](infra/main.tf) | Network, EC2 and monitoring resources |

## Cloud reproduction

Read [CLOUD_SETUP.md](docs/CLOUD_SETUP.md) before provisioning. AWS charges apply. `Cloud-Lab.ps1` is the Windows learning helper and expects locally installed tools and an authenticated profile.

The deployment variables have been removed after cleanup. Normal pushes therefore run tests and skip cloud publication; publishing this repository does not recreate AWS resources.

## Scope and next improvements

This is an independent learning project using synthetic data, developed with AI coding assistance and checked through unit tests, real OpenSearch integration and a guided AWS deployment.

- One node and zero replicas: no high availability.
- OpenSearch security is disabled only inside this isolated loopback-bound lab. Do not expose this setup to the internet.
- Five repeated query patterns: no relevance-labelled evaluation or realistic traffic distribution yet.
- Future work: richer relevance tests, longer load tests, deployment approval gates, failure-triggered rollback and production authentication/TLS.

Project author: **Sunny (Saining) Liu**.
