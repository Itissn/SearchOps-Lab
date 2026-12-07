# Cloud reproduction notes

The public repository is a completed lab, not a running cloud service. Local reproduction is the default starting point. Creating AWS resources incurs charges.

## Before provisioning

1. Install Terraform (at least 1.10), AWS CLI with an authenticated lab profile, Python 3.11+ and GitHub CLI if needed.
2. Read `bootstrap/main.tf` and `infra/main.tf`. They create dedicated learning resources; do not mix production data into the lab bucket. Its `force_destroy` setting permits deletion of generated lab objects during cleanup.
3. The Windows helper expects Terraform at `%LOCALAPPDATA%/Programs/Terraform/terraform.exe`, AWS CLI at `%LOCALAPPDATA%/Programs/AWSCLI-Lab/Amazon/AWSCLIV2/aws.exe`, and profile `searchops-lab`. Adapt those paths for another machine.
4. Replace `github_oidc_subject` with the exact subject for your own repository and allowed branch. The checked-in value is restricted to this project's repository. Do not broaden it to a wildcard to resolve a login error.
5. Keep bootstrap state outside Git/OneDrive. The helper configures it under `%LOCALAPPDATA%/SearchOpsLab/bootstrap.tfstate`. Application state uses the private S3 bucket created by bootstrap.

## Guided lifecycle

```powershell
.\Cloud-Lab.ps1 -Action Plan
.\Cloud-Lab.ps1 -Action Apply
.\Cloud-Lab.ps1 -Action Status
.\Cloud-Lab.ps1 -Action Publish
```

Review Terraform's plan and normal confirmation prompts. If starting after a previous cleanup, review/apply bootstrap first; the destroyed S3 backend cannot initialize application state until the bucket exists again.

For GitHub publication, configure repository variables `AWS_ROLE_ARN` and `LAB_BUCKET` from the newly created resources. The main-branch workflow tests first, assumes the scoped role, checks for infrastructure drift and then publishes. It does not automatically apply infrastructure changes.

## Access and cleanup

OpenSearch and the UI listen on loopback. Use authenticated SSM session/port forwarding for remote inspection, not public inbound rules. Keep the services private: the lab disables OpenSearch authentication and has no production TLS configuration.

Remove the GitHub deployment variables before destruction. Then use:

```powershell
.\Cloud-Lab.ps1 -Action Destroy
```

Review both destroy operations: application infrastructure first, bootstrap storage and IAM second. A stopped instance can still leave billable storage; the two-hour shutdown timer is not full cleanup.

Official references: [Terraform S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3), [GitHub OIDC with AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws), [AWS Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html).
