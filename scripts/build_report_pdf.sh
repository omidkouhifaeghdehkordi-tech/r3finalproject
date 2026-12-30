#!/usr/bin/env bash
# Build report.pdf in the main folder from docs/REPORT.md.
# Needs pandoc and Chromium or Chrome (set CHROME to use another one).
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
for browser in "${CHROME:-}" chromium chromium-browser google-chrome; do
  [[ -n "$browser" ]] && command -v "$browser" >/dev/null && break
  browser=
done
command -v pandoc >/dev/null || { printf 'pandoc is missing\n' >&2; exit 1; }
[[ -n "$browser" ]] || { printf 'Chromium or Chrome is missing; set CHROME\n' >&2; exit 1; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
parts="$project_root/scripts/report_pdf"
pandoc "$project_root/docs/REPORT.md" --from gfm --to html5 --standalone \
  --embed-resources --resource-path "$project_root/docs" --lua-filter "$parts/links.lua" \
  --css "$parts/style.css" --no-highlight \
  --metadata pagetitle="Autonomous kitchen sorting: project report" --output "$work/report.html"
"$browser" --headless --no-sandbox --disable-gpu --disable-background-networking --disable-component-update --user-data-dir="$work/profile" \
  --no-pdf-header-footer --print-to-pdf="$work/report.pdf" "file://$work/report.html" 2>"$work/log" \
  || { cat "$work/log" >&2; exit 1; }
mv "$work/report.pdf" "$project_root/report.pdf"
printf 'Wrote report.pdf from docs/REPORT.md\n'
