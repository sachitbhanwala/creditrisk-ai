"""Copy the reviewed serving artifact into the hosted build context."""

import json
import shutil
from pathlib import Path

from ml.data_ingestion.uci import sha256
from ml.training.release import read_release, release_dir


def main() -> None:
    artifacts = Path("artifacts")
    destination = Path("deploy/release")
    manifest = json.loads((artifacts / "active.json").read_text())
    version = manifest["version"]
    report = read_release(artifacts, version)
    binary = release_dir(artifacts, version) / "model.joblib"
    if sha256(binary) != report["bundle_sha256"]:
        raise SystemExit("Reviewed model checksum does not match the serving artifact")

    report.pop("tracking_uri", None)
    release = release_dir(destination, version)
    release.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(binary, release / "model.joblib")
    (release / "evaluation.json").write_text(json.dumps(report, separators=(",", ":")) + "\n")
    (destination / "active.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Packaged reviewed release {version}.")


if __name__ == "__main__":
    main()
