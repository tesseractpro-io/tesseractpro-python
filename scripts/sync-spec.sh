#!/usr/bin/env bash
# Copies the API contract into spec/, from a checkout of the Tesseract Pro
# monorepo or from the files the API publishes.
#
#   scripts/sync-spec.sh <path-to-monorepo-checkout>
#   scripts/sync-spec.sh --url <base-url>     # e.g. https://api.tesseractpro.io/v1
#
# With --url, <base-url>/openapi.yaml and <base-url>/asyncapi.yaml are fetched;
# the script exits with status 3 when the URL does not serve them (yet).
#
# Both files are copied verbatim except for one transformation: server entries
# for local development (description "Local development …") are removed, since
# they only work inside Tesseract Pro's own development setup. A monorepo
# checkout must contain them (a missing one means the format changed); the
# published files may already lack them. spec/VERSION records the spec
# versions, the source and that transformation. Run `make generate` afterwards.
set -euo pipefail

usage() {
  echo "usage: $0 <path-to-monorepo-checkout> | --url <base-url>" >&2
  exit 2
}

root=$(cd "$(dirname "$0")/.." && pwd)
python=${PYTHON:-python3}

if [[ $# -eq 2 && $1 == --url ]]; then
  base=${2%/}
  src=$(mktemp -d)
  trap 'rm -rf "$src"' EXIT
  mkdir -p "$src/api/openapi" "$src/api/asyncapi"
  for kind in openapi asyncapi; do
    if ! curl -fsSL --proto '=https' --max-time 60 --retry 2 \
      -o "$src/api/$kind/v1.yaml" "$base/$kind.yaml"; then
      echo "$base/$kind.yaml is not served" >&2
      exit 3
    fi
    if ! head -n 1 "$src/api/$kind/v1.yaml" | grep -q "^$kind: "; then
      echo "$base/$kind.yaml does not serve an $kind document" >&2
      exit 3
    fi
  done
  origin="source: $base/openapi.yaml and $base/asyncapi.yaml (published files)"
  require_local=0
elif [[ $# -eq 1 && $1 != -* ]]; then
  src=$1
  commit=$(git -C "$src" rev-parse HEAD)
  origin="monorepo-commit: $commit"$'\n'
  origin+="source: api/openapi/v1.yaml and api/asyncapi/v1.yaml of tesseractpro-io/tesseractpro"
  require_local=1
else
  usage
fi

mkdir -p "$root/spec/openapi" "$root/spec/asyncapi"

"$python" - "$src" "$root" "$origin" "$require_local" <<'PY'
import re
import sys
from pathlib import Path

src, root, origin = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
require_local = sys.argv[4] == "1"


def drop_local_servers(text: str, name: str) -> str:
    """Remove the entries of the top-level `servers:` block whose description
    starts with "Local development", keeping every other line as it is."""
    lines = text.splitlines(keepends=True)
    try:
        start = lines.index("servers:\n")
    except ValueError:
        raise SystemExit(f"{name}: no top-level servers block") from None
    end = start + 1
    while end < len(lines) and (lines[end].startswith(" ") or lines[end].strip() == ""):
        end += 1
    while lines[end - 1].strip() == "":
        end -= 1
    block = lines[start + 1 : end]
    # Entries start at the first indentation level: "  - url: …" (a list) or
    # "  production:" (a map).
    entries: list[list[str]] = []
    for line in block:
        if re.match(r"^  \S", line):
            entries.append([line])
        elif entries:
            entries[-1].append(line)
        else:
            raise SystemExit(f"{name}: unexpected line in servers block: {line!r}")
    kept = [e for e in entries if not any(
        re.match(r"^\s+description:\s*Local development", line) for line in e
    )]
    if require_local and len(kept) == len(entries):
        raise SystemExit(f"{name}: no local development server entry found")
    if not kept:
        raise SystemExit(f"{name}: no server entry left")
    return "".join(lines[: start + 1] + [l for e in kept for l in e] + lines[end:])


versions = {}
for kind in ("openapi", "asyncapi"):
    path = src / "api" / kind / "v1.yaml"
    text = drop_local_servers(path.read_text(encoding="utf-8"), str(path))
    (root / "spec" / kind / "v1.yaml").write_text(text, encoding="utf-8")
    match = re.search(r"^info:\n(?:  .*\n)*?  version: (\S+)\n", text, re.MULTILINE)
    if not match:
        raise SystemExit(f"{path}: no info.version")
    versions[kind] = match.group(1)

(root / "spec" / "VERSION").write_text(
    f"openapi: {versions['openapi']}\n"
    f"asyncapi: {versions['asyncapi']}\n"
    f"{origin}\n"
    "transformation: local development server entries removed; everything else verbatim\n",
    encoding="utf-8",
)
print(f"spec synced: openapi {versions['openapi']}, asyncapi {versions['asyncapi']}")
PY
