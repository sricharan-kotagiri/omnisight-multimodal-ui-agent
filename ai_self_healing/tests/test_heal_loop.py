import json
from pathlib import Path

import pytest
from PIL import Image

from ai_self_healing.heal_loop import run_heal_loop
from ai_self_healing.pipeline import DEMO_SHOP, decide_run
from ai_self_healing.run_store import RunNotApprovable, RunStore
from ai_self_healing.vlm.providers import ScriptedVisionProvider

FIX = (
    "@media (max-width: 640px) {\n"
    "  .price-label, .price-value { position: static; }\n"
    "  .checkout-submit { margin-left: 0; }\n"
    "}"
)


def _finding() -> str:
    return json.dumps(
        {
            "bug_found": True,
            "summary": "Place order is outside the mobile viewport",
            "region": {"x": 10, "y": 10, "width": 40, "height": 20},
            "evidence": "Button border starts past 390px",
            "fix_kind": "css",
            "fix_code": FIX,
            "target_file": "demo_shop/styles.css",
        }
    )


def _verify(fixed: bool) -> str:
    return json.dumps(
        {
            "bug_fixed": fixed,
            "summary": "layout is inside the viewport" if fixed else "still clipped",
        }
    )


def _png(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (400, 800), "white").save(path)


def _recapture(shop_dir: Path, dest: Path) -> None:
    assert (shop_dir / "styles.css").is_file()
    _png(dest)


def test_failed_verification_does_not_open_a_pull_request(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPO", raising=False)
    work = tmp_path / "work"
    before = work / "capture" / "mobile-checkout.png"
    _png(before)
    provider = ScriptedVisionProvider(
        [_finding(), _verify(False), _finding(), _verify(False)]
    )
    outcome = run_heal_loop(
        shop_source=DEMO_SHOP,
        work_dir=work,
        provider=provider,
        before_screenshot=before,
        html="<main>Checkout</main>",
        recapture=_recapture,
    )
    assert outcome.status == "needs_human"
    assert outcome.attempts == 2
    assert outcome.changed_files == {}

    store = RunStore(tmp_path / "runs")
    run = store.create("abc123", "http://shop.local")
    run.update(outcome.to_dict())
    store.save(run)
    calls = []

    def opener(**kwargs):
        calls.append(kwargs)
        return {"opened": True, "url": "https://example.invalid/pr/1", "reason": None}

    with pytest.raises(RunNotApprovable):
        decide_run(store, run["id"], "approve", pr_opener=opener)
    assert calls == []


def test_verified_fix_is_ready_and_skips_github_without_credentials(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPO", raising=False)
    work = tmp_path / "work"
    before = work / "capture" / "mobile-checkout.png"
    _png(before)
    outcome = run_heal_loop(
        shop_source=DEMO_SHOP,
        work_dir=work,
        provider=ScriptedVisionProvider([_finding(), _verify(True)]),
        before_screenshot=before,
        html="<main>Checkout</main>",
        recapture=_recapture,
    )
    assert outcome.status == "ready_for_review"
    assert "margin-left: 0" in (outcome.patch or "")
    assert "demo_shop/styles.css" in outcome.changed_files
    original = (DEMO_SHOP / "styles.css").read_text(encoding="utf-8")
    assert "margin-left: 460px" in original

    store = RunStore(tmp_path / "runs")
    run = store.create("def456", "http://shop.local")
    run.update(outcome.to_dict())
    store.save(run)
    reviewed = decide_run(store, run["id"], "approve")
    assert reviewed["status"] == "approved"
    assert reviewed["pr"]["opened"] is False
    assert "not set" in reviewed["pr"]["reason"]
