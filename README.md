# RepoPulse

**Your code has a rhythm. See it.**

Turn a local Git repository into a clean, interactive activity report — with Python's standard library, no accounts, and no runtime dependencies.

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat-square)
![Dependencies: zero](https://img.shields.io/badge/dependencies-zero-3d7557?style=flat-square)
![License: MIT](https://img.shields.io/badge/license-MIT-d34c28?style=flat-square)

![RepoPulse dashboard preview](preview.svg)

## What it does

- Weekly activity chart and a daily contribution heatmap.
- File hotspots ranked by how often each path changes.
- Contributors, additions, deletions, and searchable recent commits.
- 30-day, 90-day, and full-report views; responsive layout and print support.
- A single self-contained HTML file that works offline. No CDN, fonts, analytics, or backend requests.
- Machine-readable JSON export for your own tools.

The source link in the report opens GitHub only when clicked. The README badges load from Shields.io on GitHub; the generated report has no external assets.

## Try it in 30 seconds

Requirements: **Python 3.10+** and **Git 2.37+** on your PATH.

```sh
git clone https://github.com/ssrezaan/repopulse.git
cd repopulse
python repopulse.py --demo -o demo-local.html
```

Open `demo-local.html` in your browser. Or download the included [`demo.html`](demo.html) and open it directly.

The demo is deterministic, explicitly labeled **fictional data**. It does not create commits, change your repository, or represent the author's contribution history.

## Analyze a real repository

```sh
# Report on this repository, last 90 UTC calendar days
python repopulse.py .

# Another repository, last year
python repopulse.py /path/to/project --days 365 -o activity.html

# JSON export
python repopulse.py . --days 30 --json -o report.json

# Intentionally replace a previously generated report
python repopulse.py . --force
```

On Windows, use `py` if that is your Python launcher. Quote paths that contain spaces.

| Flag | Default | Purpose |
| --- | --- | --- |
| `repo` | `.` | Path to a local working tree |
| `--days` | `90` | Calendar days to include, from 1 to 3650 |
| `-o`, `--output` | `repopulse-report.html` | Output filename; parent directory must exist |
| `--json` | Off | Write JSON rather than HTML |
| `--demo` | Off | Use fictional sample data instead of reading Git |
| `--force` | Off | Allow replacing an existing output file |
| `--version` | — | Print the version |

Existing output files are protected unless `--force` is supplied. A failure prints a short error and exits with a nonzero status.

## How the numbers work

RepoPulse reads **non-merge commits reachable from HEAD**, using **committer dates normalized to UTC**. Today and the first day in the selected window are included. Future-dated commits are excluded. Identities are grouped by exact author name, not email; `.mailmap` aliases are not applied. The report includes no author emails or absolute repository paths.

File touches count commits changing a path. Line changes are additions plus deletions, not the current codebase size. Rename detection is disabled, so renaming a file counts as a deletion of the old path and an addition of the new one. Binary files count as touched files with zero textual line changes. Merge resolutions themselves are excluded. Uncommitted changes and other branches outside HEAD's ancestry are not included.

Activity bars group calendar days into seven-day bins starting at the visible range's first day; the last bin may be partial. The heatmap aligns to Monday. Search filters the top-file table by path and recent commits by message, author, or hash; summary totals remain for the whole selected date range.

The HTML and JSON contain commit subjects, author names, and historical file paths. Review them before sharing a report from a private repository. Reports are created on your machine; RepoPulse does not upload them.

**Commit counts are not productivity scores.** Use this to navigate change and start conversations, not rank people.

## Development

```sh
python -m unittest -v
python repopulse.py --demo -o demo.html --force
```

Tests create disposable real Git repositories and cover Unicode paths, binary files, date boundaries, time zones, out-of-order commit dates, renames, empty repositories, merge exclusion, detached HEAD, HTML injection, JSON export, and overwrite protection. CI runs the suite on Linux and Windows with Python 3.10 and 3.12.

```text
repopulse.py       Git reader, CLI, deterministic demo, safe JSON embedding
dashboard.html    Report template, inline CSS and JavaScript
test_repopulse.py  Standard-library integration tests
demo.html         Ready-to-open example, generated from the same template
preview.svg       Static illustration for this README
```

Design choice: a small Python CLI plus a standalone report, so there is no build tool, database, hosted service, or dependency tree to maintain. Git filters the requested UTC date range **before computing file diffs and line statistics**. Older diffs are not generated or loaded into Python. The lightweight commit metadata walk still visits HEAD's ancestry using [`--since-as-filter`](https://git-scm.com/docs/git-log#Documentation/git-log.txt---since-as-filterltdategt), so an old-dated commit cannot hide newer-dated ancestors. Very large selected windows still produce larger reports and use more memory.

## Performance

Measured on the same full-history [CPython snapshot](https://github.com/python/cpython/tree/114f465d12ac5df7a78f021de02b6614d1ae15d4): **134,587 commits**, Windows 11, Ryzen 7 9800X3D, Python 3.12.10 and Git 2.55.0. Times include the CLI and HTML generation; cloning and correctness checks are excluded.

| Window | Report commits | Before | Date filtering before diffs | Python peak RAM, before → after |
| --- | ---: | ---: | ---: | ---: |
| 90 days | 1,597 | 67.42 s | 2.61 s | 290.1 → 25.0 MiB |
| 3650 days | 36,405 | 67.63 s | 35.12 s | 289.9 → 199.4 MiB |

The 90-day repeat also took 2.61 s. All three generated HTML reports were byte-for-byte identical to the original reports. Commit sets matched an independent date selection from Git, and 24 commits per report were checked with `git diff-tree`. RAM is the Python process peak working set, excluding Git subprocesses and the browser. These are measurements on one machine and repository, not universal speed guarantees.

## ภาษาไทย

เครื่องมือสรุปประวัติ Git เป็นแดชบอร์ด เปิดได้แบบออฟไลน์ ดูกราฟกิจกรรม ไฟล์ที่แก้บ่อย และผู้ร่วมพัฒนาได้ มีค้นหาและส่งออก JSON ไม่ต้องสมัครสมาชิกหรือใส่ API key ใช้ `python repopulse.py --demo` เพื่อทดลองก่อน แล้วเปิดไฟล์ `repopulse-report.html`

## License

[MIT](LICENSE) © 2026 ssrezaan
