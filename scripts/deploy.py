"""Publish this repository to the dedicated lab instance using AWS SSM."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path


def aws(*args):
    cmd=[os.environ.get("AWS_CLI", "aws"), *args, "--output", "json", "--no-cli-pager"]
    completed=subprocess.run(cmd,check=True,capture_output=True,text=True)
    return json.loads(completed.stdout) if completed.stdout.strip() else {}


def command(instance, commands):
    result=aws("ssm","send-command","--document-name","AWS-RunShellScript","--instance-ids",instance,
        "--parameters",json.dumps({"commands":commands,"executionTimeout":["600"]}),"--timeout-seconds","600")
    command_id=result["Command"]["CommandId"]
    for _ in range(120):
        time.sleep(5)
        try: run=aws("ssm","get-command-invocation","--command-id",command_id,"--instance-id",instance)
        except subprocess.CalledProcessError: continue
        if run["Status"] in ("Pending","InProgress","Delayed"): continue
        print(run.get("StandardOutputContent",""))
        if run["Status"]!="Success": raise RuntimeError(run.get("StandardErrorContent",run["Status"]))
        return run
    raise TimeoutError("SSM command did not finish within ten minutes")


def main():
    p=argparse.ArgumentParser();p.add_argument("--instance",required=True);p.add_argument("--bucket",required=True)
    p.add_argument("--release",required=True);args=p.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}",args.release):p.error("Invalid release")
    if not re.fullmatch(r"i-[a-f0-9]+",args.instance):p.error("Invalid instance id")
    if not re.fullmatch(r"searchops-lab-\d{12}",args.bucket):p.error("Use only this lab's bucket")
    root=Path.cwd()
    with tempfile.TemporaryDirectory(prefix="searchops-") as temp:
        archive=Path(temp)/"release.tar.gz"
        with tarfile.open(archive,"w:gz") as out:
            for folder in ("app","scripts"):
                for file in sorted((root/folder).rglob("*")):
                    if file.is_file() and "__pycache__" not in file.parts:
                        out.add(file,arcname=str(file.relative_to(root)))
        sha=hashlib.sha256(archive.read_bytes()).hexdigest()
        key=f"artifacts/{args.release}.tar.gz"
        aws("s3api","put-object","--bucket",args.bucket,"--key",key,"--body",str(archive))
        release_dir=f"/opt/searchops/releases/{args.release}"
        command(args.instance,[
            "set -eu",f"mkdir -p {release_dir}",
            f"aws s3 cp s3://{args.bucket}/{key} {release_dir}/release.tar.gz",
            f"echo '{sha}  {release_dir}/release.tar.gz' | sha256sum -c -",
            f"tar -xzf {release_dir}/release.tar.gz -C {release_dir}",f"cd {release_dir}",
            "python3 -m scripts.lab generate --count 1000",
            f"python3 -m scripts.lab index --release {args.release}",
            f"chown -R ec2-user:ec2-user {release_dir}",
            f"ln -sfn {release_dir} /opt/searchops/current",
            "systemctl enable searchops-ui", "systemctl restart searchops-ui",
            "python3 -m scripts.lab benchmark --requests 100 --workers 4",
            "curl --fail --retry 5 --retry-delay 2 --retry-connrefused http://127.0.0.1:8095/api/health"
        ])

if __name__=="__main__":main()
