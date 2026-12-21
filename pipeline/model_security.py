"""Integrity checks for the repository's trusted, pre-trained model bundles."""

import hashlib
import hmac
import os
from pathlib import Path


MODEL_SHA256 = {
    "equipment_fault": "d3a01f0b1ca5b21055cd7bcd04e1c7c15b9c1358020705d6461f31ef21a2ca00",
    "machine_failure": "f5895e6e1efd0eb60c4198c6a4eeed555b8a7cbdf3fc3365fef0afefd2125277",
    "sensor_anomaly": "81b3679f69e2312e7d944148d28969d5c7848d1287c00c4c0861af9381052742",
}


def verify_model_artifact(path, name, environ=None):
    environ = os.environ if environ is None else environ
    expected = environ.get(f"MODEL_SHA256_{name.upper()}", MODEL_SHA256.get(name, ""))
    if len(expected) != 64 or any(char not in "0123456789abcdefABCDEF" for char in expected):
        raise ValueError(f"No valid trusted SHA-256 digest is configured for model {name}.")

    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Model artifact {name} must be a regular, non-symlink file.")

    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    if not hmac.compare_digest(digest.hexdigest(), expected.lower()):
        raise ValueError(f"Model artifact integrity verification failed for {name}.")
    return True
