#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The TotalDrop Contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Unit tests for tools/export_project_board.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from export_project_board import (
    ADD_PROJECT_ITEM_MUTATION,
    LINK_PROJECT_REPO_MUTATION,
    ORG_MEMBERS_QUERY,
    ORG_REPOS_QUERY,
    PROJECT_ITEMS_QUERY,
    PROJECT_META_QUERY,
    REPO_OPEN_ISSUES_QUERY,
    REPO_OPEN_PRS_QUERY,
    UPDATE_PROJECT_STATUS_MUTATION,
    ProjectExportError,
    escape_md_cell,
    extract_pr_linked_issues,
    fetch_project_snapshot,
    is_trusted_pr_author,
    main,
    normalize_repo_key,
    reconcile_project_board,
    render_markdown_summary,
    sanitize_text,
)


class ExportProjectBoardTests(unittest.TestCase):
    def test_sanitize_text_escapes_control_and_bidi_in_single_pass(self) -> None:
        raw = "Fix\\path\x1b[31m\u202eevil\u202c\x00\u2066name\u2069\x85"
        self.assertEqual(
            sanitize_text(raw),
            "Fix\\\\path\\x1b[31m\\u202eevil\\u202c\\x00\\u2066name\\u2069\\x85",
        )
        # Literal backslash sequences in input must not collide with escaped Bidi sequences.
        self.assertEqual(
            escape_md_cell("col1 | a\\b\nline2\u200f"),
            "col1 \\| a\\\\b line2\\u200f",
        )

    def test_extract_pr_linked_issues_two_tier_and_cross_repo_guards(self) -> None:
        # Primary target (#29) suppresses secondary `Refs #541` follow-up mentions.
        pr_with_primary = {
            "title": "feat(android): show send QR code (#29)",
            "body": "Closes #29\nRefs #541 (follow-up privacy update)",
            "closingIssuesReferences": {"nodes": []},
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/totaldrop", pr_with_primary),
            {("totaldrop-app/totaldrop", 29)},
        )

        # Cross-repo reference in title (`totaldrop#30`) must NOT match local `#30`.
        pr_cross_title = {
            "title": "docs(profile): mark web-wasm shelved per totaldrop#30 (#7)",
            "body": "Closes #7",
            "closingIssuesReferences": {"nodes": []},
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/.github", pr_cross_title),
            {("totaldrop-app/.github", 7)},
        )

        # Fallback (`Part of #490` / `Refs #31`) activates when primary is empty.
        pr_fallback = {
            "title": "docs(decisions): translate decision 0016 to English",
            "body": "Part of #490",
            "closingIssuesReferences": {"nodes": []},
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/totaldrop", pr_fallback),
            {("totaldrop-app/totaldrop", 490)},
        )

        # Bare `#N` mentions in PR titles must NOT trigger false-positive issue links.
        pr_revert_title = {
            "title": "revert: undo #12",
            "body": "Reverts earlier change pending investigation.",
            "closingIssuesReferences": {"nodes": []},
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/totaldrop", pr_revert_title),
            set(),
        )
        pr_followup_title = {
            "title": "chore: follow-up to #40",
            "body": "",
            "closingIssuesReferences": {"nodes": []},
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/totaldrop", pr_followup_title),
            set(),
        )

        # GraphQL closingIssuesReferences works for both local and cross-repo issues.
        pr_graphql_refs = {
            "title": "feat: cross-repo fix",
            "body": "Refs #999",
            "closingIssuesReferences": {
                "nodes": [
                    {"number": 42, "repository": {"nameWithOwner": "totaldrop-app/totaldrop-core"}}
                ]
            },
        }
        self.assertEqual(
            extract_pr_linked_issues("totaldrop-app/totaldrop", pr_graphql_refs),
            {("totaldrop-app/totaldrop-core", 42)},
        )

    def test_private_project_fails_closed_without_querying_items(self) -> None:
        calls: list[str] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            calls.append(query)
            self.assertEqual(token, "test-token")
            return {
                "organization": {
                    "projectV2": {
                        "id": "PVT_1",
                        "number": 1,
                        "title": "Secret Internal Board",
                        "shortDescription": "Private",
                        "url": "https://github.com/orgs/totaldrop-app/projects/1",
                        "public": False,
                        "closed": False,
                        "updatedAt": "2026-11-16T10:00:00Z",
                        "views": {"nodes": []},
                        "fields": {"nodes": []},
                    }
                }
            }

        snapshot = fetch_project_snapshot(
            "totaldrop-app",
            1,
            "test-token",
            requester=fake_requester,
            exported_at="2026-11-16T11:00:00Z",
        )
        self.assertEqual(calls, [PROJECT_META_QUERY])
        self.assertTrue(snapshot["skipped_private"])
        self.assertFalse(snapshot["public"])
        self.assertNotIn("title", snapshot)
        md = render_markdown_summary(snapshot)
        self.assertNotIn("Secret Internal Board", md)
        self.assertIn("Private", md)

    def test_pagination_column_ordering_and_markdown_rendering(self) -> None:
        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "id": "PVT_1",
                            "number": 1,
                            "title": "TotalDrop Roadmap",
                            "shortDescription": "Kanban board",
                            "url": "https://github.com/orgs/totaldrop-app/projects/1",
                            "public": True,
                            "closed": False,
                            "updatedAt": "2026-11-16T10:00:00Z",
                            "views": {
                                "nodes": [
                                    {
                                        "number": 1,
                                        "name": "Kanban",
                                        "layout": "BOARD_LAYOUT",
                                        "filter": None,
                                    }
                                ]
                            },
                            "fields": {
                                "nodes": [
                                    {
                                        "__typename": "ProjectV2SingleSelectField",
                                        "id": "PVTSSF_status",
                                        "name": "Status",
                                        "dataType": "SINGLE_SELECT",
                                        "options": [
                                            {"id": "1", "name": "Todo", "description": "", "color": "GRAY"},
                                            {
                                                "id": "2",
                                                "name": "In Progress",
                                                "description": "",
                                                "color": "YELLOW",
                                            },
                                            {"id": "3", "name": "Done", "description": "", "color": "GREEN"},
                                        ],
                                    }
                                ]
                            },
                        }
                    }
                }
            self.assertEqual(query, PROJECT_ITEMS_QUERY)
            if variables.get("after") is None:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": True, "endCursor": "CUR_1"},
                                "nodes": [
                                    {
                                        "id": "ITEM_1",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "In Progress",
                                                    "optionId": "2",
                                                    "field": {"name": "Status"},
                                                },
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "High",
                                                    "optionId": "p1",
                                                    "field": {"name": "Priority"},
                                                },
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_29",
                                            "number": 29,
                                            "title": "Android: scan QR code\u202e",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/29",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": {"title": "Now — November 2026"},
                                            "labels": {"nodes": [{"name": "area: android"}]},
                                            "assignees": {"nodes": [{"login": "ozdil"}]},
                                        },
                                    },
                                    {
                                        "id": "ITEM_ARCHIVED",
                                        "type": "ISSUE",
                                        "isArchived": True,
                                        "createdAt": "2026-10-01T00:00:00Z",
                                        "updatedAt": "2026-10-02T00:00:00Z",
                                        "fieldValues": {"nodes": []},
                                        "content": {"__typename": "DraftIssue", "title": "Old", "body": ""},
                                    },
                                ],
                            }
                        }
                    }
                }
            return {
                "organization": {
                    "projectV2": {
                        "items": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "ITEM_2",
                                    "type": "DRAFT_ISSUE",
                                    "isArchived": False,
                                    "createdAt": "2026-11-10T00:00:00Z",
                                    "updatedAt": "2026-11-12T00:00:00Z",
                                    "fieldValues": {"nodes": []},
                                    "content": {
                                        "__typename": "DraftIssue",
                                        "title": "Triage | unscheduled card",
                                        "body": "Notes",
                                    },
                                }
                            ],
                        }
                    }
                }
            }

        snapshot = fetch_project_snapshot(
            "totaldrop-app",
            1,
            "test-token",
            requester=fake_requester,
            exported_at="2026-11-16T11:00:00Z",
        )
        self.assertEqual(snapshot["active_item_count"], 2)
        self.assertEqual(snapshot["archived_item_count"], 1)
        self.assertEqual(
            [c["name"] for c in snapshot["columns"]],
            ["Todo", "In Progress", "Done", "(No Status)"],
        )
        md = render_markdown_summary(snapshot)
        self.assertIn(
            "| [totaldrop#29](https://github.com/totaldrop-app/totaldrop/issues/29) "
            "| Android: scan QR code\\u202e | OPEN | Now — November 2026 | Priority=High |",
            md,
        )
        self.assertNotIn("\\\\u202e", md)
        self.assertIn("Triage \\| unscheduled card", md)

    def test_reconcile_moves_closed_ready_draft_and_onboards_modular_issues(self) -> None:
        mutations: list[tuple[str, dict]] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "id": "PVT_1",
                            "number": 1,
                            "title": "totaldrop-kanban",
                            "shortDescription": "",
                            "url": "https://github.com/orgs/totaldrop-app/projects/1",
                            "public": True,
                            "closed": False,
                            "updatedAt": "2026-11-16T10:00:00Z",
                            "repositories": {
                                "nodes": [
                                    {"id": "R_MONO", "nameWithOwner": "totaldrop-app/totaldrop"}
                                ]
                            },
                            "views": {"nodes": []},
                            "fields": {
                                "nodes": [
                                    {
                                        "__typename": "ProjectV2SingleSelectField",
                                        "id": "F_STATUS",
                                        "name": "Status",
                                        "dataType": "SINGLE_SELECT",
                                        "options": [
                                            {"id": "OPT_BACKLOG", "name": "Backlog", "description": "", "color": "GRAY"},
                                            {"id": "OPT_READY", "name": "Ready", "description": "", "color": "BLUE"},
                                            {"id": "OPT_PROG", "name": "In progress", "description": "", "color": "YELLOW"},
                                            {"id": "OPT_REV", "name": "In review", "description": "", "color": "PURPLE"},
                                            {"id": "OPT_DONE", "name": "Done", "description": "", "color": "GREEN"},
                                        ],
                                    }
                                ]
                            },
                        }
                    }
                }
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_450",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-10T00:00:00Z",
                                        "updatedAt": "2026-11-16T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "In review",
                                                    "optionId": "OPT_REV",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_450",
                                            "number": 450,
                                            "title": "Low-severity hardenings",
                                            "state": "CLOSED",
                                            "stateReason": "COMPLETED",
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/450",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                    {
                                        "id": "PVTI_32",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_32",
                                            "number": 32,
                                            "title": "Direct path upgrade",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/32",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                    {
                                        "id": "PVTI_31",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_31",
                                            "number": 31,
                                            "title": "Resume transfers",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/31",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                },
                                {
                                    "id": "R_SITE",
                                    "name": "totaldrop-site",
                                    "nameWithOwner": "totaldrop-app/totaldrop-site",
                                    "isPrivate": False,
                                },
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                if variables["name"] == "totaldrop":
                    return {
                        "repository": {
                            "issues": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {"id": "I_31", "number": 31, "title": "Resume transfers"},
                                    {"id": "I_32", "number": 32, "title": "Direct path upgrade"},
                                ],
                            }
                        }
                    }
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "I_SITE_5", "number": 5, "title": "Remove @mstfyrdmc"}],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                if variables["name"] == "totaldrop":
                    return {
                        "repository": {
                            "pullRequests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "number": 546,
                                        "title": "feat: direct upgrade (#32)",
                                        "isDraft": False,
                                        "authorAssociation": "OWNER",
                                        "body": "",
                                        "closingIssuesReferences": {
                                            "nodes": [
                                                {
                                                    "number": 32,
                                                    "repository": {
                                                        "nameWithOwner": "totaldrop-app/totaldrop"
                                                    },
                                                }
                                            ]
                                        },
                                    },
                                    {
                                        "number": 499,
                                        "title": "feat: resume",
                                        "isDraft": True,
                                        "authorAssociation": "OWNER",
                                        "body": "Refs #31",
                                        "closingIssuesReferences": {"nodes": []},
                                    },
                                ],
                            }
                        }
                    }
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "number": 6,
                                    "title": "fix(site): remove Mustafa (#5)",
                                    "isDraft": False,
                                    "authorAssociation": "OWNER",
                                    "body": "Closes #5",
                                    "closingIssuesReferences": {"nodes": []},
                                }
                            ],
                        }
                    }
                }
            if query == LINK_PROJECT_REPO_MUTATION:
                mutations.append(("link_repo", variables))
                return {"linkProjectV2ToRepository": {"repository": {"nameWithOwner": "totaldrop-app/totaldrop-site"}}}
            if query == ADD_PROJECT_ITEM_MUTATION:
                mutations.append(("add", variables))
                return {"addProjectV2ItemById": {"item": {"id": "PVTI_NEW_SITE_5"}}}
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                mutations.append(("update", variables))
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            repo_read_token="public-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["applied_status_update_count"], 3)
        self.assertEqual(result["applied_addition_count"], 1)
        self.assertEqual(result["newly_linked_repositories"], ["totaldrop-app/totaldrop-site"])
        self.assertEqual(
            mutations,
            [
                ("link_repo", {"projectId": "PVT_1", "repositoryId": "R_SITE"}),
                ("update", {"projectId": "PVT_1", "itemId": "PVTI_450", "fieldId": "F_STATUS", "optionId": "OPT_DONE"}),
                ("update", {"projectId": "PVT_1", "itemId": "PVTI_32", "fieldId": "F_STATUS", "optionId": "OPT_REV"}),
                ("update", {"projectId": "PVT_1", "itemId": "PVTI_31", "fieldId": "F_STATUS", "optionId": "OPT_PROG"}),
                ("add", {"projectId": "PVT_1", "contentId": "I_SITE_5"}),
                ("update", {"projectId": "PVT_1", "itemId": "PVTI_NEW_SITE_5", "fieldId": "F_STATUS", "optionId": "OPT_REV"}),
            ],
        )

    def test_reconcile_degrades_cleanly_when_token_is_read_only(self) -> None:
        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "id": "PVT_1",
                            "number": 1,
                            "title": "totaldrop-kanban",
                            "shortDescription": "",
                            "url": "https://github.com/orgs/totaldrop-app/projects/1",
                            "public": True,
                            "closed": False,
                            "updatedAt": "2026-11-16T10:00:00Z",
                            "views": {"nodes": []},
                            "fields": {
                                "nodes": [
                                    {
                                        "__typename": "ProjectV2SingleSelectField",
                                        "id": "F_STATUS",
                                        "name": "Status",
                                        "dataType": "SINGLE_SELECT",
                                        "options": [
                                            {"id": "OPT_BACKLOG", "name": "Backlog", "description": "", "color": "GRAY"},
                                            {"id": "OPT_PROG", "name": "In progress", "description": "", "color": "YELLOW"},
                                            {"id": "OPT_REV", "name": "In review", "description": "", "color": "PURPLE"},
                                            {"id": "OPT_DONE", "name": "Done", "description": "", "color": "GREEN"},
                                        ],
                                    }
                                ]
                            },
                        }
                    }
                }
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"name": ".github", "nameWithOwner": "totaldrop-app/.github"}],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "I_GH_5", "number": 5, "title": "Kanban workflow"}],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            raise ProjectExportError("forbidden", "Resource not accessible by personal access token")

        result = reconcile_project_board("totaldrop-app", 1, "ro-token", requester=fake_requester)
        self.assertEqual(result["status"], "read_only_token")
        self.assertEqual(result["planned_addition_count"], 1)

    def test_missing_project_and_missing_token_error_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(
                os.environ,
                {"ORG_PROJECT_TOKEN": "", "ORG_PROJECT_READ_TOKEN": "", "GH_TOKEN": ""},
                clear=False,
            ):
                rc = main(["--out-dir", tmp])
                self.assertEqual(rc, 1)
                self.assertEqual(list(Path(tmp).iterdir()), [])

        def empty_requester(query: str, variables: dict, token: str) -> dict:
            return {"organization": {"projectV2": None}}

        with self.assertRaises(ProjectExportError) as ctx:
            fetch_project_snapshot("totaldrop-app", 99, "tok", requester=empty_requester)
        self.assertEqual(ctx.exception.code, "project_not_found")

    def test_cli_writes_json_and_markdown_files_for_public_board(self) -> None:
        sample_snapshot = {
            "exported_at": "2026-11-16T11:00:00Z",
            "org": "totaldrop-app",
            "number": 1,
            "title": "TotalDrop Board",
            "short_description": "",
            "url": "https://github.com/orgs/totaldrop-app/projects/1",
            "public": True,
            "closed": False,
            "updated_at": "2026-11-16T10:00:00Z",
            "skipped_private": False,
            "views": [],
            "fields": [],
            "active_item_count": 0,
            "archived_item_count": 0,
            "columns": [{"name": "Todo", "count": 0, "items": []}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            summary_file = Path(tmp) / "summary.md"
            out_dir = Path(tmp) / "out"
            with (
                mock.patch.dict(os.environ, {"ORG_PROJECT_TOKEN": "tok"}, clear=False),
                mock.patch("export_project_board.fetch_project_snapshot", return_value=sample_snapshot),
            ):
                rc = main(["--out-dir", str(out_dir), "--summary-file", str(summary_file)])
            self.assertEqual(rc, 0)
            parsed = json.loads((out_dir / "project-1-snapshot.json").read_text(encoding="utf-8"))
            self.assertEqual(parsed["title"], "TotalDrop Board")
            self.assertIn("# TotalDrop Board", (out_dir / "project-1-snapshot.md").read_text(encoding="utf-8"))
            self.assertIn("# TotalDrop Board", summary_file.read_text(encoding="utf-8"))

    @staticmethod
    def _sample_project_meta(*, is_public: bool = True, linked_repos: list[dict] | None = None) -> dict:
        return {
            "organization": {
                "projectV2": {
                    "id": "PVT_1",
                    "number": 1,
                    "title": "totaldrop-kanban",
                    "shortDescription": "",
                    "url": "https://github.com/orgs/totaldrop-app/projects/1",
                    "public": is_public,
                    "closed": False,
                    "updatedAt": "2026-11-16T10:00:00Z",
                    "repositories": {"nodes": linked_repos or []},
                    "views": {"nodes": []},
                    "fields": {
                        "nodes": [
                            {
                                "__typename": "ProjectV2SingleSelectField",
                                "id": "F_STATUS",
                                "name": "Status",
                                "dataType": "SINGLE_SELECT",
                                "options": [
                                    {"id": "OPT_BACKLOG", "name": "Backlog", "description": "", "color": "GRAY"},
                                    {"id": "OPT_READY", "name": "Ready", "description": "", "color": "BLUE"},
                                    {"id": "OPT_PROG", "name": "In progress", "description": "", "color": "YELLOW"},
                                    {"id": "OPT_REV", "name": "In review", "description": "", "color": "PURPLE"},
                                    {"id": "OPT_DONE", "name": "Done", "description": "", "color": "GREEN"},
                                ],
                            }
                        ]
                    },
                }
            }
        }

    def test_org_repos_query_restricts_to_public_and_skips_private_nodes(self) -> None:
        self.assertIn("privacy: PUBLIC", ORG_REPOS_QUERY)
        self.assertIn("isPrivate", ORG_REPOS_QUERY)

        queried_repos: list[str] = []
        linked_repo_ids: list[str] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(is_public=True)
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_PUB",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                },
                                {
                                    "id": "R_SECRET",
                                    "name": "internal-ops",
                                    "nameWithOwner": "totaldrop-app/internal-ops",
                                    "isPrivate": True,
                                },
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                queried_repos.append(variables["name"])
                return {
                    "repository": {
                        "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                queried_repos.append(variables["name"])
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == LINK_PROJECT_REPO_MUTATION:
                linked_repo_ids.append(variables["repositoryId"])
                return {"linkProjectV2ToRepository": {"repository": {"nameWithOwner": "totaldrop-app/totaldrop"}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(queried_repos, ["totaldrop", "totaldrop"])
        self.assertEqual(linked_repo_ids, ["R_PUB"])
        self.assertEqual(result["newly_linked_repositories"], ["totaldrop-app/totaldrop"])

    def test_reconcile_private_project_fails_closed_before_mutations(self) -> None:
        calls: list[str] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            calls.append(query)
            self.assertEqual(query, PROJECT_META_QUERY)
            return self._sample_project_meta(is_public=False)

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(calls, [PROJECT_META_QUERY])
        self.assertEqual(result["status"], "skipped_private")
        self.assertEqual(result["applied_status_update_count"], 0)
        self.assertEqual(result["applied_addition_count"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            summary_file = Path(tmp) / "summary.md"
            out_dir = Path(tmp) / "out"
            with (
                mock.patch.dict(os.environ, {"ORG_PROJECT_TOKEN": "tok"}, clear=False),
                mock.patch("export_project_board.graphql_request", side_effect=fake_requester),
            ):
                rc = main(
                    ["--reconcile", "--out-dir", str(out_dir), "--summary-file", str(summary_file)]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(out_dir.exists())
            self.assertIn("Snapshot Skipped", summary_file.read_text(encoding="utf-8"))

    def test_reconcile_re_raises_non_forbidden_repo_link_errors(self) -> None:
        def make_requester(link_error_code: str):
            def fake_requester(query: str, variables: dict, token: str) -> dict:
                if query == PROJECT_META_QUERY:
                    return self._sample_project_meta(is_public=True)
                if query == PROJECT_ITEMS_QUERY:
                    return {
                        "organization": {
                            "projectV2": {
                                "items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                            }
                        }
                    }
                if query == ORG_REPOS_QUERY:
                    return {
                        "organization": {
                            "repositories": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "R_1",
                                        "name": "totaldrop",
                                        "nameWithOwner": "totaldrop-app/totaldrop",
                                        "isPrivate": False,
                                    }
                                ],
                            }
                        }
                    }
                if query == REPO_OPEN_ISSUES_QUERY:
                    return {
                        "repository": {
                            "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                        }
                    }
                if query == REPO_OPEN_PRS_QUERY:
                    return {
                        "repository": {
                            "pullRequests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [],
                            }
                        }
                    }
                if query == LINK_PROJECT_REPO_MUTATION:
                    raise ProjectExportError(link_error_code, f"boom: {link_error_code}")
                raise AssertionError(f"Unexpected query: {query}")

            return fake_requester

        with self.assertRaises(ProjectExportError) as ctx:
            reconcile_project_board(
                "totaldrop-app",
                1,
                "write-token",
                post_add_settle_seconds=0.0,
                requester=make_requester("network_error"),
            )
        self.assertEqual(ctx.exception.code, "network_error")

        res = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=make_requester("forbidden"),
        )
        self.assertEqual(res["status"], "applied")
        self.assertIn("boom: forbidden", res["repo_link_warning"])

    def test_reconcile_raises_on_repo_issue_and_pr_pagination_limits(self) -> None:
        for overflow_stage in ("repos", "issues", "prs"):
            with self.subTest(overflow_stage=overflow_stage):
                def fake_requester(query: str, variables: dict, token: str) -> dict:
                    if query == PROJECT_META_QUERY:
                        return self._sample_project_meta(is_public=True)
                    if query == PROJECT_ITEMS_QUERY:
                        return {
                            "organization": {
                                "projectV2": {
                                    "items": {
                                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                                        "nodes": [],
                                    }
                                }
                            }
                        }
                    if query == ORG_REPOS_QUERY:
                        has_next = overflow_stage == "repos"
                        return {
                            "organization": {
                                "repositories": {
                                    "pageInfo": {
                                        "hasNextPage": has_next,
                                        "endCursor": "CUR" if has_next else None,
                                    },
                                    "nodes": [
                                        {
                                            "id": "R_1",
                                            "name": "totaldrop",
                                            "nameWithOwner": "totaldrop-app/totaldrop",
                                            "isPrivate": False,
                                        }
                                    ],
                                }
                            }
                        }
                    if query == REPO_OPEN_ISSUES_QUERY:
                        has_next = overflow_stage == "issues"
                        return {
                            "repository": {
                                "issues": {
                                    "pageInfo": {
                                        "hasNextPage": has_next,
                                        "endCursor": "CUR" if has_next else None,
                                    },
                                    "nodes": [],
                                }
                            }
                        }
                    if query == REPO_OPEN_PRS_QUERY:
                        has_next = overflow_stage == "prs"
                        return {
                            "repository": {
                                "pullRequests": {
                                    "pageInfo": {
                                        "hasNextPage": has_next,
                                        "endCursor": "CUR" if has_next else None,
                                    },
                                    "nodes": [],
                                }
                            }
                        }
                    raise AssertionError(f"Unexpected query: {query}")

                with mock.patch("export_project_board.MAX_REPO_PAGES", 2):
                    with self.assertRaises(ProjectExportError) as ctx:
                        reconcile_project_board(
                            "totaldrop-app",
                            1,
                            "write-token",
                            post_add_settle_seconds=0.0,
                            requester=fake_requester,
                        )
                self.assertEqual(ctx.exception.code, "pagination_limit_exceeded")

    def test_reconcile_moves_unlinked_in_review_issue_back_to_backlog(self) -> None:
        updates: list[dict] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[{"id": "R_MONO", "nameWithOwner": "totaldrop-app/totaldrop"}],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_STALE_REV",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "In review",
                                                    "optionId": "OPT_REV",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_77",
                                            "number": 77,
                                            "title": "PR closed without closing issue",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/77",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                    {
                                        "id": "PVTI_MANUAL_PROG",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "In progress",
                                                    "optionId": "OPT_PROG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_78",
                                            "number": 78,
                                            "title": "Active local work without PR yet",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/78",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "I_77", "number": 77, "title": "PR closed without closing issue"},
                                {"id": "I_78", "number": 78, "title": "Active local work without PR yet"},
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                updates.append(variables)
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(
            updates,
            [
                {
                    "projectId": "PVT_1",
                    "itemId": "PVTI_STALE_REV",
                    "fieldId": "F_STATUS",
                    "optionId": "OPT_BACKLOG",
                }
            ],
        )
        self.assertEqual(
            result["status_updates"],
            [
                {
                    "ref": "totaldrop-app/totaldrop#77",
                    "from": "In review",
                    "to": "Backlog",
                    "reason": "open issue no longer has a linked open PR",
                }
            ],
        )

    def test_reconcile_read_only_token_reports_partial_writes_and_repo_link_warning(self) -> None:
        update_calls = 0

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            nonlocal update_calls
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(is_public=True)
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_1",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_1",
                                            "number": 1,
                                            "title": "Closed item",
                                            "state": "CLOSED",
                                            "stateReason": "COMPLETED",
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/1",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    }
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_1",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "I_2", "number": 2, "title": "New open issue"}],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == LINK_PROJECT_REPO_MUTATION:
                raise ProjectExportError("forbidden", "Cannot link repo")
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                update_calls += 1
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            if query == ADD_PROJECT_ITEM_MUTATION:
                raise ProjectExportError("forbidden", "Cannot add item")
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "partial-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "read_only_token")
        self.assertEqual(update_calls, 1)
        self.assertEqual(len(result["status_updates"]), 1)
        self.assertEqual(result["status_updates"][0]["ref"], "totaldrop-app/totaldrop#1")
        self.assertEqual(result["added_items"], [])
        self.assertEqual(result["repo_link_warning"], "Cannot link repo")

    def test_render_markdown_summary_escapes_title_and_short_description(self) -> None:
        snapshot = {
            "exported_at": "2026-11-16T11:00:00Z",
            "org": "totaldrop-app",
            "number": 1,
            "title": "TotalDrop | Roadmap\nLine2",
            "short_description": "Track | issues\tacross repos",
            "url": "https://github.com/orgs/totaldrop-app/projects/1",
            "public": True,
            "closed": False,
            "updated_at": "2026-11-16T10:00:00Z",
            "skipped_private": False,
            "views": [],
            "fields": [],
            "active_item_count": 0,
            "archived_item_count": 0,
            "columns": [],
        }
        md = render_markdown_summary(snapshot)
        self.assertIn("# TotalDrop \\| Roadmap Line2 (Project #1)", md)
        self.assertIn("- **Description:** Track \\| issues across repos", md)

    def test_reconcile_ignores_untrusted_fork_and_non_member_prs(self) -> None:
        self.assertIn("authorAssociation", REPO_OPEN_PRS_QUERY)
        for trusted in ("OWNER", "MEMBER", "COLLABORATOR", "owner"):
            self.assertTrue(is_trusted_pr_author({"authorAssociation": trusted}))
        for untrusted in (
            "NONE",
            "FIRST_TIMER",
            "FIRST_TIME_CONTRIBUTOR",
            "CONTRIBUTOR",
            "MANNEQUIN",
            "",
            None,
        ):
            self.assertFalse(is_trusted_pr_author({"authorAssociation": untrusted}))

        updates: list[dict] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[{"id": "R_MONO", "nameWithOwner": "totaldrop-app/totaldrop"}],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_10",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_10",
                                            "number": 10,
                                            "title": "Trusted member PR target",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/10",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                    {
                                        "id": "PVTI_11",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_11",
                                            "number": 11,
                                            "title": "Untrusted fork PR target",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/11",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    },
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "number": 100,
                                    "title": "fix: trusted member PR",
                                    "isDraft": False,
                                    "authorAssociation": "MEMBER",
                                    "body": "Closes #10",
                                    "closingIssuesReferences": {"nodes": []},
                                },
                                {
                                    "number": 101,
                                    "title": "spam: untrusted fork PR",
                                    "isDraft": False,
                                    "authorAssociation": "FIRST_TIME_CONTRIBUTOR",
                                    "body": "Closes #11",
                                    "closingIssuesReferences": {"nodes": []},
                                },
                                {
                                    "number": 102,
                                    "title": "draft: untrusted NONE PR",
                                    "isDraft": True,
                                    "authorAssociation": "NONE",
                                    "body": "Refs #11",
                                    "closingIssuesReferences": {"nodes": []},
                                },
                            ],
                        }
                    }
                }
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                updates.append(variables)
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["applied_status_update_count"], 1)
        self.assertEqual(
            updates,
            [
                {
                    "projectId": "PVT_1",
                    "itemId": "PVTI_10",
                    "fieldId": "F_STATUS",
                    "optionId": "OPT_REV",
                }
            ],
        )

    def test_reconcile_moves_open_no_status_to_backlog_and_skips_empty_new_item_id(self) -> None:
        mutations: list[tuple[str, dict]] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[{"id": "R_MONO", "nameWithOwner": "totaldrop-app/totaldrop"}],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_NO_STATUS",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {"nodes": []},
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_55",
                                            "number": 55,
                                            "title": "Tracked open issue without Status",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/55",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    }
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "I_55", "number": 55, "title": "Tracked open issue without Status"},
                                {"id": "I_56", "number": 56, "title": "New issue with empty add response"},
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == ADD_PROJECT_ITEM_MUTATION:
                mutations.append(("add", variables))
                return {"addProjectV2ItemById": {"item": None}}
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                mutations.append(("update", variables))
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["applied_status_update_count"], 1)
        self.assertEqual(result["planned_addition_count"], 1)
        self.assertEqual(result["applied_addition_count"], 0)
        self.assertEqual(result["added_items"], [])
        self.assertEqual(
            result["skipped_additions"],
            [
                {
                    "ref": "totaldrop-app/totaldrop#56",
                    "reason": "addProjectV2ItemById returned an empty item id",
                }
            ],
        )
        self.assertEqual(
            mutations,
            [
                (
                    "update",
                    {
                        "projectId": "PVT_1",
                        "itemId": "PVTI_NO_STATUS",
                        "fieldId": "F_STATUS",
                        "optionId": "OPT_BACKLOG",
                    },
                ),
                ("add", {"projectId": "PVT_1", "contentId": "I_56"}),
            ],
        )

    def test_case_insensitive_repo_key_matching_across_issues_prs_and_linked_repos(self) -> None:
        self.assertEqual(normalize_repo_key("TotalDrop-App/TotalDrop"), "totaldrop-app/totaldrop")
        self.assertEqual(
            extract_pr_linked_issues(
                "TotalDrop-App/TotalDrop",
                {
                    "body": "Closes TotalDrop-App/TotalDrop-Core#42",
                    "closingIssuesReferences": {"nodes": []},
                },
            ),
            {("totaldrop-app/totaldrop-core", 42)},
        )

        mutations: list[tuple[str, dict]] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[{"id": "R_MONO", "nameWithOwner": "TotalDrop-App/TotalDrop"}],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_90",
                                        "type": "ISSUE",
                                        "isArchived": False,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-15T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_90",
                                            "number": 90,
                                            "title": "Mixed-case repo ref",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/90",
                                            "repository": {"nameWithOwner": "TotalDrop-App/TotalDrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    }
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "I_90", "number": 90, "title": "Mixed-case repo ref"}],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "number": 200,
                                    "title": "fix: case-insensitive match",
                                    "isDraft": False,
                                    "authorAssociation": "OWNER",
                                    "body": "Closes TOTALDROP-APP/TOTALDROP#90",
                                    "closingIssuesReferences": {"nodes": []},
                                }
                            ],
                        }
                    }
                }
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                mutations.append(("update", variables))
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["newly_linked_repositories"], [])
        self.assertEqual(result["planned_addition_count"], 0)
        self.assertEqual(result["applied_status_update_count"], 1)
        self.assertEqual(
            mutations,
            [
                (
                    "update",
                    {
                        "projectId": "PVT_1",
                        "itemId": "PVTI_90",
                        "fieldId": "F_STATUS",
                        "optionId": "OPT_REV",
                    },
                )
            ],
        )

    def test_main_export_only_prefers_read_only_token_over_write_token(self) -> None:
        sample_snapshot = {
            "exported_at": "2026-11-16T11:00:00Z",
            "org": "totaldrop-app",
            "number": 1,
            "title": "TotalDrop Board",
            "short_description": "",
            "url": "https://github.com/orgs/totaldrop-app/projects/1",
            "public": True,
            "closed": False,
            "updated_at": "2026-11-16T10:00:00Z",
            "skipped_private": False,
            "views": [],
            "fields": [],
            "active_item_count": 0,
            "archived_item_count": 0,
            "columns": [],
        }
        seen_tokens: list[str] = []

        def fake_fetch(org: str, number: int, token: str, **kwargs: object) -> dict:
            seen_tokens.append(token)
            return sample_snapshot

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "ORG_PROJECT_READ_TOKEN": "ro-project-tok",
                        "ORG_PROJECT_TOKEN": "rw-project-tok",
                        "GH_TOKEN": "",
                    },
                    clear=False,
                ),
                mock.patch("export_project_board.fetch_project_snapshot", side_effect=fake_fetch),
            ):
                rc = main(["--out-dir", tmp])
            self.assertEqual(rc, 0)
            self.assertEqual(seen_tokens, ["ro-project-tok"])

    def test_project_board_workflow_withholds_write_token_on_pr_and_shortens_schedule_retention(
        self,
    ) -> None:
        wf_path = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "project-board.yml"
        text = wf_path.read_text(encoding="utf-8")
        pr_job_idx = text.index("snapshot-pr:")
        pr_job_block = text[pr_job_idx:]
        self.assertNotIn("secrets.ORG_PROJECT_TOKEN", pr_job_block)
        self.assertNotIn("ORG_PROJECT_TOKEN:", pr_job_block)
        self.assertIn("secrets.ORG_PROJECT_READ_TOKEN", pr_job_block)
        self.assertNotIn("--reconcile", pr_job_block)
        self.assertIn("github.event_name == 'schedule' && 3", text[:pr_job_idx])

    def test_escape_md_cell_neutralizes_html_and_markdown_injection(self) -> None:
        raw = '<a href="https://evil.example">Click</a> [phish](https://evil.example) ![px](https://evil.example/a.png) `code` &amp; | col'
        escaped = escape_md_cell(raw)
        self.assertNotIn("<a ", escaped)
        self.assertNotIn("</a>", escaped)
        self.assertNotIn("[phish]", escaped)
        self.assertNotIn("![px]", escaped)
        self.assertIn("&lt;a href=", escaped)
        self.assertIn("\\[phish\\](https://evil.example)", escaped)
        self.assertIn("!\\[px\\](https://evil.example/a.png)", escaped)
        self.assertIn("\\`code\\`", escaped)
        self.assertIn("&amp;amp;", escaped)
        self.assertIn("\\| col", escaped)

        snapshot = {
            "exported_at": "2026-12-06T12:00:00Z",
            "org": "totaldrop-app",
            "number": 1,
            "title": "TotalDrop Board",
            "short_description": "",
            "url": "https://evil.example/phish) [x](https://evil.example",
            "public": True,
            "closed": False,
            "updated_at": "2026-12-06T12:00:00Z",
            "skipped_private": False,
            "views": [],
            "fields": [],
            "active_item_count": 1,
            "archived_item_count": 0,
            "columns": [
                {
                    "name": "Backlog",
                    "count": 1,
                    "items": [
                        {
                            "content": {
                                "kind": "Issue",
                                "repo": "totaldrop-app/totaldrop",
                                "number": 999,
                                "title": '<img src=x> [click](https://evil.example)',
                                "state": "OPEN",
                                "url": "https://github.com/totaldrop-app/totaldrop/issues/999)![x](https://evil.example",
                                "milestone": None,
                            },
                            "fields": {},
                        }
                    ],
                }
            ],
        }
        md = render_markdown_summary(snapshot)
        self.assertNotIn("<img ", md)
        self.assertNotIn("[click](https://evil.example)", md)
        self.assertNotIn("](https://github.com/totaldrop-app/totaldrop/issues/999)![x]", md)
        self.assertIn("| totaldrop#999 |", md)
        self.assertIn("&lt;img src=x&gt; \\[click\\](https://evil.example)", md)

    def test_reconcile_does_not_readd_archived_open_issues(self) -> None:
        mutations: list[tuple[str, dict]] = []

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[{"id": "R_MONO", "nameWithOwner": "totaldrop-app/totaldrop"}],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "PVTI_ARCHIVED_77",
                                        "type": "ISSUE",
                                        "isArchived": True,
                                        "createdAt": "2026-11-01T00:00:00Z",
                                        "updatedAt": "2026-11-10T00:00:00Z",
                                        "fieldValues": {
                                            "nodes": [
                                                {
                                                    "__typename": "ProjectV2ItemFieldSingleSelectValue",
                                                    "name": "Backlog",
                                                    "optionId": "OPT_BACKLOG",
                                                    "field": {"name": "Status"},
                                                }
                                            ]
                                        },
                                        "content": {
                                            "__typename": "Issue",
                                            "id": "I_77",
                                            "number": 77,
                                            "title": "Intentionally archived open issue",
                                            "state": "OPEN",
                                            "stateReason": None,
                                            "url": "https://github.com/totaldrop-app/totaldrop/issues/77",
                                            "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                                            "milestone": None,
                                            "labels": {"nodes": []},
                                            "assignees": {"nodes": []},
                                        },
                                    }
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_MONO",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                }
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "I_77", "number": 77, "title": "Intentionally archived open issue"},
                                {"id": "I_78", "number": 78, "title": "Brand new unarchived issue"},
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == ADD_PROJECT_ITEM_MUTATION:
                mutations.append(("add", variables))
                return {"addProjectV2ItemById": {"item": {"id": "PVTI_NEW_78"}}}
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                mutations.append(("update", variables))
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "write-token",
            repo_read_token="public-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["applied_status_update_count"], 0)
        self.assertEqual(result["applied_addition_count"], 1)
        self.assertEqual([a["ref"] for a in result["added_items"]], ["totaldrop-app/totaldrop#78"])
        self.assertEqual(
            mutations,
            [
                ("add", {"projectId": "PVT_1", "contentId": "I_78"}),
                ("update", {"projectId": "PVT_1", "itemId": "PVTI_NEW_78", "fieldId": "F_STATUS", "optionId": "OPT_BACKLOG"}),
            ],
        )

    def test_governance_adr_0005_link_and_ci_no_unverified_pip(self) -> None:
        root = Path(__file__).resolve().parent.parent
        gov = (root / "GOVERNANCE.md").read_text(encoding="utf-8")
        self.assertIn("docs/decisions/0005-donations.md", gov)
        self.assertNotIn("0005-donation-model.md", gov)

        ci_yml = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("pip install", ci_yml)
        self.assertIn("python3-yaml", ci_yml)

    def test_is_trusted_pr_author_handles_same_repo_and_private_org_members_and_fails_closed(
        self,
    ) -> None:
        self.assertIn("isCrossRepository", REPO_OPEN_PRS_QUERY)
        self.assertIn("author {", REPO_OPEN_PRS_QUERY)
        self.assertIn("__typename", REPO_OPEN_PRS_QUERY)
        self.assertIn("membersWithRole", ORG_MEMBERS_QUERY)

        # Same-repository branch by a human User requires repo Write permission -> trusted
        # even when Private org membership masks authorAssociation as CONTRIBUTOR.
        self.assertTrue(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "User", "login": "sadikkuzu"},
                }
            )
        )
        # Same-repository bots (e.g. Dependabot) or missing/non-User authors must fail closed.
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "Bot", "login": "dependabot"},
                }
            )
        )
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "COLLABORATOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "Bot", "login": "dependabot"},
                }
            )
        )
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "User", "login": "dependabot[bot]"},
                }
            )
        )
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "User", "login": "app/dependabot"},
                }
            )
        )
        self.assertFalse(
            is_trusted_pr_author({"authorAssociation": "CONTRIBUTOR", "isCrossRepository": False})
        )
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": False,
                    "author": {"__typename": "Mannequin", "login": "legacy-user"},
                }
            )
        )
        # Missing / None / True isCrossRepository fails closed for untrusted associations.
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": True,
                    "author": {"__typename": "User", "login": "outsider"},
                }
            )
        )
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": None,
                    "author": {"__typename": "User", "login": "sadikkuzu"},
                }
            )
        )
        self.assertFalse(is_trusted_pr_author({"authorAssociation": "NONE"}))

        # Private-visibility human org member on a personal fork -> trusted via pre-normalized org_members.
        self.assertTrue(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": True,
                    "author": {"__typename": "User", "login": "SadikKuzu"},
                },
                org_members=frozenset({"sadikkuzu", "ozdil"}),
            )
        )
        # External fork author or missing author login still fails closed.
        self.assertFalse(
            is_trusted_pr_author(
                {
                    "authorAssociation": "CONTRIBUTOR",
                    "isCrossRepository": True,
                    "author": {"__typename": "User", "login": "outsider"},
                },
                org_members=frozenset({"sadikkuzu", "ozdil"}),
            )
        )
        self.assertFalse(
            is_trusted_pr_author(
                {"authorAssociation": "NONE", "isCrossRepository": True, "author": None},
                org_members=frozenset({"sadikkuzu", "ozdil"}),
            )
        )

    def test_reconcile_handles_private_org_member_prs_and_token_fallbacks(self) -> None:
        pr_tokens_seen: list[tuple[str, str]] = []
        member_tokens_seen: list[str] = []
        updates: list[dict] = []

        def make_issue_node(item_id: str, issue_num: int, title: str) -> dict:
            return {
                "id": item_id,
                "type": "ISSUE",
                "isArchived": False,
                "createdAt": "2026-12-01T00:00:00Z",
                "updatedAt": "2026-12-07T00:00:00Z",
                "fieldValues": {
                    "nodes": [
                        {
                            "__typename": "ProjectV2ItemFieldSingleSelectValue",
                            "name": "Backlog",
                            "optionId": "OPT_BACKLOG",
                            "field": {"name": "Status"},
                        }
                    ]
                },
                "content": {
                    "__typename": "Issue",
                    "id": f"I_{issue_num}",
                    "number": issue_num,
                    "title": title,
                    "state": "OPEN",
                    "stateReason": None,
                    "url": f"https://github.com/totaldrop-app/totaldrop/issues/{issue_num}",
                    "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                    "milestone": None,
                    "labels": {"nodes": []},
                    "assignees": {"nodes": []},
                },
            }

        def fake_requester(query: str, variables: dict, token: str) -> dict:
            if query == PROJECT_META_QUERY:
                return self._sample_project_meta(
                    is_public=True,
                    linked_repos=[
                        {"id": "R_1", "nameWithOwner": "totaldrop-app/totaldrop"},
                        {"id": "R_2", "nameWithOwner": "totaldrop-app/totaldrop-core"},
                    ],
                )
            if query == PROJECT_ITEMS_QUERY:
                return {
                    "organization": {
                        "projectV2": {
                            "items": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    make_issue_node("PVTI_10", 10, "Same-repo branch PR"),
                                    make_issue_node("PVTI_11", 11, "Private member fork PR"),
                                    make_issue_node("PVTI_12", 12, "External fork spam PR"),
                                    make_issue_node("PVTI_13", 13, "Dependabot same-repo PR"),
                                ],
                            }
                        }
                    }
                }
            if query == ORG_REPOS_QUERY:
                return {
                    "organization": {
                        "repositories": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "R_1",
                                    "name": "totaldrop",
                                    "nameWithOwner": "totaldrop-app/totaldrop",
                                    "isPrivate": False,
                                },
                                {
                                    "id": "R_2",
                                    "name": "totaldrop-core",
                                    "nameWithOwner": "totaldrop-app/totaldrop-core",
                                    "isPrivate": False,
                                },
                            ],
                        }
                    }
                }
            if query == REPO_OPEN_ISSUES_QUERY:
                return {
                    "repository": {
                        "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                    }
                }
            if query == REPO_OPEN_PRS_QUERY:
                pr_tokens_seen.append((variables["name"], token))
                # Simulate ORG_PROJECT_TOKEN lacking repository PR read -> must fall back once to public-token.
                if token == "project-token":
                    raise ProjectExportError("forbidden", "Resource not accessible by personal access token")
                if variables["name"] == "totaldrop":
                    return {
                        "repository": {
                            "pullRequests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "number": 301,
                                        "title": "fix: same-repo branch with masked association",
                                        "isDraft": False,
                                        "isCrossRepository": False,
                                        "authorAssociation": "CONTRIBUTOR",
                                        "author": {"__typename": "User", "login": "sadikkuzu"},
                                        "body": "Closes #10",
                                        "closingIssuesReferences": {"nodes": []},
                                    },
                                    {
                                        "number": 302,
                                        "title": "fix: private org member personal fork PR",
                                        "isDraft": False,
                                        "isCrossRepository": True,
                                        "authorAssociation": "CONTRIBUTOR",
                                        "author": {"__typename": "User", "login": "sadikkuzu"},
                                        "body": "Closes #11",
                                        "closingIssuesReferences": {"nodes": []},
                                    },
                                    {
                                        "number": 303,
                                        "title": "spam: untrusted external fork PR",
                                        "isDraft": False,
                                        "isCrossRepository": True,
                                        "authorAssociation": "FIRST_TIME_CONTRIBUTOR",
                                        "author": {"__typename": "User", "login": "outsider"},
                                        "body": "Closes #12",
                                        "closingIssuesReferences": {"nodes": []},
                                    },
                                    {
                                        "number": 304,
                                        "title": "chore(deps): bump foo",
                                        "isDraft": False,
                                        "isCrossRepository": False,
                                        "authorAssociation": "CONTRIBUTOR",
                                        "author": {"__typename": "Bot", "login": "dependabot"},
                                        "body": "Fixes #13",
                                        "closingIssuesReferences": {"nodes": []},
                                    },
                                ],
                            }
                        }
                    }
                return {
                    "repository": {
                        "pullRequests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if query == ORG_MEMBERS_QUERY:
                member_tokens_seen.append(token)
                return {
                    "organization": {
                        "membersWithRole": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"login": "ozdil"}, {"login": "sadikkuzu"}],
                        }
                    }
                }
            if query == UPDATE_PROJECT_STATUS_MUTATION:
                updates.append(variables)
                return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
            raise AssertionError(f"Unexpected query: {query}")

        result = reconcile_project_board(
            "totaldrop-app",
            1,
            "project-token",
            repo_read_token="public-token",
            post_add_settle_seconds=0.0,
            requester=fake_requester,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["applied_status_update_count"], 2)
        self.assertEqual(result["ignored_untrusted_pr_count"], 2)
        self.assertIn("Resource not accessible", result["pr_read_warning"])
        self.assertNotIn("member_lookup_warning", result)
        # First repo tried project-token once and fell back to public-token; second repo went straight to public-token.
        self.assertEqual(
            pr_tokens_seen,
            [
                ("totaldrop", "project-token"),
                ("totaldrop", "public-token"),
                ("totaldrop-core", "public-token"),
            ],
        )
        # Lazy org-member lookup ran exactly once using project-token.
        self.assertEqual(member_tokens_seen, ["project-token"])
        self.assertEqual([u["itemId"] for u in updates], ["PVTI_10", "PVTI_11"])

        md = render_markdown_summary(
            {
                "exported_at": "2026-12-07T21:00:00Z",
                "org": "totaldrop-app",
                "number": 1,
                "title": "totaldrop-kanban",
                "short_description": "",
                "url": "https://github.com/orgs/totaldrop-app/projects/1",
                "public": True,
                "closed": False,
                "updated_at": "2026-12-07T21:00:00Z",
                "skipped_private": False,
                "views": [],
                "fields": [],
                "active_item_count": 4,
                "archived_item_count": 0,
                "columns": [],
                "reconcile": result,
            }
        )
        self.assertIn("ignored untrusted PRs: `2`", md)
        self.assertIn("- **PR read warning:** Resource not accessible", md)

    def test_reconcile_degrades_cleanly_when_org_members_query_forbidden_and_checks_pagination(
        self,
    ) -> None:
        def make_requester(member_mode: str):
            def fake_requester(query: str, variables: dict, token: str) -> dict:
                if query == PROJECT_META_QUERY:
                    return self._sample_project_meta(
                        is_public=True,
                        linked_repos=[{"id": "R_1", "nameWithOwner": "totaldrop-app/totaldrop"}],
                    )
                if query == PROJECT_ITEMS_QUERY:
                    return {
                        "organization": {
                            "projectV2": {
                                "items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                            }
                        }
                    }
                if query == ORG_REPOS_QUERY:
                    return {
                        "organization": {
                            "repositories": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "R_1",
                                        "name": "totaldrop",
                                        "nameWithOwner": "totaldrop-app/totaldrop",
                                        "isPrivate": False,
                                    }
                                ],
                            }
                        }
                    }
                if query == REPO_OPEN_ISSUES_QUERY:
                    return {
                        "repository": {
                            "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                        }
                    }
                if query == REPO_OPEN_PRS_QUERY:
                    return {
                        "repository": {
                            "pullRequests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "number": 401,
                                        "title": "fork PR needing member lookup",
                                        "isDraft": False,
                                        "isCrossRepository": True,
                                        "authorAssociation": "CONTRIBUTOR",
                                        "author": {"__typename": "User", "login": "sadikkuzu"},
                                        "body": "Closes #1",
                                        "closingIssuesReferences": {"nodes": []},
                                    }
                                ],
                            }
                        }
                    }
                if query == ORG_MEMBERS_QUERY:
                    if member_mode == "forbidden":
                        raise ProjectExportError("forbidden", "Members:read not granted")
                    if member_mode == "network_error":
                        raise ProjectExportError("network_error", "transient failure")
                    return {
                        "organization": {
                            "membersWithRole": {
                                "pageInfo": {"hasNextPage": True, "endCursor": "CUR"},
                                "nodes": [{"login": "ozdil"}],
                            }
                        }
                    }
                raise AssertionError(f"Unexpected query: {query}")

            return fake_requester

        res = reconcile_project_board(
            "totaldrop-app",
            1,
            "project-token",
            post_add_settle_seconds=0.0,
            requester=make_requester("forbidden"),
        )
        self.assertEqual(res["status"], "applied")
        self.assertEqual(res["ignored_untrusted_pr_count"], 1)
        self.assertIn("Members:read not granted", res["member_lookup_warning"])

        with self.assertRaises(ProjectExportError) as net_ctx:
            reconcile_project_board(
                "totaldrop-app",
                1,
                "project-token",
                post_add_settle_seconds=0.0,
                requester=make_requester("network_error"),
            )
        self.assertEqual(net_ctx.exception.code, "network_error")

        with mock.patch("export_project_board.MAX_REPO_PAGES", 2):
            with self.assertRaises(ProjectExportError) as page_ctx:
                reconcile_project_board(
                    "totaldrop-app",
                    1,
                    "project-token",
                    post_add_settle_seconds=0.0,
                    requester=make_requester("paginate_forever"),
                )
        self.assertEqual(page_ctx.exception.code, "pagination_limit_exceeded")

    def test_reconcile_skips_in_review_demotions_when_pr_read_or_member_lookup_degraded(
        self,
    ) -> None:
        def make_issue_node(
            item_id: str,
            issue_num: int,
            status_name: str,
            option_id: str,
            state: str = "OPEN",
        ) -> dict:
            return {
                "id": item_id,
                "type": "ISSUE",
                "isArchived": False,
                "createdAt": "2026-12-01T00:00:00Z",
                "updatedAt": "2026-12-08T00:00:00Z",
                "fieldValues": {
                    "nodes": [
                        {
                            "__typename": "ProjectV2ItemFieldSingleSelectValue",
                            "name": status_name,
                            "optionId": option_id,
                            "field": {"name": "Status"},
                        }
                    ]
                },
                "content": {
                    "__typename": "Issue",
                    "id": f"I_{issue_num}",
                    "number": issue_num,
                    "title": f"Issue {issue_num}",
                    "state": state,
                    "stateReason": "COMPLETED" if state == "CLOSED" else None,
                    "url": f"https://github.com/totaldrop-app/totaldrop/issues/{issue_num}",
                    "repository": {"nameWithOwner": "totaldrop-app/totaldrop"},
                    "milestone": None,
                    "labels": {"nodes": []},
                    "assignees": {"nodes": []},
                },
            }

        def run_scenario(*, fail_pr_read: bool, fail_members: bool, pr_nodes: list[dict], items: list[dict]):
            updates: list[dict] = []
            member_calls: list[str] = []

            def fake_requester(query: str, variables: dict, token: str) -> dict:
                if query == PROJECT_META_QUERY:
                    return self._sample_project_meta(
                        is_public=True,
                        linked_repos=[{"id": "R_1", "nameWithOwner": "totaldrop-app/totaldrop"}],
                    )
                if query == PROJECT_ITEMS_QUERY:
                    return {
                        "organization": {
                            "projectV2": {
                                "items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": items}
                            }
                        }
                    }
                if query == ORG_REPOS_QUERY:
                    return {
                        "organization": {
                            "repositories": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "R_1",
                                        "name": "totaldrop",
                                        "nameWithOwner": "totaldrop-app/totaldrop",
                                        "isPrivate": False,
                                    }
                                ],
                            }
                        }
                    }
                if query == REPO_OPEN_ISSUES_QUERY:
                    return {
                        "repository": {
                            "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}
                        }
                    }
                if query == REPO_OPEN_PRS_QUERY:
                    if fail_pr_read and token == "project-token":
                        raise ProjectExportError("forbidden", "PR read forbidden for project-token")
                    return {
                        "repository": {
                            "pullRequests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": pr_nodes,
                            }
                        }
                    }
                if query == ORG_MEMBERS_QUERY:
                    member_calls.append(token)
                    if fail_members:
                        raise ProjectExportError("forbidden", "Members:read forbidden for project-token")
                    return {
                        "organization": {
                            "membersWithRole": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [{"login": "ozdil"}],
                            }
                        }
                    }
                if query == UPDATE_PROJECT_STATUS_MUTATION:
                    updates.append(variables)
                    return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": variables["itemId"]}}}
                raise AssertionError(f"Unexpected query: {query}")

            result = reconcile_project_board(
                "totaldrop-app",
                1,
                "project-token",
                repo_read_token="public-token",
                post_add_settle_seconds=0.0,
                requester=fake_requester,
            )
            return result, updates, member_calls

        # Case 1: Both PR read and membersWithRole forbidden (Dec 4 mass-demotion risk path).
        # In-review issues must stay In review (neither demoted to Backlog nor downgraded to In progress),
        # while CLOSED -> Done and Backlog -> In review still apply cleanly.
        res_both, updates_both, member_calls_both = run_scenario(
            fail_pr_read=True,
            fail_members=True,
            items=[
                make_issue_node("PVTI_20", 20, "In review", "OPT_REVIEW", state="OPEN"),
                make_issue_node("PVTI_21", 21, "In review", "OPT_REVIEW", state="OPEN"),
                make_issue_node("PVTI_22", 22, "In review", "OPT_REVIEW", state="CLOSED"),
                make_issue_node("PVTI_23", 23, "Backlog", "OPT_BACKLOG", state="OPEN"),
            ],
            pr_nodes=[
                {
                    "number": 501,
                    "title": "cross-fork PR by private org member",
                    "isDraft": False,
                    "isCrossRepository": True,
                    "authorAssociation": "CONTRIBUTOR",
                    "author": {"__typename": "User", "login": "sadikkuzu"},
                    "body": "Closes #20",
                    "closingIssuesReferences": {"nodes": []},
                },
                {
                    "number": 502,
                    "title": "same-repo draft PR on issue already In review",
                    "isDraft": True,
                    "isCrossRepository": False,
                    "authorAssociation": "MEMBER",
                    "author": {"__typename": "User", "login": "ozdil"},
                    "body": "Closes #21",
                    "closingIssuesReferences": {"nodes": []},
                },
                {
                    "number": 503,
                    "title": "same-repo ready PR promoting backlog issue",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "authorAssociation": "CONTRIBUTOR",
                    "author": {"__typename": "User", "login": "sadikkuzu"},
                    "body": "Closes #23",
                    "closingIssuesReferences": {"nodes": []},
                },
            ],
        )
        self.assertEqual(res_both["status"], "applied")
        self.assertEqual(res_both["applied_status_update_count"], 2)
        self.assertEqual(res_both["skipped_demotion_count"], 2)
        self.assertEqual([u["itemId"] for u in updates_both], ["PVTI_22", "PVTI_23"])
        self.assertEqual(member_calls_both, ["project-token"])
        self.assertIn("PR read forbidden", res_both["pr_read_warning"])
        self.assertIn("Members:read forbidden", res_both["member_lookup_warning"])

        md_both = render_markdown_summary(
            {
                "exported_at": "2026-12-08T21:00:00Z",
                "org": "totaldrop-app",
                "number": 1,
                "title": "totaldrop-kanban",
                "short_description": "",
                "url": "https://github.com/orgs/totaldrop-app/projects/1",
                "public": True,
                "closed": False,
                "updated_at": "2026-12-08T21:00:00Z",
                "skipped_private": False,
                "views": [],
                "fields": [],
                "active_item_count": 4,
                "archived_item_count": 0,
                "columns": [],
                "reconcile": res_both,
            }
        )
        self.assertIn("skipped `In review` demotions: `2`", md_both)
        self.assertIn("- **PR read warning:** PR read forbidden", md_both)
        self.assertIn("- **Org member lookup warning:** Members:read forbidden", md_both)

        # Case 2: Only member_lookup_warning is set -> In review demotion is still skipped.
        res_member_only, updates_member_only, _ = run_scenario(
            fail_pr_read=False,
            fail_members=True,
            items=[make_issue_node("PVTI_30", 30, "In review", "OPT_REVIEW", state="OPEN")],
            pr_nodes=[
                {
                    "number": 601,
                    "title": "cross-fork PR by private org member",
                    "isDraft": False,
                    "isCrossRepository": True,
                    "authorAssociation": "CONTRIBUTOR",
                    "author": {"__typename": "User", "login": "sadikkuzu"},
                    "body": "Closes #30",
                    "closingIssuesReferences": {"nodes": []},
                }
            ],
        )
        self.assertEqual(res_member_only["applied_status_update_count"], 0)
        self.assertEqual(res_member_only["skipped_demotion_count"], 1)
        self.assertEqual(updates_member_only, [])
        self.assertNotIn("pr_read_warning", res_member_only)
        self.assertIn("Members:read forbidden", res_member_only["member_lookup_warning"])

        # Case 3: Only pr_read_warning is set + Dependabot PR only -> bot does NOT trigger
        # ORG_MEMBERS_QUERY, bot PR is ignored, and In review demotion is still skipped.
        res_pr_only, updates_pr_only, member_calls_pr_only = run_scenario(
            fail_pr_read=True,
            fail_members=True,
            items=[make_issue_node("PVTI_40", 40, "In review", "OPT_REVIEW", state="OPEN")],
            pr_nodes=[
                {
                    "number": 701,
                    "title": "chore(deps): bump serde",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "authorAssociation": "CONTRIBUTOR",
                    "author": {"__typename": "Bot", "login": "dependabot"},
                    "body": "Fixes #40",
                    "closingIssuesReferences": {"nodes": []},
                }
            ],
        )
        self.assertEqual(res_pr_only["applied_status_update_count"], 0)
        self.assertEqual(res_pr_only["skipped_demotion_count"], 1)
        self.assertEqual(res_pr_only["ignored_untrusted_pr_count"], 1)
        self.assertEqual(updates_pr_only, [])
        self.assertEqual(member_calls_pr_only, [])
        self.assertIn("PR read forbidden", res_pr_only["pr_read_warning"])
        self.assertNotIn("member_lookup_warning", res_pr_only)


if __name__ == "__main__":
    unittest.main()
