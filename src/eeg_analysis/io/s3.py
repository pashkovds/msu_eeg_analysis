from __future__ import annotations

from pathlib import Path
from typing import Any

from botocore.exceptions import ClientError


class S3Store:
    """Thin wrapper around boto3 for the Reg.ru-compatible S3 bucket."""

    def __init__(
        self,
        endpoint_url: str,
        bucket: str,
        access_key_id: str = "",
        secret_access_key: str = "",
        client: Any | None = None,
    ) -> None:
        self.endpoint_url = endpoint_url
        self.bucket = bucket
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self._client = client

    @property
    def configured(self) -> bool:
        return bool(self.access_key_id and self.secret_access_key) or self._client is not None

    @property
    def client(self) -> Any:
        if self._client is None:
            if not self.configured:
                raise RuntimeError(
                    "S3 credentials are not set. Copy .env.example to .env "
                    "or pass --synthetic / --local-cache."
                )
            import boto3

            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
            )
        return self._client

    def download_prefix(self, prefix: str, local_dir: Path) -> Path:
        local_dir = Path(local_dir)
        local_dir.mkdir(parents=True, exist_ok=True)
        s3_prefix = prefix if prefix.endswith("/") else f"{prefix}/"
        paginator = self.client.get_paginator("list_objects_v2")
        found = False
        for page in paginator.paginate(Bucket=self.bucket, Prefix=s3_prefix):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if key.endswith("/") or obj.get("Size", 0) == 0:
                    continue
                found = True
                relative = Path(key).relative_to(s3_prefix.rstrip("/"))
                dest = local_dir / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                self.client.download_file(self.bucket, key, str(dest))
        if not found:
            raise FileNotFoundError(f"s3://{self.bucket}/{s3_prefix} is empty")
        return local_dir

    def list_prefix(self, prefix: str) -> dict[str, list[dict[str, Any]]]:
        paginator = self.client.get_paginator("list_objects_v2")
        files: list[dict[str, Any]] = []
        folders: list[dict[str, Any]] = []
        try:
            for page in paginator.paginate(
                Bucket=self.bucket, Prefix=prefix, Delimiter="/"
            ):
                for obj in page.get("Contents", []):
                    if obj["Key"] == prefix:
                        continue
                    files.append(
                        {
                            "name": obj["Key"][len(prefix) :],
                            "full_path": obj["Key"],
                            "size": obj["Size"],
                        }
                    )
                for folder in page.get("CommonPrefixes", []):
                    folder_path = folder["Prefix"]
                    folders.append(
                        {
                            "name": folder_path[len(prefix) :].rstrip("/"),
                            "full_path": folder_path,
                        }
                    )
        except ClientError as exc:
            raise RuntimeError(f"S3 list failed: {exc}") from exc
        return {"files": files, "folders": folders}
