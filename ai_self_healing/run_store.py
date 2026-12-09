"""JSON run records for the visual QA pipeline."""

from __future__ import annotations

import json
import uuid
from pathlib import Path


class RunNotFound(KeyError):
    pass


class RunNotApprovable(ValueError):
    pass


class RunStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        path = (self.root / run_id).resolve()
        if path.parent != self.root.resolve() or not run_id or ".." in run_id:
            raise RunNotFound(run_id)
        return path

    def create(self, commit: str, shop_url: str) -> dict:
        run_id = uuid.uuid4().hex[:12]
        run = {
            "id": run_id,
            "commit": commit,
            "shop_url": shop_url,
            "status": "queued",
            "message": "",
            "findings": [],
            "proposed_code": None,
            "patch": None,
            "before_screenshot": None,
            "after_screenshot": None,
            "attempts": 0,
            "changed_files": {},
            "pr": {"opened": False, "url": None, "reason": None},
            "error": None,
        }
        self.run_dir(run_id).mkdir(parents=True, exist_ok=True)
        self.save(run)
        return run

    def save(self, run: dict) -> None:
        path = self.run_dir(run["id"]) / "run.json"
        path.write_text(json.dumps(run, indent=2), encoding="utf-8")

    def get(self, run_id: str) -> dict:
        path = self.run_dir(run_id) / "run.json"
        if not path.is_file():
            raise RunNotFound(run_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def list_runs(self) -> list[dict]:
        runs = []
        for path in self.root.iterdir():
            record = path / "run.json"
            if record.is_file():
                runs.append(json.loads(record.read_text(encoding="utf-8")))
        return sorted(runs, key=lambda item: item["id"], reverse=True)


def public_run(run: dict) -> dict:
    hidden = dict(run)
    hidden.pop("changed_files", None)
    return hidden
