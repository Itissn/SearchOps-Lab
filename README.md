# SearchOps Lab

A small, reproducible search operations experiment built to practise cloud infrastructure, CI/CD, data indexing, validation and recovery. All product records are synthetic.

## Architecture

Python catalogue generator -> whole-batch validation -> OpenSearch versioned index -> verified document count -> atomic products-live alias switch -> local HTTP search UI.

Terraform creates a dedicated AWS network, an EC2 instance, a private S3 bucket, short-retention CloudWatch logs, a CPU alarm and scoped IAM roles. GitHub Actions runs unit tests and a real Docker/OpenSearch integration test. On main, it obtains short-lived AWS credentials through OIDC, checks the infrastructure plan, and publishes a catalogue through Systems Manager.

## What each tool does

| Tool | Responsibility |
|---|---|
| Terraform | Declare and track AWS resources; preview changes before apply |
| AWS EC2 | Run the single-node search engine and small search UI |
| AWS S3 | Store encrypted/versioned Terraform state and release artifacts |
| GitHub | Version control and review |
| GitHub Actions | Test, check infrastructure drift, publish the catalogue |
| OpenSearch | Index and search product descriptions |
| Python | Validate data, publish indexes, benchmark and serve the UI |
| CloudWatch / SSM | Engine logs, CPU alarm, authenticated administration |

## Start locally

Install Python 3.11+, Docker Desktop and Terraform. From this directory:

```powershell
docker compose up -d
python -m unittest discover -s tests -v
python -m scripts.lab generate
python -m scripts.lab index --release demo-v1
python -m app.server
```

Open http://127.0.0.1:8095 and search `wireless headphones` or `hiking backpack`.
If `demo-v1` already exists, use a new release name. Index names are immutable on purpose.

```powershell
python -m scripts.lab benchmark --requests 100 --workers 4
python -m scripts.lab index --release demo-v2
python -m scripts.lab rollback products-demo-v1
```

## Cloud workflow and boundaries

- Bootstrap infrastructure requires a local authenticated AWS identity. Bootstrap state is kept OUTSIDE OneDrive and GitHub under LocalAppData/SearchOpsLab.
- Application infrastructure state is stored in the lab's private S3 bucket with versioning, encryption and native lock files.
- GitHub OIDC trust is limited to this repository's main branch. No permanent AWS access keys are stored in GitHub.
- The GitHub role can preview infrastructure and publish to this lab, but cannot create arbitrary infrastructure. A non-empty Terraform plan stops publication; a human reviews/applies infrastructure changes locally.
- The EC2 security group has no inbound rules. OpenSearch and the UI bind to localhost; remote UI access uses authenticated SSM port forwarding.
- OpenSearch's security plugin is disabled ONLY in this isolated, synthetic-data lab. This is not an Internet-facing or production configuration.
- One node and zero replicas are intentional. There is no high availability. Do not claim production-scale or 99.9% availability from this lab.
- A systemd timer stops the instance two hours after every boot. Stopped EBS storage, S3 and monitoring may still incur charges. Use the cleanup command after an experiment.
- The permitted instance type for the current AWS plan is t3.small (2 GiB). A t3.medium attempt was rejected by AWS and never created.

## Reproduce the cloud experiment

Use `Cloud-Lab.ps1` from PowerShell. Read `01_实验说明.txt` first.

```powershell
.\Cloud-Lab.ps1 -Action Plan
.\Cloud-Lab.ps1 -Action Apply
.\Cloud-Lab.ps1 -Action Publish
.\Cloud-Lab.ps1 -Action Status
.\Cloud-Lab.ps1 -Action Destroy
```

The Apply command previews changes and asks Terraform's normal confirmation. It does not silently provision infrastructure. GitHub variables AWS_ROLE_ARN and LAB_BUCKET enable cloud publication. After cleanup, AWS_ROLE_ARN is removed so later commits run tests without trying to use deleted cloud resources.

## Evidence and limitations

See `VERIFICATION.json` for actual run results. Latency is client-observed for a small synthetic warm-query workload, not end-user internet latency or a production SLA. Unit tests, local integration tests and AWS/GitHub verification are recorded separately.

## Official references

- https://developer.hashicorp.com/terraform/language/backend/s3
- https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws
- https://docs.opensearch.org/latest/install-and-configure/install-opensearch/docker/
- https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html