"""nightshift CLI.

  python -m nightshift run --input <file|dir> [--out out] [--mock-llm]
                           [--repo demo/sample-repo] [--check-cmd "make test"]

One run = one trigger handled end to end, unattended. The trace lands in
out/trace.jsonl, the live dashboard in out/monitor.html, and any comment,
patch or NEEDS-HUMAN note in the same folder.
"""
import argparse
import sys

from . import agent


def main(argv=None):
    p = argparse.ArgumentParser(prog="nightshift")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="handle one trigger unattended")
    r.add_argument("--input", required=True, help="event file or directory")
    r.add_argument("--out", default="out")
    r.add_argument("--repo", default="demo/sample-repo")
    r.add_argument("--check-cmd", default=None)
    r.add_argument("--mock-llm", action="store_true",
                   help="offline deterministic diagnosis, no API key needed")
    r.add_argument("--live", action="store_true",
                   help="post to GitHub instead of writing files (needs token)")
    args = p.parse_args(argv)

    if args.cmd == "run":
        return agent.run(args.input, outdir=args.out, repo_dir=args.repo,
                         check_cmd=args.check_cmd, mock_llm=args.mock_llm,
                         live=args.live)
    return 2


if __name__ == "__main__":
    sys.exit(main())
