#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The TotalDrop Contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Unit tests for tools/sync_roadmap_kv.py."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from sync_roadmap_kv import (
    RoadmapSyncError,
    _github_get_paginated_json,
    build_roadmap_snapshot,
    content_digest,
    derive_item_status,
    extract_kanban_counts,
    push_to_cloudflare_kv,
    validate_roadmap_snapshot,
)


SAMPLE_CONFIG = {
    "schema": 1,
    "org": "totaldrop-app",
    "main_repo": "totaldrop",
    "project_number": 1,
    "phases": [
        {
            "id": "now",
            "items": [
                {
                    "id": "rm.x1",
                    "default_status": "in_progress",
                    "issues": [{"repo": "totaldrop", "n": 29}],
                },
                {
                    "id": "rm.x4",
                    "default_status": "planned",
                    "issues": [{"repo": "totaldrop", "n": 32}],
                },
            ],
        }
    ],
    "not_planned": [],
    "platforms": [
        {"id": "linux", "repo": "totaldrop-linux", "default_status": "beta", "version_component": "linux"},
        {"id": "windows", "repo": "totaldrop-windows", "default_status": "in_review"},
    ],
}

SAMPLE_VERSIONS = {
    "schema": 1,
    "components": {
        "core": {"version": "0.2.0-beta.6"},
        "android": {"version": "0.4.0-beta.1", "build": 15},
        "linux": {"version": "0.3.0-beta.7"},
        "server": {"version": "0.1.0-beta.1"},
    },
}

SAMPLE_BOARD = {
    "columns": [
        {"name": "Done", "count": 246},
        {"name": "In review", "count": 50},
        {"name": "In progress", "count": 21},
        {"name": "Backlog", "count": 58},
    ]
}


