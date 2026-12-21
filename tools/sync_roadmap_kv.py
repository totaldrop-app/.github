#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The TotalDrop Contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Build a strictly whitelisted roadmap-live.json snapshot and optionally sync it to Cloudflare KV."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Callable
import urllib.error
import urllib.request

GITHUB_API = "https://api.github.com"
CLOUDFLARE_API = "https://api.cloudflare.com/client/v4"
KV_KEY = "live_v1"

ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
REPO_RE = re.compile(r"^(?:\.github|[a-z0-9][a-z0-9._-]{0,63})$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[a-z0-9]+(?:\.[a-z0-9]+)*)?$")
CF_HEX_ID_RE = re.compile(r"^[a-f0-9]{32}$")
PRIMARY_LINK_ISSUE_RE = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+"
    r"(?:(?:totaldrop-app/)?([a-z0-9._-]+)#(\d{1,9})|#(\d{1,9}))\b"
)
FALLBACK_LINK_ISSUE_RE = re.compile(
    r"(?i)\b(?:refs?|part\s+of):?\s+"
    r"(?:(?:totaldrop-app/)?([a-z0-9._-]+)#(\d{1,9})|#(\d{1,9}))\b"
)

ALLOWED_ITEM_STATUSES = frozenset({"done", "in_review", "in_progress", "planned", "not_planned"})
ALLOWED_PLATFORM_STATUSES = frozenset(
    {"prod", "beta", "closed_beta", "in_review", "in_progress", "split", "planned", "hold"}
)
ALLOWED_ISSUE_STATES = frozenset({"open", "closed"})
ALLOWED_PR_STATES = frozenset({"ready", "draft", "merged"})
TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})


class RoadmapSyncError(RuntimeError):
    """Raised when roadmap snapshot generation, validation, or KV sync fails."""


class RoadmapConfigNotFoundError(RoadmapSyncError):
    """Raised when site/roadmap/config.json is not yet present on main (HTTP 404)."""


def _is_nonneg_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and 0 <= val <= 1_000_000


def _is_pos_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and 1 <= val <= 1_000_000


def allowed_repos_from_config(config: dict[str, Any]) -> set[str]:
    repos = {
        str(config.get("main_repo") or "totaldrop"),
        ".github",
        "totaldrop-ios-tvos",
        "totaldrop-cli-bsd",
        "totaldrop-formal-fuzz",
        "totaldrop-web-wasm",
    }
    for plat in config.get("platforms") or []:
        if plat.get("repo"):
            repos.add(str(plat["repo"]))
    for phase in config.get("phases") or []:
        for item in phase.get("items") or []:
            if item.get("tracking_repo"):
                repos.add(str(item["tracking_repo"]))
            for iss in item.get("issues") or []:
                if iss.get("repo"):
                    repos.add(str(iss["repo"]))
    for item in config.get("not_planned") or []:
        for iss in item.get("issues") or []:
            if iss.get("repo"):
                repos.add(str(iss["repo"]))
    return repos


