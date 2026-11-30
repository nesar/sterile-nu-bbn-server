"""Backward-compatible alias: the skill loader now lives in tools/meta/skills.py
(generic HEP-KE file). Kept so existing imports (tests, notebooks) keep working."""

from .meta.skills import SKILLS_DIR, parse_frontmatter, skill_files, skill_index, skill_text

__all__ = ["SKILLS_DIR", "parse_frontmatter", "skill_files", "skill_index", "skill_text"]
