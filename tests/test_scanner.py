import json
import subprocess
import sys
from pathlib import Path

import pytest

SCANNER = Path("skills/measure-codebase/scripts/tersity_scan.py")


def test_scanner_counts_and_finds_duplicate_blocks(tmp_path: Path) -> None:
    block = "\n".join(f"value_{index} = {index}" for index in range(8))
    (tmp_path / "a.py").write_text(f"# comment\n\n{block}\n", encoding="utf-8")
    (tmp_path / "b.py").write_text(f"{block}\n", encoding="utf-8")
    output = subprocess.run(
        [sys.executable, str(SCANNER), str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(output.stdout)
    assert report["totals"] == {
        "files": 2,
        "loc": 18,
        "blank": 1,
        "comments": 1,
        "sloc": 16,
    }
    assert report["languages"]["Python"]["files"] == 2
    assert report["duplicate_blocks"][0]["estimated_excess_sloc"] >= 8


def test_generated_file_counts_but_is_not_a_duplicate(tmp_path: Path) -> None:
    block = "".join(f"value_{index} = {index}\n" for index in range(8))
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text(block, encoding="utf-8")
    (tmp_path / "copy.py").write_text(f"# @generated\n{block}", encoding="utf-8")

    output = subprocess.run(
        [sys.executable, str(SCANNER), str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(output.stdout)
    assert report["totals"]["files"] == 3
    assert report["totals"]["loc"] == 25
    assert report["totals"]["sloc"] == 24
    assert report["generated_files_excluded_from_patterns"] == ["copy.py"]
    (duplicate,) = report["duplicate_blocks"]
    assert duplicate["occurrences"] == [{"path": "a.py", "line": 1}, {"path": "b.py", "line": 1}]


def test_scanner_excludes_named_directory(tmp_path: Path) -> None:
    included = tmp_path / "src"
    excluded = tmp_path / "generated"
    included.mkdir()
    excluded.mkdir()
    (included / "kept.py").write_text("kept = True\n", encoding="utf-8")
    (excluded / "skip.py").write_text("skip = True\n", encoding="utf-8")
    output = subprocess.run(
        [sys.executable, str(SCANNER), str(tmp_path), "--exclude", "generated"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(output.stdout)["totals"]["files"] == 1


@pytest.mark.parametrize("via_symlink", [False, True])
def test_repeated_scans_exclude_only_the_output_file(tmp_path: Path, via_symlink: bool) -> None:
    (tmp_path / "app.py").write_text("value = 1\n", encoding="utf-8")
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "report.md").write_text("# Project notes\n", encoding="utf-8")
    output = tmp_path / "report.md"
    if via_symlink:
        try:
            output.symlink_to("target.md")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                pytest.skip("Creating symlinks requires Windows privileges")
            raise
    command = [sys.executable, str(SCANNER.resolve()), ".", "--output", "report.md"]

    subprocess.run(command, cwd=tmp_path, check=True)
    first = json.loads(output.read_text(encoding="utf-8"))
    assert first["totals"]["files"] == 2
    assert {item["path"] for item in first["largest_files"]} == {"app.py", "docs/report.md"}

    subprocess.run(command, cwd=tmp_path, check=True)
    assert json.loads(output.read_text(encoding="utf-8")) == first