def validate_roadmap_snapshot(snap: dict[str, Any], config: dict[str, Any]) -> list[str]:
    """Validate schema v1 roadmap-live.json, rejecting any untrusted strings or bounds errors."""
    errors: list[str] = []
    if not isinstance(snap, dict):
        return ["snapshot must be a JSON object"]
    if snap.get("schema") != 1:
        errors.append(f"schema must be 1, got {snap.get('schema')!r}")
    gen = snap.get("generated_at")
    if not isinstance(gen, str) or not ISO_UTC_RE.match(gen):
        errors.append(f"generated_at must be UTC ISO-8601, got {gen!r}")

    allowed_repos = allowed_repos_from_config(config)
    allowed_items = {
        item["id"]
        for phase in (config.get("phases") or [])
        for item in (phase.get("items") or [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    allowed_plats = {
        plat["id"]
        for plat in (config.get("platforms") or [])
        if isinstance(plat, dict) and isinstance(plat.get("id"), str)
    }

    versions = snap.get("versions")
    if not isinstance(versions, dict):
        errors.append("versions must be an object")
    else:
        for key in ("core", "android", "linux", "server"):
            val = versions.get(key)
            if not isinstance(val, str) or not SEMVER_RE.match(val):
                errors.append(f"versions.{key} invalid semver")
        if "android_build" in versions and not _is_pos_int(versions["android_build"]):
            errors.append("versions.android_build must be a positive integer")

    kanban = snap.get("kanban")
    if not isinstance(kanban, dict):
        errors.append("kanban must be an object")
    else:
        for key in ("total", "done", "in_review", "in_progress", "backlog"):
            if not _is_nonneg_int(kanban.get(key)):
                errors.append(f"kanban.{key} must be a non-negative integer")
        if _is_nonneg_int(kanban.get("done")) and _is_nonneg_int(kanban.get("total")):
            if kanban["done"] > kanban["total"]:
                errors.append("kanban.done cannot exceed kanban.total")

    org_prs = snap.get("org_prs")
    if not isinstance(org_prs, dict):
        errors.append("org_prs must be an object")
    else:
        for key in ("ready", "draft"):
            if not _is_nonneg_int(org_prs.get(key)):
                errors.append(f"org_prs.{key} must be a non-negative integer")

    milestones = snap.get("milestones")
    if not isinstance(milestones, dict):
        errors.append("milestones must be an object")
    else:
        for num, entry in milestones.items():
            if not isinstance(num, str) or not num.isdigit():
                errors.append(f"milestones key {num!r} must be numeric")
            if not isinstance(entry, dict):
                errors.append(f"milestones.{num} must be an object")
                continue
            if not _is_nonneg_int(entry.get("open")):
                errors.append(f"milestones.{num}.open invalid")
            if not _is_nonneg_int(entry.get("closed")):
                errors.append(f"milestones.{num}.closed invalid")
            pct = entry.get("pct")
            if not _is_nonneg_int(pct) or pct > 100:
                errors.append(f"milestones.{num}.pct must be 0..100")

    items = snap.get("items")
    if not isinstance(items, dict):
        errors.append("items must be an object")
    else:
        for item_id, entry in items.items():
            if item_id not in allowed_items:
                errors.append(f"items.{item_id} not in config.json")
            if not isinstance(entry, dict):
                errors.append(f"items.{item_id} must be an object")
                continue
            if entry.get("status") not in ALLOWED_ITEM_STATUSES:
                errors.append(f"items.{item_id}.status invalid")
            for iss in entry.get("issues") or []:
                if (
                    not isinstance(iss, dict)
                    or not isinstance(iss.get("repo"), str)
                    or not REPO_RE.match(iss["repo"])
                    or iss["repo"] not in allowed_repos
                    or not _is_pos_int(iss.get("n"))
                    or iss.get("state") not in ALLOWED_ISSUE_STATES
                ):
                    errors.append(f"items.{item_id}.issues contains invalid entry")
            for pr in entry.get("prs") or []:
                if (
                    not isinstance(pr, dict)
                    or not isinstance(pr.get("repo"), str)
                    or not REPO_RE.match(pr["repo"])
                    or pr["repo"] not in allowed_repos
                    or not _is_pos_int(pr.get("n"))
                    or pr.get("state") not in ALLOWED_PR_STATES
                ):
                    errors.append(f"items.{item_id}.prs contains invalid entry")

    platforms = snap.get("platforms")
    if not isinstance(platforms, list):
        errors.append("platforms must be a list")
    else:
        seen: set[str] = set()
        for plat in platforms:
            if not isinstance(plat, dict):
                errors.append("platform entry must be an object")
                continue
            pid = plat.get("id")
            if pid not in allowed_plats or pid in seen:
                errors.append(f"invalid or duplicate platform id: {pid!r}")
            else:
                seen.add(pid)
            repo = plat.get("repo")
            if not isinstance(repo, str) or not REPO_RE.match(repo) or repo not in allowed_repos:
                errors.append(f"platform {pid} disallowed repo")
            if plat.get("status") not in ALLOWED_PLATFORM_STATUSES:
                errors.append(f"platform {pid} invalid status")
            rel = plat.get("release")
            if rel is not None and (not isinstance(rel, str) or not SEMVER_RE.match(rel)):
                errors.append(f"platform {pid} invalid release")
            if not _is_nonneg_int(plat.get("open_prs")):
                errors.append(f"platform {pid}.open_prs invalid")
            if not _is_nonneg_int(plat.get("open_issues")):
                errors.append(f"platform {pid}.open_issues invalid")

    return errors


def content_digest(snap: dict[str, Any]) -> str:
    """Stable SHA-256 over semantic roadmap state, ignoring generated_at timestamp."""
    clone = {k: v for k, v in snap.items() if k != "generated_at"}
    canonical = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def extract_kanban_counts(board_snapshot: dict[str, Any]) -> dict[str, int]:
    """Compute column totals from project-1-snapshot.json produced by export_project_board.py."""
    counts = {"total": 0, "done": 0, "in_review": 0, "in_progress": 0, "backlog": 0}
    for col in board_snapshot.get("columns") or []:
        name = str(col.get("name") or "").strip().lower()
        cnt = int(col.get("count") or 0)
        if cnt < 0:
            continue
        counts["total"] += cnt
        if name == "done":
            counts["done"] += cnt
        elif name == "in review":
            counts["in_review"] += cnt
        elif name == "in progress":
            counts["in_progress"] += cnt
        else:
            counts["backlog"] += cnt
    return counts


TITLE_PAREN_RE = re.compile(r"\(([^()]*#\d+[^()]*)\)")
PAREN_ISSUE_RE = re.compile(r"(?:(?:totaldrop-app/)?([a-z0-9._-]+))?#(\d{1,9})\b", re.IGNORECASE)


def extract_pr_issue_refs(repo_name: str, pr: dict[str, Any]) -> list[str]:
    """Extract linked issue refs using two-tier precedence matching export_project_board.py.

    1. Primary closing directives (`Closes`/`Fixes`/`Resolves`) take precedence so a
       PR closing `#29` that merely mentions `Refs #541` does not mark `#541` as `in_review`.
    2. Fallback directives (`Refs`/`Part of`) and title `(#N)` markers apply only when
       no primary closing directive is present.
    """
    title = str(pr.get("title") or "")
    body = str(pr.get("body") or "")

    def _collect(pattern: re.Pattern[str], source: str) -> list[str]:
        found: list[str] = []
        seen: set[str] = set()
        for match in pattern.finditer(source):
            repo = (match.group(1) or repo_name).lower()
            num = int(match.group(2) or match.group(3))
            if num > 0:
                ref = f"{repo}#{num}"
                if ref not in seen:
                    seen.add(ref)
                    found.append(ref)
        return found

    primary = _collect(PRIMARY_LINK_ISSUE_RE, body)
    if primary:
        return primary

    fallback = _collect(FALLBACK_LINK_ISSUE_RE, body)
    seen_fb = set(fallback)
    for paren in TITLE_PAREN_RE.finditer(title):
        for match in PAREN_ISSUE_RE.finditer(paren.group(1)):
            repo = (match.group(1) or repo_name).lower()
            num = int(match.group(2))
            if num > 0:
                ref = f"{repo}#{num}"
                if ref not in seen_fb:
                    seen_fb.add(ref)
                    fallback.append(ref)
    return fallback


def derive_item_status(
    item_cfg: dict[str, Any],
    issues: list[dict[str, Any]],
    prs: list[dict[str, Any]],
) -> str:
    if any(p.get("state") == "ready" for p in prs):
        return "in_review"
    if any(p.get("state") == "draft" for p in prs):
        return "in_progress"
    if (
        item_cfg.get("done_when_issues_closed", True) is not False
        and issues
        and all(i.get("state") == "closed" for i in issues)
    ):
        return "done"
    return str(item_cfg.get("default_status") or "planned")


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 30,
) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, err_body
    except urllib.error.URLError as exc:
        raise RoadmapSyncError(f"network error calling {url}: {exc.reason}") from exc


def _github_get_json(
    url: str,
    token: str,
    requester: Callable[..., tuple[int, str]] = _http_json,
    *,
    not_found_error: type[RoadmapSyncError] = RoadmapSyncError,
) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "totaldrop-roadmap-kv-sync/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    status, raw = requester(url, method="GET", headers=headers)
    if status != 200:
        err_cls = not_found_error if status == 404 else RoadmapSyncError
        raise err_cls(f"GitHub API {url} returned HTTP {status}")
    return json.loads(raw)


def _github_get_paginated_json(
    base_url: str,
    token: str,
    *,
    per_page: int,
    requester: Callable[..., tuple[int, str]] = _http_json,
    max_pages: int = 50,
) -> list[Any]:
    """Fetch all pages of a GitHub REST list endpoint, preserving page-1 URL shape.

    Raises RoadmapSyncError when ``max_pages`` pages are all full, because the
    result would otherwise be silently truncated.
    """
    results: list[Any] = []
    sep = "&" if "?" in base_url else "?"
    for page in range(1, max_pages + 1):
        url = base_url if page == 1 else f"{base_url}{sep}page={page}"
        batch = _github_get_json(url, token, requester)
        if not isinstance(batch, list):
            raise RoadmapSyncError(f"GitHub API {url} did not return a JSON list")
        results.extend(batch)
        if len(batch) < per_page:
            return results
    raise RoadmapSyncError(
        f"GitHub API {base_url} still had full pages after {max_pages} pages "
        f"({per_page} per page); refusing to publish a truncated result"
    )


def _github_get_file_json(
    org: str,
    repo: str,
    path: str,
    token: str,
    requester: Callable[..., tuple[int, str]] = _http_json,
    *,
    not_found_error: type[RoadmapSyncError] = RoadmapSyncError,
) -> Any:
    payload = _github_get_json(
        f"{GITHUB_API}/repos/{org}/{repo}/contents/{path}?ref=main",
        token,
        requester,
        not_found_error=not_found_error,
    )
    if not isinstance(payload, dict) or not payload.get("content"):
        raise RoadmapSyncError(f"Missing content for {org}/{repo}/{path}")
    decoded = base64.b64decode(str(payload["content"])).decode("utf-8")
    return json.loads(decoded)


def build_roadmap_snapshot(
    *,
    org: str,
    board_snapshot: dict[str, Any],
    token: str,
    config: dict[str, Any] | None = None,
    versions_doc: dict[str, Any] | None = None,
    requester: Callable[..., tuple[int, str]] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Assemble a validated roadmap-live.json from live GitHub metadata and Project #1 counts."""
    actual_requester = requester if requester is not None else _http_json
    main_repo = str((config or {}).get("main_repo") or "totaldrop")
    if config is None:
        config = _github_get_file_json(
            org,
            main_repo,
            "site/roadmap/config.json",
            token,
            actual_requester,
            not_found_error=RoadmapConfigNotFoundError,
        )
    if versions_doc is None:
        versions_doc = _github_get_file_json(org, main_repo, "versions.json", token, actual_requester)

    main_repo = str(config.get("main_repo") or "totaldrop")
    allowed_repos = allowed_repos_from_config(config)
    comp = versions_doc.get("components") or {}
    versions = {
        "core": str(comp["core"]["version"]),
        "android": str(comp["android"]["version"]),
        "android_build": int(comp["android"]["build"]),
        "linux": str(comp["linux"]["version"]),
        "server": str(comp["server"]["version"]),
    }

    milestones_raw = _github_get_paginated_json(
        f"{GITHUB_API}/repos/{org}/{main_repo}/milestones?state=all&per_page=30",
        token,
        per_page=30,
        requester=actual_requester,
    )
    milestones: dict[str, dict[str, int]] = {}
    for ms in milestones_raw:
        opened = int(ms.get("open_issues") or 0)
        closed = int(ms.get("closed_issues") or 0)
        total = opened + closed
        milestones[str(ms["number"])] = {
            "open": opened,
            "closed": closed,
            "pct": (200 * closed + total) // (2 * total) if total > 0 else 0,
        }

    repos_raw = _github_get_paginated_json(
        f"{GITHUB_API}/orgs/{org}/repos?per_page=100&type=public",
        token,
        per_page=100,
        requester=actual_requester,
    )
    active_repos = [r for r in repos_raw if not r.get("archived")]

    pr_by_issue: dict[str, list[dict[str, Any]]] = {}
    prs_by_repo: dict[str, list[dict[str, Any]]] = {}
    repo_pr_counts: dict[str, int] = {}
    repo_open_issues: dict[str, int] = {}
    org_ready = 0
    org_draft = 0

    for repo_meta in active_repos:
        rname = str(repo_meta["name"])
        prs = _github_get_paginated_json(
            f"{GITHUB_API}/repos/{org}/{rname}/pulls?state=open&per_page=100",
            token,
            per_page=100,
            requester=actual_requester,
        )
        r_count = 0
        repo_pr_list: list[dict[str, Any]] = []
        for pr in prs:
            user = pr.get("user") or {}
            if user.get("type") == "Bot":
                continue
            head_full = str(((pr.get("head") or {}).get("repo") or {}).get("full_name") or "")
            base_full = str(((pr.get("base") or {}).get("repo") or {}).get("full_name") or "")
            same_repo = bool(head_full and base_full and head_full.lower() == base_full.lower())
            assoc = pr.get("author_association")
            if not same_repo and assoc not in TRUSTED_ASSOCIATIONS:
                continue
            st = "draft" if pr.get("draft") else "ready"
            if st == "draft":
                org_draft += 1
            else:
                org_ready += 1
            r_count += 1
            entry = {"repo": rname, "n": int(pr["number"]), "state": st}
            repo_pr_list.append(entry)
            if rname in allowed_repos:
                for ref_key in extract_pr_issue_refs(rname, pr):
                    bucket = pr_by_issue.setdefault(ref_key, [])
                    if not any(x["repo"] == rname and x["n"] == pr["number"] for x in bucket):
                        bucket.append(entry)
        prs_by_repo[rname] = repo_pr_list
        repo_pr_counts[rname] = r_count
        repo_open_issues[rname] = max(0, int(repo_meta.get("open_issues_count") or 0) - len(prs))

    issue_cache: dict[str, str] = {}

    def get_issue_state(rname: str, num: int) -> str:
        key = f"{rname}#{num}"
        if key not in issue_cache:
            data = _github_get_json(f"{GITHUB_API}/repos/{org}/{rname}/issues/{num}", token, actual_requester)
            issue_cache[key] = "closed" if data.get("state") == "closed" else "open"
        return issue_cache[key]

    items: dict[str, dict[str, Any]] = {}
    for phase in config.get("phases") or []:
        for item_cfg in phase.get("items") or []:
            issues: list[dict[str, Any]] = []
            linked_prs: list[dict[str, Any]] = []
            seen_prs: set[str] = set()
            for ref in item_cfg.get("issues") or []:
                st = get_issue_state(str(ref["repo"]), int(ref["n"]))
                issues.append({"repo": str(ref["repo"]), "n": int(ref["n"]), "state": st})
                for pr in pr_by_issue.get(f"{ref['repo']}#{ref['n']}", []):
                    pk = f"{pr['repo']}#{pr['n']}"
                    if pk not in seen_prs:
                        seen_prs.add(pk)
                        linked_prs.append(pr)
            track_repo = item_cfg.get("tracking_repo")
            if track_repo:
                for pr in prs_by_repo.get(str(track_repo), []):
                    pk = f"{pr['repo']}#{pr['n']}"
                    if pk not in seen_prs:
                        seen_prs.add(pk)
                        linked_prs.append(pr)
            linked_prs.sort(key=lambda x: x["n"])
            items[str(item_cfg["id"])] = {
                "status": "done" if phase.get("id") == "done" else derive_item_status(item_cfg, issues, linked_prs),
                "issues": issues,
                "prs": linked_prs,
            }

    platforms = []
    for plat in config.get("platforms") or []:
        vcomp = plat.get("version_component")
        release = versions.get(vcomp) if vcomp and vcomp in versions else None
        rname = str(plat["repo"])
        platforms.append(
            {
                "id": str(plat["id"]),
                "repo": rname,
                "status": str(plat["default_status"]),
                "release": release,
                "open_prs": repo_pr_counts.get(rname, 0),
                "open_issues": repo_open_issues.get(rname, 0),
            }
        )

    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    snap = {
        "schema": 1,
        "generated_at": ts,
        "versions": versions,
        "kanban": extract_kanban_counts(board_snapshot),
        "org_prs": {"ready": org_ready, "draft": org_draft},
        "milestones": milestones,
        "items": items,
        "platforms": platforms,
    }
    errors = validate_roadmap_snapshot(snap, config)
    if errors:
        raise RoadmapSyncError("roadmap snapshot validation failed: " + "; ".join(errors))
    return snap


def push_to_cloudflare_kv(
    snap: dict[str, Any],
    *,
    account_id: str,
    namespace_id: str,
    api_token: str,
    requester: Callable[..., tuple[int, str]] = _http_json,
) -> bool:
    """Push roadmap-live.json to Cloudflare KV only when semantic content changed.

    Returns True if a PUT was performed, False if remote KV already matched.
    """
    if not CF_HEX_ID_RE.match(account_id):
        raise RoadmapSyncError("Invalid CLOUDFLARE_ACCOUNT_ID format (expected 32 hex chars)")
    if not CF_HEX_ID_RE.match(namespace_id):
        raise RoadmapSyncError("Invalid CLOUDFLARE_ROADMAP_KV_NAMESPACE_ID format (expected 32 hex chars)")
    if not api_token:
        raise RoadmapSyncError("CLOUDFLARE_ROADMAP_KV_TOKEN is empty")

    kv_url = f"{CLOUDFLARE_API}/accounts/{account_id}/storage/kv/namespaces/{namespace_id}/values/{KV_KEY}"
    auth_headers = {
        "Authorization": f"Bearer {api_token}",
        "User-Agent": "totaldrop-roadmap-kv-sync/1.0",
    }

    new_digest = content_digest(snap)
    status, existing_raw = requester(kv_url, method="GET", headers=auth_headers)
    if status == 200 and existing_raw:
        try:
            existing_obj = json.loads(existing_raw)
            if isinstance(existing_obj, dict) and content_digest(existing_obj) == new_digest:
                return False
        except json.JSONDecodeError:
            pass
    elif status not in (200, 404):
        raise RoadmapSyncError(f"Cloudflare KV GET failed with HTTP {status}")

    payload_bytes = (json.dumps(snap, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    put_headers = {**auth_headers, "Content-Type": "application/json; charset=utf-8"}
    put_status, _ = requester(kv_url, method="PUT", headers=put_headers, body=payload_bytes)
    if put_status != 200:
        raise RoadmapSyncError(f"Cloudflare KV PUT failed with HTTP {put_status}")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build roadmap-live.json and optionally sync to Cloudflare KV.")
    parser.add_argument("--org", default="totaldrop-app", help="GitHub organization login")
    parser.add_argument("--board-snapshot", required=True, help="Path to project-1-snapshot.json")
    parser.add_argument("--out", required=True, help="Output path for roadmap-live.json")
    parser.add_argument("--push-kv", action="store_true", help="Push to Cloudflare KV when credentials are set")
    args = parser.parse_args(argv)

    board_path = Path(args.board_snapshot)
    if not board_path.is_file():
        print(f"Notice: {board_path} not found (board may be skipped/private); skipping roadmap sync.")
        return 0

    board_snapshot = json.loads(board_path.read_text(encoding="utf-8"))
    if board_snapshot.get("skipped_private"):
        print("Notice: Project board is private; skipping public roadmap-live.json export.")
        return 0

    gh_token = os.environ.get("GH_PUBLIC_TOKEN") or os.environ.get("ORG_PROJECT_TOKEN") or os.environ.get("GH_TOKEN") or ""
    try:
        snap = build_roadmap_snapshot(org=args.org, board_snapshot=board_snapshot, token=gh_token)
    except RoadmapConfigNotFoundError as exc:
        print(f"::notice::{exc}; skipping live roadmap export until totaldrop#885 merges.")
        return 0
    except RoadmapSyncError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(snap, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Exported {out_path} (kanban {snap['kanban']['done']}/{snap['kanban']['total']}, "
        f"PRs {snap['org_prs']['ready']} ready / {snap['org_prs']['draft']} draft)."
    )

    if args.push_kv:
        cf_token = os.environ.get("CLOUDFLARE_ROADMAP_KV_TOKEN", "").strip()
        cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        cf_ns = os.environ.get("CLOUDFLARE_ROADMAP_KV_NAMESPACE_ID", "").strip()
        if not (cf_token and cf_account and cf_ns):
            print("::notice::Cloudflare KV secrets not configured; skipping live roadmap KV push.")
            return 0
        try:
            updated = push_to_cloudflare_kv(
                snap,
                account_id=cf_account,
                namespace_id=cf_ns,
                api_token=cf_token,
            )
        except RoadmapSyncError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print("Updated Cloudflare ROADMAP_KV live_v1." if updated else "Cloudflare ROADMAP_KV live_v1 unchanged; skipped PUT.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
