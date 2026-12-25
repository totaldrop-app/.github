<!-- SPDX-FileCopyrightText: 2026 The TotalDrop Contributors -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# TotalDrop Organization Profile & Governance (`totaldrop-app/.github`)

This repository holds the GitHub organization profile, shared community health files, and Project #1 Kanban sync tooling for **[TotalDrop](https://totaldrop.app)**.

## Contents

| Path | Purpose |
| :--- | :--- |
| [`profile/README.md`](profile/README.md) | Public README displayed on [`github.com/totaldrop-app`](https://github.com/totaldrop-app) and its monochrome SVG assets (`profile/assets/`). |
| [`GOVERNANCE.md`](GOVERNANCE.md) | Maintainer roles, mutual review policy, and decision-making model. |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | English-only collaboration policy (`ADR 0019`), repository guide, and contribution workflow. |
| [`SECURITY.md`](SECURITY.md) | Private vulnerability reporting instructions (`security@totaldrop.app`). |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | Community standards across all `totaldrop-app` repositories. |
| [`AGENTS.md`](AGENTS.md) | Engineering and AI contributor guidelines for `totaldrop-app`. |
| [`.github/`](.github) | `CODEOWNERS` (for this repository), org-default `FUNDING.yml`, pull request and issue templates, and CI/sync workflows. |
| [`tools/`](tools) | Organization Project #1 (`totaldrop-kanban`) snapshot exporter, roadmap sync scripts, and unit tests. |

## Verification

```sh
python3 -m unittest discover -s tools -p "test_*.py" -v
```

Additional governance, `CODEOWNERS`, YAML, and SPDX checks run automatically in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## License

Unless otherwise noted in a file's SPDX header or text, this repository is licensed under **GPL-3.0-or-later** — see [`LICENSE`](LICENSE).
