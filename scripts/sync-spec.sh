#!/usr/bin/env bash
# Copies the API contract from a checkout of the Tesseract Pro monorepo into spec/.
#
#   scripts/sync-spec.sh <path-to-monorepo-checkout>
#
# Both files are copied verbatim except for one transformation: server entries
# for local development (description "Local development …") are removed, since
# they only work inside Tesseract Pro's own development setup. spec/VERSION
# records the spec versions, the monorepo commit and that transformation.
# Run `make generate` afterwards.
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <path-to-monorepo-checkout>" >&2
  exit 2
fi

mono=$1
root=$(cd "$(dirname "$0")/.." && pwd)
python=${PYTHON:-python3}

commit=$(git -C "$mono" rev-parse HEAD)
mkdir -p "$root/spec/openapi" "$root/spec/asyncapi"

"$python" - "$mono" "$root" "$commit" <<'PY'
import re
import sys
from pathlib import Path

mono, root, commit = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]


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
    if len(kept) == len(entries):
        raise SystemExit(f"{name}: no local development server entry found")
    if not kept:
        raise SystemExit(f"{name}: no server entry left")
    return "".join(lines[: start + 1] + [l for e in kept for l in e] + lines[end:])


versions = {}
for kind in ("openapi", "asyncapi"):
    src = mono / "api" / kind / "v1.yaml"
    text = drop_local_servers(src.read_text(encoding="utf-8"), str(src))
    (root / "spec" / kind / "v1.yaml").write_text(text, encoding="utf-8")
    match = re.search(r"^info:\n(?:  .*\n)*?  version: (\S+)\n", text, re.MULTILINE)
    if not match:
        raise SystemExit(f"{src}: no info.version")
    versions[kind] = match.group(1)

(root / "spec" / "VERSION").write_text(
    f"openapi: {versions['openapi']}\n"
    f"asyncapi: {versions['asyncapi']}\n"
    f"monorepo-commit: {commit}\n"
    "source: api/openapi/v1.yaml and api/asyncapi/v1.yaml of tesseractpro-io/tesseractpro\n"
    "transformation: local development server entries removed; everything else verbatim\n",
    encoding="utf-8",
)
print(f"spec synced: openapi {versions['openapi']}, asyncapi {versions['asyncapi']}, {commit}")
PY
