#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 The TotalDrop Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Verify that every tracked script and YAML file carries SPDX copyright and
# license headers in its top 6 lines.

set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

missing=0
while IFS= read -r -d '' rel; do
  case "$rel" in
    *.py|*.sh|*.yml|*.yaml)
      head_lines="$(head -n 6 "$rel")"
      # REUSE-IgnoreStart (the patterns below are not this file's tags)
      if ! grep -q "SPDX-FileCopyrightText:" <<<"$head_lines" || \
         ! grep -q "SPDX-License-Identifier:" <<<"$head_lines"; then
        echo "missing SPDX header in top 6 lines: $rel" >&2
        missing=1
      fi
      # REUSE-IgnoreEnd
      ;;
  esac
done < <(git -c core.quotePath=false ls-files -z)

if [ "$missing" -ne 0 ]; then
  exit 1
fi

echo "SPDX lines ok"
