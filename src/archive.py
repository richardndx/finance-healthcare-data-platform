"""Optional content-addressed GCS landing zone, using application default credentials."""

import hashlib
import os
from datetime import date


def archive(source, data, suffix, as_of):
    bucket_name = os.getenv("PORTFOLIO_GCS_BUCKET")
    if not bucket_name:
        return
    from google.api_core.exceptions import PreconditionFailed
    from google.cloud import storage

    day = date.fromisoformat(as_of)
    digest = hashlib.sha256(data).hexdigest()
    name = f"{source}/year={day.year}/month={day.month:02}/{digest}.{suffix}"
    obj = storage.Client().bucket(bucket_name).blob(name)
    try:
        obj.upload_from_string(data, if_generation_match=0)
    except PreconditionFailed:
        pass  # This exact digest already landed at the immutable object key.
