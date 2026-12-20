"""Run an experiment from its manifest and store the results with their provenance.

    uv run python -m emergence_foundry.experiments experiments/manifests/rq1_smoke.toml

Writes results/<experiment name>/<UTC timestamp>/:
    manifest.toml     exact copy of the manifest that ran
    run.json          provenance: git commit, dirty flag, versions, timings
    states.jsonl      one record per decision state (oracle estimates)
    decisions.jsonl   one record per (state, budget, method)
    summary.json      aggregated metrics per (budget, method)
    summary.md        the same, as a Markdown table
"""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from emergence_foundry.experiments import rq1
from emergence_foundry.experiments.manifest import Manifest


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results"), help="results root (default: results/)")
    args = parser.parse_args()

    manifest = Manifest.load(args.manifest)
    started = datetime.now(UTC)
    out = args.out / manifest.name / started.strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(args.manifest, out / "manifest.toml")

    run_info = {
        "experiment": manifest.name,
        "manifest_path": str(args.manifest),
        "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": {p: version(p) for p in ("emergence-foundry", "simpy")},
        "started_utc": started.isoformat(),
    }
    if run_info["git_dirty"]:
        print("warning: uncommitted changes; this run cannot be tied to an exact commit", file=sys.stderr)

    t0 = time.perf_counter()
    decisions = []
    with open(out / "states.jsonl", "w") as states_f, open(out / "decisions.jsonl", "w") as dec_f:
        for kind, record in rq1.run(manifest):
            if kind == "state":
                states_f.write(json.dumps(record) + "\n")
                print(f"  macrorep {record['macrorep']} decision {record['decision']}", end="\r", file=sys.stderr)
            else:
                dec_f.write(json.dumps(record) + "\n")
                decisions.append(record)

    summary = rq1.summarize(decisions)
    table = rq1.summary_table(summary)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "summary.md").write_text(f"# {manifest.name}\n\n{manifest.description}\n\n{table}\n")
    run_info["finished_utc"] = datetime.now(UTC).isoformat()
    run_info["wall_seconds"] = round(time.perf_counter() - t0, 2)
    (out / "run.json").write_text(json.dumps(run_info, indent=2) + "\n")

    print(f"\n{table}\n\nResults: {out}  ({run_info['wall_seconds']} s)")


if __name__ == "__main__":
    main()
