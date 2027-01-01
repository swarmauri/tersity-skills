from __future__ import annotations

import tempfile
from pathlib import Path

from tersity_skills import __version__
from tersity_skills.cli import install, plugin_root, scan

SKILLS = {
    "count-lines",
    "debug-terse-code",
    "evaluate-code-patterns",
    "measure-codebase",
    "tersify-codebase",
}


def main() -> int:
    root = plugin_root()
    source = Path(__file__).resolve().parents[1]
    assert root.resolve() != source, "expected the installed plugin"
    for manifest in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json"):
        assert (root / manifest).read_bytes() == (source / manifest).read_bytes(), manifest
    for path in (source / "skills").rglob("*"):
        if path.is_file() and path.suffix in {".md", ".py", ".yaml"}:
            relative = path.relative_to(source)
            assert (root / relative).read_bytes() == path.read_bytes(), relative
    assert {path.name for path in (root / "skills").iterdir() if path.is_dir()} == SKILLS
    for command in ("scan", "count-lines"):
        assert scan(["--help"], command) == 0, command
    with tempfile.TemporaryDirectory(prefix="tersity-smoke-") as directory:
        project = Path(directory)
        assert install("all", "project", project, False) == 0
        for destination in (".codex/skills", ".claude/skills", ".agents/skills"):
            assert {path.name for path in (project / destination).iterdir()} == SKILLS
    print(f"installed Python distribution {__version__} passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