class SyncRoadmapKvTests(unittest.TestCase):
    def test_extract_kanban_counts(self) -> None:
        self.assertEqual(
            extract_kanban_counts(SAMPLE_BOARD),
            {"total": 375, "done": 246, "in_review": 50, "in_progress": 21, "backlog": 58},
        )

    def test_derive_item_status_priority(self) -> None:
        self.assertEqual(derive_item_status({"default_status": "planned"}, [{"state": "closed"}], []), "done")
        self.assertEqual(
            derive_item_status({"default_status": "planned"}, [{"state": "closed"}], [{"state": "ready"}]),
            "in_review",
        )
        self.assertEqual(
            derive_item_status({"default_status": "planned"}, [{"state": "closed"}], [{"state": "draft"}]),
            "in_progress",
        )
        self.assertEqual(
            derive_item_status({"default_status": "planned"}, [{"state": "open"}], [{"state": "ready"}]),
            "in_review",
        )
        self.assertEqual(
            derive_item_status({"default_status": "planned"}, [{"state": "open"}], [{"state": "draft"}]),
            "in_progress",
        )

    def test_milestone_pct_rounds_half_up(self) -> None:
        responses = {
            "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [
                {"number": 1, "open_issues": 7, "closed_issues": 1},
                {"number": 2, "open_issues": 3, "closed_issues": 5},
            ],
            "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [],
        }

        def fake_req(url: str, **_kwargs: object) -> tuple[int, str]:
            self.assertIn(url, responses, f"unexpected URL: {url}")
            return 200, json.dumps(responses[url])

        snap = build_roadmap_snapshot(
            org="totaldrop-app",
            board_snapshot=SAMPLE_BOARD,
            token="test",
            config={"org": "totaldrop-app", "main_repo": "totaldrop", "phases": [], "platforms": []},
            versions_doc=SAMPLE_VERSIONS,
            requester=fake_req,
            now=datetime(2026, 12, 20, 0, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(snap["milestones"]["1"], {"open": 7, "closed": 1, "pct": 13})
        self.assertEqual(snap["milestones"]["2"], {"open": 3, "closed": 5, "pct": 63})

    def test_build_roadmap_snapshot_filters_bots_and_untrusted_prs(self) -> None:
        responses = {
            "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [
                {"number": 1, "open_issues": 3, "closed_issues": 11},
                {"number": 2, "open_issues": 3, "closed_issues": 1},
            ],
            "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [
                {"name": "totaldrop", "archived": False, "open_issues_count": 10},
                {"name": "totaldrop-linux", "archived": False, "open_issues_count": 3},
                {"name": "totaldrop-windows", "archived": False, "open_issues_count": 5},
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100": [
                {
                    "number": 815,
                    "draft": False,
                    "title": "feat(core): PathSocket upgrade (#32)",
                    "body": "Refs #32",
                    "author_association": "OWNER",
                    "user": {"type": "User"},
                },
                {
                    "number": 900,
                    "draft": False,
                    "title": "spam",
                    "body": "Closes #32",
                    "author_association": "NONE",
                    "user": {"type": "User"},
                },
                {
                    "number": 901,
                    "draft": False,
                    "title": "bump deps",
                    "body": "",
                    "author_association": "CONTRIBUTOR",
                    "user": {"type": "Bot"},
                },
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop-linux/pulls?state=open&per_page=100": [],
            "https://api.github.com/repos/totaldrop-app/totaldrop-windows/pulls?state=open&per_page=100": [
                {
                    "number": 9,
                    "draft": True,
                    "title": "feat(windows): draft",
                    "body": "",
                    "author_association": "MEMBER",
                    "user": {"type": "User"},
                }
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/29": {"state": "closed"},
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/32": {"state": "open"},
        }

        def fake_req(url: str, **_kwargs: object) -> tuple[int, str]:
            self.assertIn(url, responses, f"unexpected URL: {url}")
            return 200, json.dumps(responses[url])

        snap = build_roadmap_snapshot(
            org="totaldrop-app",
            board_snapshot=SAMPLE_BOARD,
            token="test",
            config=SAMPLE_CONFIG,
            versions_doc=SAMPLE_VERSIONS,
            requester=fake_req,
            now=datetime(2026, 12, 18, 12, 30, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(validate_roadmap_snapshot(snap, SAMPLE_CONFIG), [])
        self.assertEqual(snap["org_prs"], {"ready": 1, "draft": 1})
        self.assertEqual(snap["items"]["rm.x1"]["status"], "done")
        self.assertEqual(snap["items"]["rm.x4"]["status"], "in_review")
        self.assertEqual(snap["items"]["rm.x4"]["prs"], [{"repo": "totaldrop", "n": 815, "state": "ready"}])
        self.assertEqual(snap["milestones"]["1"], {"open": 3, "closed": 11, "pct": 79})

    def test_validate_rejects_disallowed_repo_and_bad_enum(self) -> None:
        dot_github = {
            "schema": 1,
            "generated_at": "2026-12-18T12:30:00Z",
            "versions": {"core": "0.2.0-beta.6", "android": "0.4.0-beta.1", "linux": "0.3.0-beta.7", "server": "0.1.0-beta.1"},
            "kanban": {"total": 10, "done": 5, "in_review": 2, "in_progress": 1, "backlog": 2},
            "org_prs": {"ready": 1, "draft": 0},
            "milestones": {"1": {"open": 1, "closed": 1, "pct": 50}},
            "items": {"rm.x1": {"status": "in_review", "issues": [{"repo": ".github", "n": 27, "state": "open"}], "prs": [{"repo": ".github", "n": 28, "state": "ready"}]}},
            "platforms": [],
        }
        self.assertEqual(validate_roadmap_snapshot(dot_github, SAMPLE_CONFIG), [])

        bad = {
            "schema": 1,
            "generated_at": "2026-12-18T12:30:00Z",
            "versions": {"core": "0.2.0-beta.6", "android": "0.4.0-beta.1", "linux": "0.3.0-beta.7", "server": "0.1.0-beta.1"},
            "kanban": {"total": 10, "done": 5, "in_review": 2, "in_progress": 1, "backlog": 2},
            "org_prs": {"ready": 1, "draft": 0},
            "milestones": {"1": {"open": 1, "closed": 1, "pct": 50}},
            "items": {"rm.x1": {"status": "<script>", "issues": [{"repo": "../evil", "n": 1, "state": "open"}], "prs": []}},
            "platforms": [],
        }
        errs = validate_roadmap_snapshot(bad, SAMPLE_CONFIG)
        self.assertTrue(any("status invalid" in e for e in errs))
        self.assertTrue(any("issues contains invalid entry" in e for e in errs))

    def test_push_to_cloudflare_kv_skips_when_digest_matches_and_puts_on_diff(self) -> None:
        snap_a = {
            "schema": 1,
            "generated_at": "2026-12-18T12:30:00Z",
            "kanban": {"total": 10, "done": 5},
        }
        snap_same_later = {
            "schema": 1,
            "generated_at": "2026-12-18T12:45:00Z",
            "kanban": {"total": 10, "done": 5},
        }
        self.assertEqual(content_digest(snap_a), content_digest(snap_same_later))

        calls: list[tuple[str, str]] = []

        def fake_cf_unchanged(url: str, *, method: str = "GET", **_kwargs: object) -> tuple[int, str]:
            calls.append((method, url))
            return 200, json.dumps(snap_a)

        acc = "a" * 32
        ns = "b" * 32
        self.assertFalse(
            push_to_cloudflare_kv(snap_same_later, account_id=acc, namespace_id=ns, api_token="tok", requester=fake_cf_unchanged)
        )
        self.assertEqual([c[0] for c in calls], ["GET"])

        calls.clear()

        def fake_cf_changed(url: str, *, method: str = "GET", **_kwargs: object) -> tuple[int, str]:
            calls.append((method, url))
            if method == "GET":
                return 404, ""
            return 200, '{"success":true}'

        self.assertTrue(
            push_to_cloudflare_kv(snap_a, account_id=acc, namespace_id=ns, api_token="tok", requester=fake_cf_changed)
        )
        self.assertEqual([c[0] for c in calls], ["GET", "PUT"])

        with self.assertRaises(RoadmapSyncError):
            push_to_cloudflare_kv(snap_a, account_id="../bad", namespace_id=ns, api_token="tok", requester=fake_cf_changed)

    def test_cli_skips_cleanly_when_board_snapshot_private(self) -> None:
        from sync_roadmap_kv import main

        with tempfile.TemporaryDirectory() as tmp:
            board = Path(tmp) / "project-1-snapshot.json"
            out = Path(tmp) / "roadmap-live.json"
            board.write_text(json.dumps({"skipped_private": True}), encoding="utf-8")
            rc = main(["--board-snapshot", str(board), "--out", str(out), "--push-kv"])
            self.assertEqual(rc, 0)
            self.assertFalse(out.exists())

    def test_extract_pr_issue_refs_prefers_closing_over_refs(self) -> None:
        from sync_roadmap_kv import extract_pr_issue_refs

        self.assertEqual(
            extract_pr_issue_refs(
                "totaldrop",
                {
                    "title": "feat(core): fix transfer (#541)",
                    "body": "Closes #29\nRefs #541\nPart of #99",
                },
            ),
            ["totaldrop#29"],
        )
        self.assertEqual(
            extract_pr_issue_refs(
                "totaldrop",
                {
                    "title": "feat(core): work (#32)",
                    "body": "Refs #541",
                },
            ),
            ["totaldrop#541", "totaldrop#32"],
        )

        self.assertEqual(
            extract_pr_issue_refs(
                "totaldrop",
                {
                    "title": 'Revert "fix #29"',
                    "body": "Refs #32",
                },
            ),
            ["totaldrop#32"],
        )
        huge = "9" * 5000
        self.assertEqual(
            extract_pr_issue_refs(
                "totaldrop",
                {
                    "title": f"feat: huge (#{huge}) (#32)",
                    "body": f"Closes #{huge}\nRefs #{huge}",
                },
            ),
            ["totaldrop#32"],
        )
        self.assertEqual(
            extract_pr_issue_refs(
                "totaldrop",
                {
                    "title": "fix(ui): polish (#12, #34, totaldrop-core#56)",
                    "body": "",
                },
            ),
            ["totaldrop#12", "totaldrop#34", "totaldrop-core#56"],
        )

    def test_build_roadmap_snapshot_skips_unconfigured_repo_pr_attachment(self) -> None:
        responses = {
            "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [],
            "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [
                {"name": "totaldrop", "archived": False, "open_issues_count": 2},
                {"name": "totaldrop-extra-unconfigured", "archived": False, "open_issues_count": 1},
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100": [],
            "https://api.github.com/repos/totaldrop-app/totaldrop-extra-unconfigured/pulls?state=open&per_page=100": [
                {
                    "number": 7,
                    "draft": False,
                    "title": "chore: cross-repo note",
                    "body": "Closes totaldrop-app/totaldrop#32",
                    "author_association": "OWNER",
                    "user": {"type": "User"},
                }
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/29": {"state": "closed"},
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/32": {"state": "open"},
        }

        def fake_req(url: str, **_kwargs: object) -> tuple[int, str]:
            self.assertIn(url, responses, f"unexpected URL: {url}")
            return 200, json.dumps(responses[url])

        snap = build_roadmap_snapshot(
            org="totaldrop-app",
            board_snapshot=SAMPLE_BOARD,
            token="test",
            config=SAMPLE_CONFIG,
            versions_doc=SAMPLE_VERSIONS,
            requester=fake_req,
            now=datetime(2026, 12, 18, 12, 30, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(validate_roadmap_snapshot(snap, SAMPLE_CONFIG), [])
        self.assertEqual(snap["org_prs"], {"ready": 1, "draft": 0})
        self.assertEqual(snap["items"]["rm.x4"]["prs"], [])
        self.assertEqual(snap["items"]["rm.x4"]["status"], "planned")

    def test_build_roadmap_snapshot_paginates_over_100_open_prs(self) -> None:
        page1_prs = [
            {
                "number": idx,
                "draft": False,
                "title": f"feat: pr {idx}",
                "body": "",
                "author_association": "OWNER",
                "user": {"type": "User"},
            }
            for idx in range(1, 101)
        ]
        page2_prs = [
            {
                "number": 101,
                "draft": False,
                "title": "feat: tracked on page 2",
                "body": "Closes #32",
                "author_association": "OWNER",
                "user": {"type": "User"},
            }
        ]
        responses = {
            "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [],
            "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [
                {"name": "totaldrop", "archived": False, "open_issues_count": 105},
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100": page1_prs,
            "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100&page=2": page2_prs,
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/29": {"state": "closed"},
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/32": {"state": "open"},
        }

        def fake_req(url: str, **_kwargs: object) -> tuple[int, str]:
            self.assertIn(url, responses, f"unexpected URL: {url}")
            return 200, json.dumps(responses[url])

        snap = build_roadmap_snapshot(
            org="totaldrop-app",
            board_snapshot=SAMPLE_BOARD,
            token="test",
            config=SAMPLE_CONFIG,
            versions_doc=SAMPLE_VERSIONS,
            requester=fake_req,
            now=datetime(2026, 12, 18, 12, 30, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(snap["org_prs"], {"ready": 101, "draft": 0})
        self.assertEqual(snap["items"]["rm.x4"]["status"], "in_review")
        self.assertEqual(snap["items"]["rm.x4"]["prs"], [{"repo": "totaldrop", "n": 101, "state": "ready"}])

    def test_derive_item_status_respects_done_when_issues_closed_opt_out(self) -> None:
        cfg = {"default_status": "in_progress", "done_when_issues_closed": False}
        self.assertEqual(derive_item_status(cfg, [{"state": "closed"}], []), "in_progress")
        self.assertEqual(derive_item_status(cfg, [{"state": "closed"}], [{"state": "ready"}]), "in_review")
        self.assertEqual(derive_item_status(cfg, [{"state": "closed"}], [{"state": "draft"}]), "in_progress")
        self.assertEqual(
            derive_item_status({"default_status": "planned", "done_when_issues_closed": True}, [{"state": "closed"}], []),
            "done",
        )

    def test_build_roadmap_snapshot_trusts_same_repo_human_pr_and_rejects_untrusted_fork(self) -> None:
        responses = {
            "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [],
            "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [
                {"name": "totaldrop", "archived": False, "open_issues_count": 4},
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100": [
                {
                    "number": 10,
                    "draft": False,
                    "title": "feat: same-repo member private membership",
                    "body": "Refs #32",
                    "author_association": "NONE",
                    "user": {"type": "User"},
                    "head": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                    "base": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                },
                {
                    "number": 11,
                    "draft": False,
                    "title": "spam fork missing assoc",
                    "body": "Closes #32",
                    "user": {"type": "User"},
                    "head": {"repo": {"full_name": "evil/totaldrop"}},
                    "base": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                },
                {
                    "number": 12,
                    "draft": False,
                    "title": "spam fork contributor",
                    "body": "Closes #32",
                    "author_association": "CONTRIBUTOR",
                    "user": {"type": "User"},
                    "head": {"repo": {"full_name": "stranger/totaldrop"}},
                    "base": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                },
                {
                    "number": 13,
                    "draft": True,
                    "title": "feat: same-repo bot skipped",
                    "body": "",
                    "author_association": "NONE",
                    "user": {"type": "Bot"},
                    "head": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                    "base": {"repo": {"full_name": "totaldrop-app/totaldrop"}},
                },
            ],
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/29": {"state": "closed"},
            "https://api.github.com/repos/totaldrop-app/totaldrop/issues/32": {"state": "open"},
        }

        def fake_req(url: str, **_kwargs: object) -> tuple[int, str]:
            self.assertIn(url, responses, f"unexpected URL: {url}")
            return 200, json.dumps(responses[url])

        snap = build_roadmap_snapshot(
            org="totaldrop-app",
            board_snapshot=SAMPLE_BOARD,
            token="test",
            config=SAMPLE_CONFIG,
            versions_doc=SAMPLE_VERSIONS,
            requester=fake_req,
            now=datetime(2026, 12, 18, 12, 30, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(snap["org_prs"], {"ready": 1, "draft": 0})
        self.assertEqual(snap["items"]["rm.x4"]["prs"], [{"repo": "totaldrop", "n": 10, "state": "ready"}])

    def test_cli_skips_on_missing_roadmap_config_404_and_fails_on_500(self) -> None:
        from unittest.mock import patch
        from sync_roadmap_kv import main

        with tempfile.TemporaryDirectory() as tmp:
            board = Path(tmp) / "project-1-snapshot.json"
            out = Path(tmp) / "roadmap-live.json"
            board.write_text(json.dumps(SAMPLE_BOARD), encoding="utf-8")

            with patch("sync_roadmap_kv._http_json", return_value=(404, '{"message":"Not Found"}')):
                rc_404 = main(["--board-snapshot", str(board), "--out", str(out)])
            self.assertEqual(rc_404, 0)
            self.assertFalse(out.exists())

            with patch("sync_roadmap_kv._http_json", return_value=(500, '{"message":"Server Error"}')):
                rc_500 = main(["--board-snapshot", str(board), "--out", str(out)])
            self.assertEqual(rc_500, 1)

            import base64
            responses = {
                "https://api.github.com/repos/totaldrop-app/totaldrop/contents/site/roadmap/config.json?ref=main": {
                    "content": base64.b64encode(json.dumps(SAMPLE_CONFIG).encode("utf-8")).decode("ascii")
                },
                "https://api.github.com/repos/totaldrop-app/totaldrop/contents/versions.json?ref=main": {
                    "content": base64.b64encode(json.dumps(SAMPLE_VERSIONS).encode("utf-8")).decode("ascii")
                },
                "https://api.github.com/repos/totaldrop-app/totaldrop/milestones?state=all&per_page=30": [],
                "https://api.github.com/orgs/totaldrop-app/repos?per_page=100&type=public": [
                    {"name": "totaldrop", "archived": False, "open_issues_count": 2},
                ],
                "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=100": [],
                "https://api.github.com/repos/totaldrop-app/totaldrop/issues/29": {"state": "closed"},
                "https://api.github.com/repos/totaldrop-app/totaldrop/issues/32": {"state": "open"},
            }
            with patch(
                "sync_roadmap_kv._http_json",
                side_effect=lambda url, **_kw: (200, json.dumps(responses[url])),
            ):
                rc_ok = main(["--board-snapshot", str(board), "--out", str(out)])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(out.is_file())

    def test_github_get_paginated_json_fails_closed_when_page_cap_is_full(self) -> None:
        base = "https://api.github.com/repos/totaldrop-app/totaldrop/pulls?state=open&per_page=2"
        calls: list[str] = []

        def always_full(url: str, **_kwargs: object) -> tuple[int, str]:
            calls.append(url)
            return 200, json.dumps([{"n": 1}, {"n": 2}])

        with self.assertRaisesRegex(RoadmapSyncError, "truncated"):
            _github_get_paginated_json(base, "test", per_page=2, requester=always_full, max_pages=3)
        self.assertEqual(len(calls), 3)

        pages = {base: [1, 2], f"{base}&page=2": [3, 4], f"{base}&page=3": []}

        def exact_multiple(url: str, **_kwargs: object) -> tuple[int, str]:
            return 200, json.dumps(pages[url])

        self.assertEqual(
            _github_get_paginated_json(base, "test", per_page=2, requester=exact_multiple, max_pages=3),
            [1, 2, 3, 4],
        )


if __name__ == "__main__":
    unittest.main()
