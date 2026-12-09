"""Open a pull request only when GitHub credentials are configured."""

from __future__ import annotations

import os

from github import GithubException
from github import Github


def github_configured() -> bool:
    return bool(os.getenv("GITHUB_TOKEN") and os.getenv("GITHUB_REPO"))


def open_pull_request(
    *,
    branch: str,
    commit_message: str,
    title: str,
    body: str,
    files: dict[str, str],
) -> dict:
    token = os.getenv("GITHUB_TOKEN", "")
    repo_name = os.getenv("GITHUB_REPO", "")
    if not token or not repo_name:
        return {
            "opened": False,
            "url": None,
            "reason": "GITHUB_TOKEN or GITHUB_REPO is not set",
        }
    if not files:
        return {
            "opened": False,
            "url": None,
            "reason": "There are no shop files to commit",
        }
    repo = Github(token).get_repo(repo_name)
    base = repo.default_branch
    base_sha = repo.get_git_ref(f"heads/{base}").object.sha
    try:
        repo.create_git_ref(ref=f"refs/heads/{branch}", sha=base_sha)
    except GithubException:
        pass
    for path, content in files.items():
        try:
            existing = repo.get_contents(path, ref=branch)
            repo.update_file(
                path,
                commit_message,
                content,
                existing.sha,
                branch=branch,
            )
        except GithubException:
            repo.create_file(path, commit_message, content, branch=branch)
    pull = repo.create_pull(title=title, body=body, head=branch, base=base)
    return {"opened": True, "url": pull.html_url, "reason": None}
