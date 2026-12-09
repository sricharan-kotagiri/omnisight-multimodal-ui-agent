"""CI entrypoint: navigate the shop, audit it, and record the heal result."""

from __future__ import annotations

from pathlib import Path

from ai_self_healing.github_pr import open_pull_request
from ai_self_healing.heal_loop import run_heal_loop
from ai_self_healing.navigator import navigate_shop
from ai_self_healing.run_store import RunNotApprovable, RunStore, public_run
from ai_self_healing.vlm.providers import VisionProvider, get_provider

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_SHOP = REPO_ROOT / "demo_shop"


def execute_build(
    run_id: str,
    store: RunStore,
    provider: VisionProvider | None = None,
) -> dict:
    provider = provider or get_provider()
    run = store.get(run_id)
    run["status"] = "running"
    store.save(run)
    run_dir = store.run_dir(run_id)
    try:
        navigate_shop(run_dir / "capture", DEMO_SHOP)
        before = run_dir / "capture" / "mobile-checkout.png"
        html = (run_dir / "capture" / "mobile-checkout.html").read_text(encoding="utf-8")
        outcome = run_heal_loop(
            shop_source=DEMO_SHOP,
            work_dir=run_dir,
            provider=provider,
            before_screenshot=before,
            html=html,
        )
        run.update(outcome.to_dict())
    except Exception as exc:
        run["status"] = "failed"
        run["error"] = str(exc)
        run["message"] = str(exc)
    store.save(run)
    return public_run(run)


def decide_run(
    store: RunStore,
    run_id: str,
    decision: str,
    pr_opener=open_pull_request,
) -> dict:
    run = store.get(run_id)
    if decision == "reject":
        run["status"] = "rejected"
        run["message"] = "Rejected by a reviewer"
        store.save(run)
        return public_run(run)
    if decision != "approve":
        raise RunNotApprovable("Decision must be approve or reject")
    if run["status"] != "ready_for_review":
        raise RunNotApprovable(
            "A pull request is only opened after the visual check passes"
        )
    files = run.get("changed_files") or {}
    before = run.get("before_screenshot") or ""
    after = run.get("after_screenshot") or ""
    body = (
        "OmniSight verified this visual fix on the mobile checkout.\n\n"
        f"Before: {before}\n"
        f"After: {after}\n\n"
        f"Proposed change:\n```\n{run.get('proposed_code') or ''}\n```\n"
    )
    pull = pr_opener(
        branch=f"omnisight-heal-{run_id}",
        commit_message="Fix mobile checkout layout found by OmniSight",
        title="OmniSight visual fix for checkout",
        body=body,
        files=files,
    )
    run["status"] = "approved"
    run["pr"] = pull
    run["message"] = pull["reason"] or "Pull request opened"
    store.save(run)
    return public_run(run)
