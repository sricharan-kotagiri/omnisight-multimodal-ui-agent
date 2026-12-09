"""Apply a visual fix, recapture the mobile checkout, and verify it."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path

from ai_self_healing.fix_apply import UnsafeFix, apply_finding, copy_shop
from ai_self_healing.image_crop import crop_image
from ai_self_healing.navigator import capture_checkout
from ai_self_healing.visual_audit import audit_screenshot, revise_fix, verify_fix
from ai_self_healing.vlm.parse import ParseError, VisualFinding
from ai_self_healing.vlm.providers import VisionProvider

MAX_ATTEMPTS = 2


@dataclass
class HealOutcome:
    status: str
    message: str
    finding: dict | None = None
    proposed_code: str | None = None
    patch: str | None = None
    before_screenshot: str | None = None
    after_screenshot: str | None = None
    attempts: int = 0
    changed_files: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "message": self.message,
            "findings": [self.finding] if self.finding else [],
            "proposed_code": self.proposed_code,
            "patch": self.patch,
            "before_screenshot": self.before_screenshot,
            "after_screenshot": self.after_screenshot,
            "attempts": self.attempts,
            "changed_files": self.changed_files,
        }


def run_heal_loop(
    *,
    shop_source: Path,
    work_dir: Path,
    provider: VisionProvider,
    before_screenshot: Path,
    html: str,
    recapture=capture_checkout,
) -> HealOutcome:
    before_name = _relative(work_dir, before_screenshot)
    try:
        finding = audit_screenshot(provider, before_screenshot, html)
    except ParseError as exc:
        return HealOutcome(
            status="needs_human",
            message=str(exc),
            before_screenshot=before_name,
        )
    if not finding.bug_found:
        return HealOutcome(
            status="clean",
            message=finding.summary,
            finding=finding.model_dump(),
            before_screenshot=before_name,
        )

    shop_copy = work_dir / "shop"
    last_message = finding.summary
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            copy_shop(shop_source, shop_copy)
            apply_finding(shop_copy, finding)
        except UnsafeFix as exc:
            return HealOutcome(
                status="needs_human",
                message=str(exc),
                finding=finding.model_dump(),
                proposed_code=finding.fix_code,
                before_screenshot=before_name,
                attempts=attempt,
            )
        after = work_dir / "after-mobile-checkout.png"
        recapture(shop_copy, after)
        cropped = work_dir / f"verify-crop-{attempt}.png"
        crop_image(after, cropped, finding.region)
        try:
            verification = verify_fix(provider, cropped, finding)
        except ParseError as exc:
            return HealOutcome(
                status="needs_human",
                message=str(exc),
                finding=finding.model_dump(),
                proposed_code=finding.fix_code,
                before_screenshot=before_name,
                after_screenshot=_relative(work_dir, after),
                attempts=attempt,
            )
        if verification.bug_fixed:
            files = changed_files(shop_source, shop_copy)
            return HealOutcome(
                status="ready_for_review",
                message=verification.summary,
                finding=finding.model_dump(),
                proposed_code=finding.fix_code,
                patch=make_patch(shop_source, shop_copy),
                before_screenshot=before_name,
                after_screenshot=_relative(work_dir, after),
                attempts=attempt,
                changed_files=files,
            )
        last_message = verification.summary
        if attempt == MAX_ATTEMPTS:
            break
        try:
            finding = revise_fix(provider, cropped, finding)
        except ParseError as exc:
            return HealOutcome(
                status="needs_human",
                message=str(exc),
                finding=finding.model_dump(),
                proposed_code=finding.fix_code,
                before_screenshot=before_name,
                after_screenshot=_relative(work_dir, after),
                attempts=attempt,
            )
        if not finding.bug_found:
            return HealOutcome(
                status="needs_human",
                message="Revision dropped the defect before it was verified",
                before_screenshot=before_name,
                after_screenshot=_relative(work_dir, after),
                attempts=attempt,
            )

    return HealOutcome(
        status="needs_human",
        message=last_message,
        finding=finding.model_dump(),
        proposed_code=finding.fix_code,
        patch=make_patch(shop_source, shop_copy),
        before_screenshot=before_name,
        after_screenshot=_relative(work_dir, after),
        attempts=MAX_ATTEMPTS,
        changed_files={},
    )


def make_patch(original: Path, updated: Path) -> str:
    chunks: list[str] = []
    for path in sorted(path for path in updated.rglob("*") if path.is_file()):
        relative = path.relative_to(updated).as_posix()
        old_path = original / relative
        old_text = old_path.read_text(encoding="utf-8") if old_path.exists() else ""
        new_text = path.read_text(encoding="utf-8")
        if old_text == new_text:
            continue
        chunks.extend(
            difflib.unified_diff(
                old_text.splitlines(True),
                new_text.splitlines(True),
                fromfile=f"a/demo_shop/{relative}",
                tofile=f"b/demo_shop/{relative}",
            )
        )
    return "".join(chunks)


def changed_files(original: Path, updated: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in updated.rglob("*"):
        if not path.is_file() or path.suffix not in {".css", ".html"}:
            continue
        relative = path.relative_to(updated).as_posix()
        old_path = original / relative
        new_text = path.read_text(encoding="utf-8")
        old_text = old_path.read_text(encoding="utf-8") if old_path.exists() else ""
        if new_text != old_text:
            files[f"demo_shop/{relative}"] = new_text
    return files


def _relative(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()
