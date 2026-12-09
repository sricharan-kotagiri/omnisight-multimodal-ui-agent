from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from ai_self_healing.pipeline import decide_run, execute_build
from ai_self_healing.run_store import RunNotApprovable, RunNotFound, RunStore, public_run
from api.models.schemas import BuildEvent, ReviewDecision

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STORE = RunStore(REPO_ROOT / "runs")
_ARTIFACTS = {".png", ".html", ".diff", ".css"}

app = FastAPI(
    title="OmniSight AI Self-Healing API",
    description="Visual QA, self-healing checkout fixes, and review",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_store() -> RunStore:
    return DEFAULT_STORE


@app.get("/")
async def home():
    return {
        "message": "OmniSight AI Self-Healing API is running!",
        "status": "active",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
    }


@app.post("/webhooks/build")
def receive_build(event: BuildEvent, store: RunStore = Depends(get_store)):
    run = store.create(event.commit, event.shop_url)
    return execute_build(run["id"], store)


@app.get("/runs")
def list_runs(store: RunStore = Depends(get_store)):
    return [public_run(run) for run in store.list_runs()]


@app.get("/runs/{run_id}")
def get_run(run_id: str, store: RunStore = Depends(get_store)):
    try:
        return public_run(store.get(run_id))
    except RunNotFound:
        raise HTTPException(status_code=404, detail="Run not found") from None


@app.post("/runs/{run_id}/decision")
def review_run(
    run_id: str,
    body: ReviewDecision,
    store: RunStore = Depends(get_store),
):
    try:
        return decide_run(store, run_id, body.decision)
    except RunNotFound:
        raise HTTPException(status_code=404, detail="Run not found") from None
    except RunNotApprovable as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@app.get("/runs/{run_id}/artifacts/{artifact_path:path}")
def run_artifact(
    run_id: str,
    artifact_path: str,
    store: RunStore = Depends(get_store),
):
    try:
        root = store.run_dir(run_id)
    except RunNotFound:
        raise HTTPException(status_code=404, detail="Run not found") from None
    path = (root / artifact_path).resolve()
    if (
        not path.is_relative_to(root)
        or not path.is_file()
        or path.suffix.lower() not in _ARTIFACTS
    ):
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(path)
