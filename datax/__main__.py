"""One entry point for preparation, execution, metrics and review artifacts."""

import argparse
import importlib
import os
from pathlib import Path
import sys

COMMANDS = {
    "prepare": "prepare",
    "download": "download",
    "run": "run",
    "clip": "clip",
    "export": "export",
    "report": "report",
    "package": "package",
    "verify": "verify",
}


def invoke(name, arguments=()):
    sys.argv = ["python -m datax " + name, *arguments]
    module = importlib.import_module("datax." + COMMANDS[name])
    if name == "run":
        module.main()
    else:
        from .common import stage_lock

        with stage_lock(name):
            module.main()


def reproduce(arguments):
    parser = argparse.ArgumentParser(
        description="Run all frozen full-corpus stages; successful API records are resumed."
    )
    parser.add_argument("--workers", type=int, default=24)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the corpus and print counts without API calls or downloads.",
    )
    args = parser.parse_args(arguments)
    if args.workers < 1:
        parser.error("workers must be positive")
    invoke("prepare")
    if args.dry_run:
        from .common import STAGE_COUNTS

        for stage, count in STAGE_COUNTS.items():
            print(stage + ":", f"{count:,}", "requests")
        print(
            "Total:",
            f"{sum(STAGE_COUNTS.values()):,}",
            "successful API responses; no network requests made.",
        )
        return
    invoke("download")
    for stage in ["generation", "caption_pairs", "evaluation", "persona_comparisons"]:
        invoke("run", ["--stage", stage, "--workers", str(args.workers)])
    for command in ["clip", "export", "report", "verify", "package"]:
        invoke(command)


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("-h", "--help", action="store_true", help="Show command help.")
    parser.add_argument(
        "--run-dir", help="Run folder; default: runs/full (also accepts DATAX_RUN_DIR)."
    )
    parser.add_argument("command", nargs="?", choices=[*COMMANDS, "reproduce"])
    args, remaining = parser.parse_known_args()
    if args.command is None:
        parser.print_help()
        return
    if args.help:
        remaining.append("--help")
    if args.run_dir:
        os.environ["DATAX_RUN_DIR"] = str(Path(args.run_dir).expanduser().resolve())
    if args.command == "reproduce":
        reproduce(remaining)
    else:
        invoke(args.command, remaining)


if __name__ == "__main__":
    main()
