param([ValidateSet('Plan','Apply','Publish','Status','Destroy')][string]$Action='Plan')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$localRoot=Join-Path $env:LOCALAPPDATA 'SearchOpsLab'
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
$tf=Join-Path $env:LOCALAPPDATA 'Programs\Terraform\terraform.exe'
$aws=Join-Path $env:LOCALAPPDATA 'Programs\AWSCLI-Lab\Amazon\AWSCLIV2\aws.exe'
$env:AWS_CLI=$aws
$env:AWS_PROFILE='searchops-lab'
$env:AWS_DEFAULT_REGION='ap-southeast-2'
function TF([string]$Area,[string[]]$Arguments){
  $env:TF_DATA_DIR=Join-Path $localRoot ('terraform\'+$Area)
  & $tf "-chdir=$PSScriptRoot\$Area" @Arguments
  if($LASTEXITCODE -ne 0){throw "Terraform $Area failed"}
}
function Get-LabBucket {
  $id=(& $aws sts get-caller-identity --query Account --output text).Trim()
  if($LASTEXITCODE -ne 0 -or $id -notmatch '^\d{12}$'){throw 'Log in first: aws login --profile searchops-lab'}
  return ('searchops-lab-'+$id)
}
$bucket=Get-LabBucket
$bootState=Join-Path $localRoot 'bootstrap.tfstate'
if($Action -in @('Plan','Apply')){
  TF 'bootstrap' @('init','-reconfigure','-input=false',"-backend-config=path=$bootState")
  TF 'bootstrap' @($Action.ToLowerInvariant())
  if($Action -eq 'Plan'){
    if(-not (Test-Path -LiteralPath $bootState)){Write-Host 'Bootstrap not applied yet; review its plan first.';return}
    TF 'infra' @('init','-reconfigure','-input=false',"-backend-config=bucket=$bucket",'-backend-config=region=ap-southeast-2','-backend-config=use_lockfile=true','-backend-config=encrypt=true')
    TF 'infra' @('plan')
    return
  }
  TF 'infra' @('init','-reconfigure','-input=false',"-backend-config=bucket=$bucket",'-backend-config=region=ap-southeast-2','-backend-config=use_lockfile=true','-backend-config=encrypt=true')
  TF 'infra' @('apply')
  return
}
$env:TF_DATA_DIR=Join-Path $localRoot 'terraform\infra'
if($Action -eq 'Destroy'){
  Write-Host 'Deletes only this lab infrastructure, then lab storage and IAM roles. Generated lab data is discarded.' -ForegroundColor Yellow
  TF 'infra' @('destroy')
  TF 'bootstrap' @('init','-reconfigure','-input=false',"-backend-config=path=$bootState")
  TF 'bootstrap' @('destroy')
  return
}
$instance=(& $tf "-chdir=$PSScriptRoot\infra" output -raw instance_id).Trim()
if($LASTEXITCODE -ne 0 -or $instance -notmatch '^i-[a-f0-9]+$'){throw 'No active instance in Terraform state'}
if($Action -eq 'Status'){
  & $aws ec2 describe-instances --instance-ids $instance --query 'Reservations[].Instances[].{Id:InstanceId,State:State.Name,Type:InstanceType}' --output table
  & $aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$instance" --output table
}else{
  python -m scripts.deploy --bucket $bucket --instance $instance --release ('manual-'+(Get-Date -Format yyyyMMddHHmmss))
  if($LASTEXITCODE -ne 0){throw 'Publication failed; inspect the SSM output'}
}