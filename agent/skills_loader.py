"""Skill loader tools for the Leave Manager agent.

A *skill* is a folder under ``skills/`` containing a ``SKILL.md`` (frontmatter
with ``name`` + ``description``, then step-by-step instructions telling the agent
how to do the job) plus any files the skill needs.

Only name + description are cheap to read; the agent loads a skill's full
instructions on demand via ``load_skill`` (progressive disclosure).
"""

from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent / "skills"


def _parse_frontmatter(text: str) -> dict:
    """Parse the simple ``key: value`` frontmatter block at the top of a SKILL.md."""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    meta = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta


def _skill_dirs() -> list:
    if not SKILLS_DIR.is_dir():
        return []
    return sorted(p for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file())


def list_skills() -> str:
    """List the available skills (name + description).

    Call this first to decide which skill is relevant to the user's request, then
    call load_skill(name) to read that skill's full instructions before acting.
    """
    lines = []
    for directory in _skill_dirs():
        meta = _parse_frontmatter((directory / "SKILL.md").read_text(encoding="utf-8"))
        lines.append(f"- {meta.get('name', directory.name)}: {meta.get('description', '')}")
    if not lines:
        return "No skills available."
    return "Available skills:\n" + "\n".join(lines)


def load_skill(name: str, path: str = "") -> str:
    """Load a skill's instructions, or one of the skill's bundled files.

    Call this after list_skills() identified the relevant skill. Leave `path` empty
    to get the SKILL.md instructions (how to do the job). Set `path` to a bundled
    file, for example 'references/policy.md', to read that file instead.
    """
    root = SKILLS_DIR.resolve()
    target = (SKILLS_DIR / name).resolve()
    if not str(target).startswith(str(root)) or not target.is_dir():
        return f"Unknown skill: {name}"

    if path:
        file_path = (target / path).resolve()
        if not str(file_path).startswith(str(target)) or not file_path.is_file():
            return f"File not found in skill '{name}': {path}"
        return file_path.read_text(encoding="utf-8")

    skill_md = target / "SKILL.md"
    if not skill_md.is_file():
        return f"Unknown skill: {name}"

    body = skill_md.read_text(encoding="utf-8")
    bundled = sorted(
        p.relative_to(target).as_posix()
        for p in target.rglob("*")
        if p.is_file() and p.name != "SKILL.md"
    )
    if bundled:
        body += "\n\nBundled files (read with load_skill(name, path)):\n" + "\n".join(
            f"- {f}" for f in bundled
        )
    return body
