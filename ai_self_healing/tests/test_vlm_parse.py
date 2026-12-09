import json

import pytest

from ai_self_healing.vlm.parse import ParseError, parse_finding, parse_verification


FIX = (
    "@media (max-width: 640px) { .checkout-submit { margin-left: 0; } }"
)


def _finding(**overrides):
    payload = {
        "bug_found": True,
        "summary": "Place order sits outside the mobile viewport",
        "region": {"x": 20, "y": 40, "width": 80, "height": 30},
        "evidence": "The button starts past the right edge",
        "fix_kind": "css",
        "fix_code": FIX,
        "target_file": "demo_shop/styles.css",
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_parse_finding_from_fenced_json():
    text = f"The checkout is clipped.\n```json\n{_finding()}\n```"
    finding = parse_finding(text)
    assert finding.bug_found is True
    assert finding.fix_kind == "css"
    assert finding.region.width == 80


def test_parse_finding_rejects_prose_without_json():
    with pytest.raises(ParseError):
        parse_finding("The button looks wrong, please fix the margin.")


def test_parse_finding_rejects_css_that_is_not_a_rule():
    with pytest.raises(ParseError):
        parse_finding(_finding(fix_code="make the button visible"))


def test_parse_finding_rejects_css_urls_and_path_escape():
    with pytest.raises(ParseError):
        parse_finding(
            _finding(fix_code=".a { background: url(https://evil.example/x.png); }")
        )
    with pytest.raises(ParseError):
        parse_finding(_finding(target_file="demo_shop/../../secrets.css"))


def test_parse_tailwind_class_change():
    finding = parse_finding(
        _finding(
            fix_kind="tailwind",
            fix_code="#place-order checkout-submit px-4 py-2",
            target_file="demo_shop/checkout.html",
        )
    )
    assert finding.fix_code.startswith("#place-order")


def test_clean_page_does_not_require_a_fix():
    finding = parse_finding(
        json.dumps({"bug_found": False, "summary": "no visual defect"})
    )
    assert finding.fix_code is None


def test_parse_verification():
    result = parse_verification('{"bug_fixed": false, "summary": "still overlapping"}')
    assert result.bug_fixed is False
