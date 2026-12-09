"""Apply a CSS or Tailwind class change to a copy of the demo shop."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from ai_self_healing.vlm.parse import ParseError, VisualFinding, validate_fix_code

_START = "/* OMNISIGHT_FIX_START */"
_END = "/* OMNISIGHT_FIX_END */"
_CLASS = re.compile(r'\sclass="[^"]*"')


class UnsafeFix(ValueError):
    """The proposed edit is not a CSS or Tailwind change inside the shop."""


def shop_target(shop_root: Path, target_file: str) -> Path:
    relative = target_file.replace("\\", "/").strip()
    if relative.startswith("demo_shop/"):
        relative = relative[len("demo_shop/") :]
    parts = Path(relative).parts
    if not relative or ".." in parts or Path(relative).is_absolute():
        raise UnsafeFix("target_file must stay inside demo_shop")
    path = (shop_root / relative).resolve()
    root = shop_root.resolve()
    if not path.is_relative_to(root):
        raise UnsafeFix("target_file escapes the shop copy")
    if path.suffix not in {".css", ".html"}:
        raise UnsafeFix("Only .css and .html shop files can be changed")
    if not path.is_file():
        raise UnsafeFix(f"Shop file does not exist: {relative}")
    return path


def copy_shop(source: Path, dest: Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)
    return dest


def _css_body(fix_code: str) -> str:
    body = fix_code.strip()
    if body.startswith(_START):
        body = body[len(_START) :].strip()
    if body.endswith(_END):
        body = body[: -len(_END)].strip()
    return body


def _apply_css(path: Path, fix_code: str) -> None:
    original = path.read_text(encoding="utf-8")
    if _START not in original or _END not in original:
        raise UnsafeFix("CSS file has no OmniSight fix markers")
    start = original.index(_START)
    end = original.index(_END, start)
    if end < start:
        raise UnsafeFix("CSS fix markers are out of order")
    replacement = f"{_START}\n{_css_body(fix_code)}\n"
    updated = original[:start] + replacement + original[end:]
    path.write_text(updated, encoding="utf-8")


def _apply_tailwind(path: Path, fix_code: str) -> None:
    element_id, classes = fix_code.strip().split(maxsplit=1)
    element_id = element_id[1:]
    html = path.read_text(encoding="utf-8")
    pattern = re.compile(
        rf'(<[^>]*\bid="{re.escape(element_id)}"[^>]*)(>)',
        re.IGNORECASE,
    )
    match = pattern.search(html)
    if match is None:
        raise UnsafeFix(f"No element with id {element_id}")
    tag = match.group(1)
    tag = _CLASS.sub("", tag)
    tag = f'{tag} class="{classes}"'
    updated = html[: match.start()] + tag + match.group(2) + html[match.end() :]
    if updated == html:
        raise UnsafeFix("Tailwind edit did not change the element")
    path.write_text(updated, encoding="utf-8")


def apply_finding(shop_root: Path, finding: VisualFinding) -> Path:
    if not finding.bug_found or not finding.fix_kind or not finding.fix_code or not finding.target_file:
        raise UnsafeFix("Finding has no applicable fix")
    try:
        validate_fix_code(finding.fix_kind, finding.fix_code, finding.target_file)
    except ParseError as exc:
        raise UnsafeFix(str(exc)) from exc
    path = shop_target(shop_root, finding.target_file)
    if finding.fix_kind == "css":
        _apply_css(path, finding.fix_code)
    else:
        _apply_tailwind(path, finding.fix_code)
    return path
