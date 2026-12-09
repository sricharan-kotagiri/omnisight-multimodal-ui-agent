"""Prompts for the visual audit and the follow-up check."""

from __future__ import annotations

import re
from pathlib import Path

from ai_self_healing.vlm.parse import VisualFinding, VerifyResult, parse_finding, parse_verification
from ai_self_healing.vlm.providers import VisionProvider

_SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)

AUDIT_INSTRUCTIONS = """
You are OmniSight, a visual QA engineer. Look only for these defects:
- an element clipped outside the mobile viewport
- text or controls overlapping each other
- text whose contrast is unreadable

Ignore copy, branding, and anything that is only a matter of taste.
The screenshot is the mobile checkout. The HTML is a trimmed copy of that page.

Return one JSON object and nothing else:
{
  "bug_found": true,
  "summary": "short description",
  "region": {"x": 0, "y": 0, "width": 10, "height": 10},
  "evidence": "what in the screenshot shows the defect",
  "fix_kind": "css",
  "fix_code": "@media (max-width: 640px) { .checkout-submit { margin-left: 0; } }",
  "target_file": "demo_shop/styles.css"
}

If nothing is wrong, return {"bug_found": false, "summary": "no visual defect"}.
When bug_found is true:
- region is pixel bounds of the defect in this screenshot
- fix_kind is "css" or "tailwind"
- a css fix_code is a rule block that replaces the marked block in demo_shop/styles.css
- a tailwind fix_code is "#elementId utility classes" and target_file is an html file
- do not include script, imports, urls, or files outside demo_shop
""".strip()

VERIFY_INSTRUCTIONS = """
You are checking whether one visual defect is gone. The image is a crop of the
mobile checkout after a CSS or Tailwind change. Reply with JSON only:
{"bug_fixed": true, "summary": "what you see now"}
Set bug_fixed to false if the original defect is still visible.
""".strip()


def trimmed_html(html: str, limit: int = 12000) -> str:
    without_scripts = _SCRIPT.sub("", html)
    compact = re.sub(r"\s+", " ", without_scripts).strip()
    return compact[:limit]


def audit_screenshot(
    provider: VisionProvider,
    screenshot: Path,
    html: str,
) -> VisualFinding:
    prompt = f"{AUDIT_INSTRUCTIONS}\n\nHTML:\n{trimmed_html(html)}"
    return parse_finding(provider.complete(prompt, [screenshot]))


def verify_fix(
    provider: VisionProvider,
    cropped_screenshot: Path,
    finding: VisualFinding,
) -> VerifyResult:
    prompt = (
        f"{VERIFY_INSTRUCTIONS}\n\n"
        f"Original defect: {finding.summary}\n"
        f"Evidence: {finding.evidence}"
    )
    return parse_verification(provider.complete(prompt, [cropped_screenshot]))


def revise_fix(
    provider: VisionProvider,
    cropped_screenshot: Path,
    finding: VisualFinding,
) -> VisualFinding:
    prompt = (
        f"{AUDIT_INSTRUCTIONS}\n\n"
        "The previous fix did not remove the defect. Propose a different fix.\n"
        f"Previous summary: {finding.summary}\n"
        f"Previous fix_code: {finding.fix_code}"
    )
    return parse_finding(provider.complete(prompt, [cropped_screenshot]))
