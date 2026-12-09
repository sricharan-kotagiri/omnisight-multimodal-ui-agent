"""Strict parsing for visual-audit model output."""

from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_TARGET = re.compile(r"^demo_shop/[A-Za-z0-9_. /-]+$")
_TAILWIND_FIX = re.compile(
    r"^(#[A-Za-z][\w-]*)\s+([A-Za-z0-9_:\[\]%./-]+(?:\s+[A-Za-z0-9_:\[\]%./-]+)*)$"
)
_FORBIDDEN_CSS = (
    "@import",
    "expression(",
    "javascript:",
    "url(",
    "<script",
    "</",
    "behavior:",
)


class ParseError(ValueError):
    """The model response is not an executable visual fix."""


class Region(BaseModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class VisualFinding(BaseModel):
    bug_found: bool
    summary: str
    region: Region | None = None
    evidence: str = ""
    fix_kind: Literal["tailwind", "css"] | None = None
    fix_code: str | None = None
    target_file: str | None = None


class VerifyResult(BaseModel):
    bug_fixed: bool
    summary: str


def extract_json_object(text: str) -> dict:
    if not text or not text.strip():
        raise ParseError("Model response was empty")
    fenced = _FENCE.search(text)
    raw = fenced.group(1) if fenced else None
    if raw is None:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ParseError("No JSON object in model response")
        raw = text[start : end + 1]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ParseError(f"Model JSON could not be parsed: {exc}") from exc
    if not isinstance(data, dict):
        raise ParseError("Model JSON must be an object")
    return data


def validate_fix_code(fix_kind: str, fix_code: str, target_file: str) -> None:
    target = target_file.replace("\\", "/").strip()
    if ".." in target.split("/") or not _TARGET.match(target):
        raise ParseError("target_file must stay inside demo_shop")
    code = fix_code.strip()
    if not code:
        raise ParseError("fix_code is empty")
    if fix_kind == "css":
        if not target.endswith(".css"):
            raise ParseError("A CSS fix must target a .css file in demo_shop")
        lowered = code.lower()
        if any(token in lowered for token in _FORBIDDEN_CSS):
            raise ParseError("CSS fix contains a disallowed construct")
        if "{" not in code or "}" not in code:
            raise ParseError("CSS fix must be a rule block")
        return
    if fix_kind == "tailwind":
        if not target.endswith(".html"):
            raise ParseError("A Tailwind fix must target an .html file in demo_shop")
        if not _TAILWIND_FIX.match(code):
            raise ParseError(
                "Tailwind fix_code must be '#elementId class tokens'"
            )
        return
    raise ParseError("fix_kind must be css or tailwind")


def parse_finding(text: str) -> VisualFinding:
    try:
        finding = VisualFinding.model_validate(extract_json_object(text))
    except ValidationError as exc:
        raise ParseError(f"Finding did not match the schema: {exc}") from exc
    if not finding.bug_found:
        return finding
    if (
        finding.region is None
        or not finding.fix_code
        or not finding.fix_kind
        or not finding.target_file
    ):
        raise ParseError(
            "A bug finding needs region, fix_kind, fix_code, and target_file"
        )
    validate_fix_code(finding.fix_kind, finding.fix_code, finding.target_file)
    return finding


def parse_verification(text: str) -> VerifyResult:
    try:
        return VerifyResult.model_validate(extract_json_object(text))
    except ValidationError as exc:
        raise ParseError(f"Verification did not match the schema: {exc}") from exc
