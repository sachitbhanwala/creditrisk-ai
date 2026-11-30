import argparse
import json
from pathlib import Path

from ml.data_ingestion.uci import download, sha256
from ml.pipelines.prepare import prepare

DEFAULT_CONFIG = Path(__file__).parents[1] / "configs/training.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="CreditRisk AI data and model lifecycle")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("download", "prepare"):
        commands.add_parser(name).add_argument("--archive", type=Path)
    commands.add_parser("train")
    commands.add_parser("evaluate").add_argument("version")
    commands.add_parser("promote").add_argument("version")
    commands.add_parser("load-database")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    if args.command == "download":
        path = download(args.data_dir / "raw", args.archive)
        print(json.dumps({"file": str(path), "sha256": sha256(path)}))
    elif args.command == "prepare":
        print(json.dumps(prepare(args.data_dir, config["seed"], args.archive), indent=2))
    elif args.command == "train":
        from ml.pipelines.io import write_json
        from ml.training.run import train

        result = train(args.data_dir, args.artifacts, config)
        write_json(args.artifacts / "candidate.json", result)
        print(json.dumps(result, indent=2))
    elif args.command == "evaluate":
        from ml.training.release import read_release

        metadata = read_release(args.artifacts, args.version)
        print(
            json.dumps({key: metadata[key] for key in ("version", "comparison", "test")}, indent=2)
        )
    elif args.command == "promote":
        from ml.training.release import promote

        print(json.dumps(promote(args.artifacts, args.version), indent=2))
    else:
        from backend.app.repositories.ingest import ingest

        print(json.dumps(ingest(args.data_dir), indent=2))


if __name__ == "__main__":
    main()
