"""
GitHub Skill — repos, issues, PRs, Actions, releases, webhooks.

Official SDK: pip install PyGithub  (REST)  OR  pip install gql (GraphQL)
Official MCP: ghcr.io/github/github-mcp-server (Docker — in .mcp.json)
Official Docs: https://docs.github.com/en/rest

Authentication: GitHub Personal Access Token (classic) or Fine-grained PAT
Scopes needed: repo, workflow, read:org (minimum for most operations)
"""
import os
import base64
import httpx
from dotenv import load_dotenv

load_dotenv()

GH_API = "https://api.github.com"


def _gh_headers(token: str = None) -> dict:
    return {
        "Authorization": f"Bearer {token or os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
    }


def _gh_get(path: str, params: dict = None) -> dict | list:
    with httpx.Client(timeout=30) as client:
        r = client.get(f"{GH_API}{path}", headers=_gh_headers(), params=params or {})
        r.raise_for_status()
        return r.json()


def _gh_post(path: str, payload: dict) -> dict:
    with httpx.Client(timeout=30) as client:
        r = client.post(f"{GH_API}{path}", headers=_gh_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def _gh_patch(path: str, payload: dict) -> dict:
    with httpx.Client(timeout=30) as client:
        r = client.patch(f"{GH_API}{path}", headers=_gh_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def _gh_delete(path: str) -> bool:
    with httpx.Client(timeout=30) as client:
        r = client.delete(f"{GH_API}{path}", headers=_gh_headers())
        return r.status_code == 204


# ── Repositories ──────────────────────────────────────────────────────────────

def get_repo(owner: str, repo: str) -> dict:
    return _gh_get(f"/repos/{owner}/{repo}")


def list_repos(org: str = None, user: str = None, visibility: str = "all") -> list[dict]:
    if org:
        return _gh_get(f"/orgs/{org}/repos", {"per_page": 100, "type": "all"})
    return _gh_get(f"/users/{user or 'me'}/repos", {"per_page": 100, "visibility": visibility})


def create_repo(name: str, description: str = "", private: bool = True,
                auto_init: bool = True, gitignore_template: str = None) -> dict:
    payload = {"name": name, "description": description, "private": private, "auto_init": auto_init}
    if gitignore_template:
        payload["gitignore_template"] = gitignore_template
    return _gh_post("/user/repos", payload)


def get_file_contents(owner: str, repo: str, path: str, ref: str = None) -> dict:
    """Get file contents. Returns decoded text in content field."""
    params = {}
    if ref:
        params["ref"] = ref
    data = _gh_get(f"/repos/{owner}/{repo}/contents/{path}", params)
    if isinstance(data, dict) and data.get("encoding") == "base64":
        data["decoded_content"] = base64.b64decode(data["content"]).decode("utf-8")
    return data


def create_or_update_file(owner: str, repo: str, path: str, message: str,
                           content: str, branch: str = "main", sha: str = None) -> dict:
    """
    Create or update a file in a repo.
    sha is required when updating an existing file.
    content will be base64-encoded automatically.
    """
    payload = {
        "message": message,
        "content": base64.b64encode(content.encode()).decode(),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha
    with httpx.Client(timeout=30) as client:
        r = client.put(f"{GH_API}/repos/{owner}/{repo}/contents/{path}",
                       headers=_gh_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def search_code(query: str, owner: str = None, repo: str = None) -> list[dict]:
    """Search code across GitHub. Rate limit: 10 req/min unauthenticated, 30 authenticated."""
    q = query
    if owner and repo:
        q += f" repo:{owner}/{repo}"
    elif owner:
        q += f" user:{owner}"
    data = _gh_get("/search/code", {"q": q, "per_page": 30})
    return data.get("items", [])


# ── Issues ────────────────────────────────────────────────────────────────────

def list_issues(owner: str, repo: str, state: str = "open",
                labels: str = None, assignee: str = None) -> list[dict]:
    params = {"state": state, "per_page": 50}
    if labels:
        params["labels"] = labels
    if assignee:
        params["assignee"] = assignee
    return _gh_get(f"/repos/{owner}/{repo}/issues", params)


def create_issue(owner: str, repo: str, title: str, body: str = "",
                  labels: list[str] = None, assignees: list[str] = None) -> dict:
    payload = {"title": title, "body": body}
    if labels:
        payload["labels"] = labels
    if assignees:
        payload["assignees"] = assignees
    return _gh_post(f"/repos/{owner}/{repo}/issues", payload)


def update_issue(owner: str, repo: str, issue_number: int, **kwargs) -> dict:
    return _gh_patch(f"/repos/{owner}/{repo}/issues/{issue_number}", kwargs)


def add_issue_comment(owner: str, repo: str, issue_number: int, body: str) -> dict:
    return _gh_post(f"/repos/{owner}/{repo}/issues/{issue_number}/comments", {"body": body})


# ── Pull Requests ─────────────────────────────────────────────────────────────

def list_pull_requests(owner: str, repo: str, state: str = "open") -> list[dict]:
    return _gh_get(f"/repos/{owner}/{repo}/pulls", {"state": state, "per_page": 50})


def create_pull_request(owner: str, repo: str, title: str, head: str, base: str,
                         body: str = "", draft: bool = False) -> dict:
    return _gh_post(f"/repos/{owner}/{repo}/pulls", {
        "title": title, "head": head, "base": base, "body": body, "draft": draft
    })


def merge_pull_request(owner: str, repo: str, pr_number: int,
                        merge_method: str = "squash", commit_title: str = None) -> dict:
    payload = {"merge_method": merge_method}
    if commit_title:
        payload["commit_title"] = commit_title
    with httpx.Client(timeout=30) as client:
        r = client.put(f"{GH_API}/repos/{owner}/{repo}/pulls/{pr_number}/merge",
                       headers=_gh_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def add_pr_review(owner: str, repo: str, pr_number: int,
                   event: str, body: str = "") -> dict:
    """event: 'APPROVE' | 'REQUEST_CHANGES' | 'COMMENT'"""
    return _gh_post(f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                    {"event": event, "body": body})


def get_pr_diff(owner: str, repo: str, pr_number: int) -> str:
    """Get the full diff of a pull request."""
    with httpx.Client(timeout=30) as client:
        r = client.get(
            f"{GH_API}/repos/{owner}/{repo}/pulls/{pr_number}",
            headers={**_gh_headers(), "Accept": "application/vnd.github.diff"},
        )
        r.raise_for_status()
        return r.text


# ── GitHub Actions ────────────────────────────────────────────────────────────

def list_workflows(owner: str, repo: str) -> list[dict]:
    data = _gh_get(f"/repos/{owner}/{repo}/actions/workflows")
    return data.get("workflows", [])


def trigger_workflow(owner: str, repo: str, workflow_id: str | int,
                      ref: str = "main", inputs: dict = None) -> bool:
    """Manually trigger a workflow_dispatch workflow."""
    with httpx.Client(timeout=30) as client:
        r = client.post(
            f"{GH_API}/repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches",
            headers=_gh_headers(),
            json={"ref": ref, "inputs": inputs or {}},
        )
        return r.status_code == 204


def get_workflow_runs(owner: str, repo: str, workflow_id: str | int = None,
                       status: str = None, limit: int = 10) -> list[dict]:
    path = f"/repos/{owner}/{repo}/actions/runs"
    if workflow_id:
        path = f"/repos/{owner}/{repo}/actions/workflows/{workflow_id}/runs"
    params = {"per_page": limit}
    if status:
        params["status"] = status
    data = _gh_get(path, params)
    return data.get("workflow_runs", [])


def get_run_logs_url(owner: str, repo: str, run_id: int) -> str:
    """Get download URL for workflow run logs."""
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        r = client.get(f"{GH_API}/repos/{owner}/{repo}/actions/runs/{run_id}/logs",
                       headers=_gh_headers())
        return r.headers.get("location", "")


# ── Releases ──────────────────────────────────────────────────────────────────

def list_releases(owner: str, repo: str) -> list[dict]:
    return _gh_get(f"/repos/{owner}/{repo}/releases", {"per_page": 20})


def create_release(owner: str, repo: str, tag_name: str, name: str, body: str,
                    draft: bool = False, prerelease: bool = False,
                    target_commitish: str = "main") -> dict:
    return _gh_post(f"/repos/{owner}/{repo}/releases", {
        "tag_name": tag_name, "name": name, "body": body,
        "draft": draft, "prerelease": prerelease, "target_commitish": target_commitish,
    })


# ── Webhooks ──────────────────────────────────────────────────────────────────

def create_webhook(owner: str, repo: str, url: str,
                    events: list[str] = None, secret: str = None) -> dict:
    """
    Register a webhook for a repo.
    events: ['push', 'pull_request', 'issues', 'release', 'workflow_run', ...]
    """
    config = {"url": url, "content_type": "json"}
    if secret:
        config["secret"] = secret
    return _gh_post(f"/repos/{owner}/{repo}/hooks", {
        "name": "web",
        "active": True,
        "events": events or ["push", "pull_request"],
        "config": config,
    })


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify GitHub webhook HMAC-SHA256 signature. Always verify before processing."""
    import hmac, hashlib
    expected = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


# ── Teams & Org ───────────────────────────────────────────────────────────────

def list_org_members(org: str) -> list[dict]:
    return _gh_get(f"/orgs/{org}/members", {"per_page": 100})


def add_collaborator(owner: str, repo: str, username: str,
                      permission: str = "push") -> dict:
    """permission: 'pull' | 'push' | 'maintain' | 'triage' | 'admin'"""
    with httpx.Client(timeout=30) as client:
        r = client.put(
            f"{GH_API}/repos/{owner}/{repo}/collaborators/{username}",
            headers=_gh_headers(), json={"permission": permission},
        )
        r.raise_for_status()
        return r.json() if r.status_code != 204 else {"status": "added"}
