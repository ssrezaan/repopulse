#!/usr/bin/env python3
"""Turn a local Git history into one private, portable HTML report."""

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import random
import subprocess
import sys

VERSION = "1.0.0"


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True,
        encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed")
    return result.stdout


def analyze(repo, days=90, today=None):
    """Read HEAD's non-merge history, using committer dates in UTC."""
    today = today or datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    repo = Path(repo).resolve()
    root = Path(git(repo, "rev-parse", "--show-toplevel").strip())
    commits = []
    # A valid repository may not have its first commit yet.
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
                          capture_output=True, check=False)
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip() if head.returncode == 0 else git(
        root, "symbolic-ref", "--short", "HEAD").strip()
    if head.returncode == 0:
        # NUL-delimited numstat preserves tabs, newlines and Unicode in paths.
        # Disabling rename detection counts old/new paths independently.
        # Filter before diffing, while preserving ancestors with out-of-order dates.
        raw = git(root, "log", "--no-merges", "--no-renames", "--numstat", "-z",
                  f"--since-as-filter={start.isoformat()}T00:00:00+00:00",
                  f"--until={today.isoformat()}T23:59:59+00:00",
                  "--format=%x00COMMIT%x00%H%x00%an%x00%cI%x00%s", "HEAD", "--")
        tokens = raw.split("\0")
        current = None
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if token == "COMMIT":
                sha, author, stamp, subject = tokens[i + 1:i + 5]
                day = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc).date()
                current = None
                if start <= day <= today:
                    current = dict(hash=sha, author=author, date=day.isoformat(),
                                   subject=subject, files=[], added=0, deleted=0)
                    commits.append(current)
                i += 5
                continue
            if current and token.strip("\n"):
                parts = token.lstrip("\n").split("\t", 2)
                if len(parts) == 3:
                    added, deleted, path = parts
                    binary = added == "-" or deleted == "-"
                    a, d = (0, 0) if binary else (int(added), int(deleted))
                    current["files"].append(dict(path=path, added=a, deleted=d, binary=binary))
                    current["added"] += a
                    current["deleted"] += d
            i += 1
    commits.sort(key=lambda c: c["date"], reverse=True)
    return dict(name=root.name, branch=branch, days=days, start=start.isoformat(),
                end=today.isoformat(), demo=False, commits=commits)


def demo_data():
    """Deterministic, fictional activity; never fabricates real Git commits."""
    rng = random.Random(42)
    end = date(2026, 12, 1)
    paths = ["src/api/routes.py", "src/components/Board.tsx", "src/core/engine.py",
             "tests/test_engine.py", "src/styles/tokens.css", "README.md",
             "src/lib/cache.py", ".github/workflows/ci.yml"]
    subjects = ["feat: add keyboard navigation", "fix: handle empty search results",
                "perf: cache repeated queries", "test: cover offline recovery",
                "docs: clarify setup instructions", "refactor: simplify board state",
                "feat: export filtered results", "fix: preserve Unicode filenames"]
    commits = []
    for offset in range(90):
        day = end - timedelta(days=offset)
        count = rng.choices([0, 1, 2, 3, 5], [2, 4, 5, 3, 1])[0]
        if day.weekday() >= 5:
            count = min(count, 1)
        for n in range(count):
            files = [dict(path=p, added=rng.randint(2, 95), deleted=rng.randint(0, 32), binary=False)
                     for p in rng.sample(paths, rng.randint(1, 3))]
            commits.append(dict(hash=f"{rng.getrandbits(160):040x}", author=rng.choice(
                ["Alex Chen", "Alex Chen", "Sam Rivera", "Mali Tan"]),
                date=day.isoformat(), subject=rng.choice(subjects), files=files,
                added=sum(f["added"] for f in files), deleted=sum(f["deleted"] for f in files)))
    return dict(name="orbit-workspace", branch="main", days=90,
                start=(end - timedelta(days=89)).isoformat(), end=end.isoformat(),
                demo=True, commits=commits)


def render(data):
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    # Prevent repository-controlled text from terminating the JSON script element.
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c").replace(
        ">", "\\u003e").replace("&", "\\u0026")
    return template.replace("__REPOPULSE_DATA__", payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", default=".", help="Local Git repository (default: .)")
    parser.add_argument("--days", type=int, default=90, help="UTC calendar days, 1–3650 (default: 90)")
    parser.add_argument("-o", "--output", type=Path, default=Path("repopulse-report.html"))
    parser.add_argument("--json", action="store_true", help="Write JSON instead of HTML")
    parser.add_argument("--demo", action="store_true", help="Use clearly labeled fictional data")
    parser.add_argument("--force", action="store_true", help="Replace an existing output file")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    if not 1 <= args.days <= 3650:
        parser.error("--days must be between 1 and 3650")
    try:
        data = demo_data() if args.demo else analyze(args.repo, args.days)
        content = json.dumps(data, ensure_ascii=False, indent=2) if args.json else render(data)
        with args.output.open("w" if args.force else "x", encoding="utf-8") as report:
            report.write(content)
        print(f"RepoPulse: {len(data['commits'])} commits -> {args.output.resolve()}")
        return 0
    except (OSError, ValueError) as error:
        print(f"RepoPulse: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
