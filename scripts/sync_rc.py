#!/usr/bin/env python3
"""Track official DeepSeek Harness (dsh) RC pre-releases and drive skill updates.

Python 3.10+, standard library only, UTF-8 safe on Windows and POSIX.

Subcommands:
  discover        Check upstream dsh-vX.Y.Z-rc.N tags against assets/baseline.json.
  inspect-npm     Query npm registry metadata and derive versions.example.json values.
  diff-guides     Diff upstream docs/upgrade-guide/ and core plugin surfaces across tags.
  archive         Freeze the current development kit before updating the baseline.
  apply-versions  Preview (dry-run) or atomically update baseline.json & versions.example.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any
import urllib.error
import urllib.parse
import urllib.request


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO = "deepseek-ai/deepseek-harness"
DEFAULT_REGISTRY = "https://registry.npmjs.org"
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "baseline.json"
DEFAULT_VERSIONS_FILE = SKILL_ROOT / "assets" / "versions.example.json"
DEFAULT_TYPESCRIPT = "7.1.2"

RC_TAG_RE = re.compile(r"^dsh-v(\d+)\.(\d+)\.(\d+)-rc\.(\d+)$")
SEMVER_RE = re.compile(
    r"^(?:dsh-)?v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
VERSION_CHARS = re.compile(r"[A-Za-z0-9.\-+^~*<>=| ]+\Z", re.ASCII)

REQUIRED_VERSION_KEYS = (
    "dsh",
    "node",
    "@deepseek-ai/cordis",
    "@deepseek-ai/dsh-tools",
    "@deepseek-ai/schemastery",
    "typescript",
)

SHELL_TARGETS = ("references/tool-advanced.md", "tests/source_contracts.test.mjs", "scripts/build_compatibility.py")

MIGRATION_TARGETS = ("references/migration-0.4.md", "scripts/build_compatibility.py", "tests/source_contracts.test.mjs")

UPSTREAM_SURFACES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("vendor/timer/src", ("references/services-events.md", "references/profile-integration.md", *MIGRATION_TARGETS)),
    ("packages/core/agent", ("references/advanced-patterns.md", *MIGRATION_TARGETS)),
    ("packages/core/agent-loop", ("references/advanced-patterns.md", *MIGRATION_TARGETS)),
    ("packages/core/agent-tool-presentation", ("references/tools.md", *MIGRATION_TARGETS)),
    ("packages/ptc-runtime/ptc-runtime-node", ("references/tool-advanced.md", *MIGRATION_TARGETS)),
    ("packages/subagent", ("references/advanced-patterns.md", *MIGRATION_TARGETS)),
    ("packages/session/session-persistence", ("references/advanced-patterns.md", *MIGRATION_TARGETS)),
    ("packages/workspace/workspace", MIGRATION_TARGETS),
    ("packages/client/ui-workspace", ("references/tool-advanced.md", *MIGRATION_TARGETS)),
    ("packages/core/tools", ("references/tools.md", "references/tool-advanced.md", "assets/tool-plugin/src/index.ts")),
    ("packages/core/tool-registry-*", ("references/tools.md", "references/tool-advanced.md", "tests/source_contracts.test.mjs")),
    ("packages/bundle/web-app/presets", ("references/tools.md", "references/profile-integration.md")),
    ("packages/bundle/sdk-preset/presets", ("references/tools.md", "references/profile-integration.md")),
    ("packages/context/working-directory-context/src", ("references/tools.md",)),
    ("packages/interaction/user-questions/src", ("references/tool-advanced.md",)),
    ("packages/shell/tool-bash/src", SHELL_TARGETS),
    ("packages/shell/tool-pwsh/src", SHELL_TARGETS),
    ("packages/client/ui-tool/src", SHELL_TARGETS),
    ("packages/client/ui-user-questions/src", ("references/tool-advanced.md",)),
    ("packages/client/ui-approval/src", ("references/tool-advanced.md",)),
    ("packages/core/tool-executor-*", ("references/tools.md", "references/tool-advanced.md")),
    ("vendor/cordis/src", ("references/runtime.md", "references/services-events.md", "references/basics-config.md", "tests/source_contracts.test.mjs")),
    ("packages/boot/app-boot", ("references/packaging.md", "references/profile-integration.md", "references/basics-config.md", "tests/source_contracts.test.mjs")),
    ("packages/boot/hmr", ("references/runtime.md", "references/profile-integration.md")),
    ("packages/llm/llm", ("references/advanced-patterns.md",)),
    ("packages/jobs", ("references/tool-advanced.md", "references/runtime.md", "tests/source_contracts.test.mjs")),
    ("packages/storage/storage-domain", ("references/advanced-patterns.md",)),
    ("docs/user/develop", ("SKILL.md", "references/basics-config.md", "references/sources-and-versions.md")),
    ("packages/preset/agent-preset/skills", ("SKILL.md", "references/packaging.md", "references/verification.md", "references/rc-release-workflow.md")),
)

GUIDE_IMPACT_RULES: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (re.compile(r"\b(agent|subagent|session|ptc|job|timer|workspace|cordis|llm)\b", re.IGNORECASE), MIGRATION_TARGETS),
    (re.compile(r"\b(bash|pwsh|powershell)\b", re.IGNORECASE), SHELL_TARGETS),
    (
        re.compile(r"\b(cua|computer-use)\b", re.IGNORECASE),
        ("references/packaging.md", "references/sources-and-versions.md"),
    ),
    (
        re.compile(r"\b(tools?|ptc|define-?tool|tool-?registry|tool-?executor|tool-?error|guidance)\b", re.IGNORECASE),
        ("references/tools.md", "references/tool-advanced.md"),
    ),
    (
        re.compile(r"\b(cordis|emit|loader|service|inject|intercept|fiber|scope|dispose|effect)\b", re.IGNORECASE),
        ("references/runtime.md", "references/services-events.md", "references/basics-config.md"),
    ),
    (
        re.compile(r"\b(bundle|profile|node|engines|compat|patch|overlay|package-?export|manifest|cli)\b", re.IGNORECASE),
        ("references/packaging.md", "references/profile-integration.md", "assets/versions.example.json"),
    ),
    (
        re.compile(r"\b(hmr|reload|watch)\b", re.IGNORECASE),
        ("references/runtime.md", "references/profile-integration.md"),
    ),
    (
        re.compile(r"\b(llm|agent|session|subagent|preset|storage|persist|projection|compaction)\b", re.IGNORECASE),
        ("references/advanced-patterns.md",),
    ),
    (
        re.compile(r"\b(jobs?|background|cancel|abort|steer|policy)\b", re.IGNORECASE),
        ("references/tool-advanced.md", "references/runtime.md"),
    ),
    (
        re.compile(r"\b(client|ui|slot|presenter|action-?card|rewind|panel|web)\b", re.IGNORECASE),
        ("references/tool-advanced.md", "references/advanced-patterns.md"),
    ),
    (
        re.compile(r"\b(config|schema|schemastery|settings)\b", re.IGNORECASE),
        ("references/basics-config.md",),
    ),
    (
        re.compile(r"\b(dsh-?doc|skill|dsh-?upgrade-?plugin|testkit|verify)\b", re.IGNORECASE),
        ("references/verification.md", "references/sources-and-versions.md"),
    ),
)


def configure_stdio() -> None:
    """Ensure UTF-8 output on Windows consoles without crashing on CJK text."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def parse_rc_tag(tag: str) -> tuple[int, int, int, int] | None:
    """Parse official dsh-vX.Y.Z-rc.N tag into a numeric sort tuple."""
    match = RC_TAG_RE.fullmatch(tag.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def rc_tag_to_version(tag: str) -> str | None:
    """Convert dsh-vX.Y.Z-rc.N into X.Y.Z-rc.N."""
    parsed = parse_rc_tag(tag)
    if parsed is None:
        return None
    major, minor, patch, rc = parsed
    return f"{major}.{minor}.{patch}-rc.{rc}"


def parse_semver(value: str) -> tuple[int, int, int, int, tuple[tuple[int, int | str], ...]] | None:
    """Parse SemVer (with optional dsh-v/v prefix) into a sortable key.

    Per SemVer 2.0.0:
      - Stable releases sort after prereleases of the same (major, minor, patch).
      - Prerelease identifiers compare numerically when integer, otherwise lexicographically,
        with numeric identifiers having lower precedence than non-numeric identifiers.
    """
    match = SEMVER_RE.fullmatch(value.strip())
    if not match:
        return None
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    pre = match.group(4)
    if pre is None:
        return (major, minor, patch, 1, ())
    identifiers: list[tuple[int, int | str]] = []
    for part in pre.split("."):
        if part.isdigit():
            identifiers.append((0, int(part)))
        else:
            identifiers.append((1, part))
    return (major, minor, patch, 0, tuple(identifiers))


def parse_ls_remote_tags(text: str) -> list[dict[str, str]]:
    """Parse git ls-remote --tags --refs output (or plain tag lines) for RC tags only."""
    found: dict[str, dict[str, str]] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            commit, ref = parts[0], parts[1]
            if ref.endswith("^{}"):
                continue
            tag = ref[len("refs/tags/") :] if ref.startswith("refs/tags/") else ref
        else:
            commit, tag = "", parts[0]
            if tag.endswith("^{}"):
                continue
            if tag.startswith("refs/tags/"):
                tag = tag[len("refs/tags/") :]
        version = rc_tag_to_version(tag)
        if version is None:
            continue
        found[tag] = {"tag": tag, "version": version, "commit": commit}
    return sorted(found.values(), key=lambda item: parse_rc_tag(item["tag"]) or (0, 0, 0, 0))


def run_git(args: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    """Run a git subprocess with UTF-8 decoding and disabled path quoting."""
    cmd = ["git"]
    if cwd is not None:
        cmd.extend(["-C", str(cwd)])
    cmd.extend(["-c", "core.quotepath=false", *args])
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except OSError as error:
        raise RuntimeError(f"failed to invoke git: {error}") from error


def load_json_object(path: Path, label: str) -> dict[str, Any]:
    """Read a JSON object from disk with UTF-8 BOM tolerance."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {label} ({path}): {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{label} ({path}) must contain a JSON object")
    return data


def discover_rc(
    repo: str,
    baseline_path: Path,
    tags_file: Path | None = None,
) -> dict[str, Any]:
    """Discover upstream RC tags and compare against baseline.json."""
    baseline = load_json_object(baseline_path, "baseline file")
    current_tag = baseline.get("releaseTag")
    if not isinstance(current_tag, str) or parse_rc_tag(current_tag) is None:
        raise ValueError(
            f"baseline.releaseTag must match dsh-vX.Y.Z-rc.N, got {current_tag!r}"
        )
    current_key = parse_rc_tag(current_tag)
    assert current_key is not None

    if tags_file is not None:
        try:
            raw_tags = tags_file.read_text(encoding="utf-8-sig")
        except OSError as error:
            raise ValueError(f"cannot read tags file ({tags_file}): {error}") from error
    else:
        url = f"https://github.com/{repo}.git"
        proc = run_git(["ls-remote", "--tags", "--refs", url], timeout=30)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"git ls-remote failed for {url}: {detail}")
        raw_tags = proc.stdout

    rc_tags = parse_ls_remote_tags(raw_tags)
    if not rc_tags:
        raise RuntimeError(f"no official dsh-vX.Y.Z-rc.N tags found for {repo}")

    latest = rc_tags[-1]
    newer = [
        item for item in rc_tags if (parse_rc_tag(item["tag"]) or (0, 0, 0, 0)) > current_key
    ]
    current_entry = next((item for item in rc_tags if item["tag"] == current_tag), None)
    current_commit = baseline.get("commit") if isinstance(baseline.get("commit"), str) else None
    commit_matches: bool | None = None
    if current_entry is not None and current_commit and current_entry["commit"]:
        commit_matches = current_entry["commit"] == current_commit

    return {
        "repo": repo,
        "baseline": str(baseline_path),
        "upToDate": len(newer) == 0,
        "currentTag": current_tag,
        "currentVersion": rc_tag_to_version(current_tag),
        "currentCommit": current_commit,
        "latestTag": latest["tag"],
        "latestVersion": latest["version"],
        "latestCommit": latest["commit"] or None,
        "commitMatches": commit_matches,
        "newerTags": [item["tag"] for item in newer],
        "newerReleases": newer,
        "totalRcTags": len(rc_tags),
    }


def fetch_npm_packument(package_name: str, registry: str = DEFAULT_REGISTRY, timeout: int = 20) -> dict[str, Any]:
    """Fetch an abbreviated npm packument using urllib."""
    encoded = urllib.parse.quote(package_name, safe="")
    url = f"{registry.rstrip('/')}/{encoded}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.npm.install-v1+json",
            "User-Agent": "dsh-plugin-development-sync-rc/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"npm registry HTTP {error.code} for {package_name}: {url}") from error
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise RuntimeError(f"failed to fetch npm metadata for {package_name}: {error}") from error
    if not isinstance(payload, dict):
        raise RuntimeError(f"unexpected npm payload type for {package_name}")
    return payload


def _satisfies_simple_range(version: str, range_spec: str) -> bool:
    """Evaluate common npm single-comparator ranges (~, ^, >=, exact)."""
    ver = parse_semver(version)
    if ver is None:
        return False
    spec = range_spec.strip()
    if not spec:
        return False

    op = "="
    raw_bound = spec
    for prefix in (">=", "<=", "~", "^", ">", "<", "="):
        if spec.startswith(prefix):
            op = prefix
            raw_bound = spec[len(prefix) :].strip()
            break

    bound = parse_semver(raw_bound)
    if bound is None:
        return False

    # Match npm semantics: prereleases only match if the comparator targets the same
    # (major, minor, patch) with a prerelease tag.
    if ver[3] == 0:
        if bound[3] != 0 or ver[:3] != bound[:3]:
            return False

    if op == "=":
        return ver == bound
    if op == ">=":
        return ver >= bound
    if op == ">":
        return ver > bound
    if op == "<=":
        return ver <= bound
    if op == "<":
        return ver < bound
    if op == "~":
        upper = (bound[0], bound[1] + 1, 0, 0, ())
        return ver >= bound and ver < upper
    if op == "^":
        if bound[0] > 0:
            upper = (bound[0] + 1, 0, 0, 0, ())
        elif bound[1] > 0:
            upper = (0, bound[1] + 1, 0, 0, ())
        else:
            upper = (0, 0, bound[2] + 1, 0, ())
        return ver >= bound and ver < upper
    return False


def resolve_version_from_range(range_spec: str | None, packument: dict[str, Any]) -> str | None:
    """Resolve the highest published version matching an npm dependency range."""
    versions_map = packument.get("versions")
    dist_tags = packument.get("dist-tags") if isinstance(packument.get("dist-tags"), dict) else {}
    available = list(versions_map.keys()) if isinstance(versions_map, dict) else []

    if range_spec:
        matches = [v for v in available if _satisfies_simple_range(v, range_spec)]
        if matches:
            matches.sort(key=lambda item: parse_semver(item) or (0, 0, 0, 0, ()))
            return matches[-1]
        stripped = range_spec.strip().lstrip("^~>=< ")
        if stripped in available:
            return stripped
        if parse_semver(stripped) is not None:
            return stripped

    latest = dist_tags.get("latest")
    if isinstance(latest, str) and latest:
        return latest
    if available:
        valid = [v for v in available if parse_semver(v) is not None]
        if valid:
            valid.sort(key=lambda item: parse_semver(item) or (0, 0, 0, 0, ()))
            return valid[-1]
    return None


def analyze_npm_payloads(
    target_version: str,
    payloads: dict[str, dict[str, Any]],
    *,
    exact_dsh: bool = False,
    typescript_version: str = DEFAULT_TYPESCRIPT,
) -> dict[str, Any]:
    """Extract engines, dependencies, dist-tag warnings, and versions.example.json candidate."""
    warnings: list[str] = []

    dsh_pkg = payloads["@deepseek-ai/dsh"]
    tools_pkg = payloads["@deepseek-ai/dsh-tools"]
    cordis_pkg = payloads["@deepseek-ai/cordis"]
    schemastery_pkg = payloads["@deepseek-ai/schemastery"]

    dsh_versions = dsh_pkg.get("versions") if isinstance(dsh_pkg.get("versions"), dict) else {}
    tools_versions = tools_pkg.get("versions") if isinstance(tools_pkg.get("versions"), dict) else {}

    dsh_meta = dsh_versions.get(target_version)
    tools_meta = tools_versions.get(target_version)

    dsh_dist_tags = dsh_pkg.get("dist-tags") if isinstance(dsh_pkg.get("dist-tags"), dict) else {}
    tools_dist_tags = tools_pkg.get("dist-tags") if isinstance(tools_pkg.get("dist-tags"), dict) else {}
    cordis_dist_tags = cordis_pkg.get("dist-tags") if isinstance(cordis_pkg.get("dist-tags"), dict) else {}
    schemastery_dist_tags = (
        schemastery_pkg.get("dist-tags") if isinstance(schemastery_pkg.get("dist-tags"), dict) else {}
    )

    if not isinstance(dsh_meta, dict):
        warnings.append(f"@deepseek-ai/dsh@{target_version} is not published on npm registry.")
        dsh_meta = {}
    if not isinstance(tools_meta, dict):
        warnings.append(f"@deepseek-ai/dsh-tools@{target_version} is not published on npm registry.")
        tools_meta = {}

    dsh_deps = dsh_meta.get("dependencies") if isinstance(dsh_meta.get("dependencies"), dict) else {}
    tools_deps = tools_meta.get("dependencies") if isinstance(tools_meta.get("dependencies"), dict) else {}
    engines = dsh_meta.get("engines") if isinstance(dsh_meta.get("engines"), dict) else {}
    node_range = engines.get("node") if isinstance(engines.get("node"), str) else None
    if not node_range:
        warnings.append(f"@deepseek-ai/dsh@{target_version} did not declare engines.node.")

    cordis_dep_range = dsh_deps.get("@deepseek-ai/cordis")
    schemastery_dep_range = (
        dsh_deps.get("@deepseek-ai/schemastery") or tools_deps.get("@deepseek-ai/schemastery")
    )

    cordis_resolved = resolve_version_from_range(
        cordis_dep_range if isinstance(cordis_dep_range, str) else None, cordis_pkg
    )
    schemastery_resolved = resolve_version_from_range(
        schemastery_dep_range if isinstance(schemastery_dep_range, str) else None, schemastery_pkg
    )

    # Check dist-tag pitfalls.
    tools_latest = tools_dist_tags.get("latest")
    tools_next = tools_dist_tags.get("next")
    if isinstance(tools_latest, str) and isinstance(tools_next, str) and tools_latest != tools_next:
        latest_key = parse_semver(tools_latest)
        next_key = parse_semver(tools_next)
        if latest_key is not None and next_key is not None and latest_key < next_key:
            warnings.append(
                f"@deepseek-ai/dsh-tools dist-tag 'latest' ({tools_latest}) lags behind 'next' ({tools_next}); "
                f"always pin an explicit version (e.g. {target_version}) or @next instead of bare install."
            )
        else:
            warnings.append(
                f"@deepseek-ai/dsh-tools dist-tags diverge: latest={tools_latest}, next={tools_next}."
            )
    elif isinstance(tools_latest, str) and tools_latest != target_version:
        warnings.append(
            f"@deepseek-ai/dsh-tools dist-tag 'latest' ({tools_latest}) differs from target {target_version}."
        )

    dsh_latest = dsh_dist_tags.get("latest")
    dsh_next = dsh_dist_tags.get("next")
    if isinstance(dsh_latest, str) and dsh_latest != target_version:
        warnings.append(
            f"@deepseek-ai/dsh dist-tag 'latest' ({dsh_latest}) differs from target {target_version}."
        )
    if isinstance(dsh_next, str) and dsh_next != target_version:
        warnings.append(
            f"@deepseek-ai/dsh dist-tag 'next' ({dsh_next}) differs from target {target_version}."
        )

    for pkg_name, tags, resolved in (
        ("@deepseek-ai/cordis", cordis_dist_tags, cordis_resolved),
        ("@deepseek-ai/schemastery", schemastery_dist_tags, schemastery_resolved),
    ):
        t_latest = tags.get("latest")
        t_next = tags.get("next")
        if isinstance(t_latest, str) and isinstance(t_next, str):
            lk, nk = parse_semver(t_latest), parse_semver(t_next)
            if lk is not None and nk is not None and nk < lk:
                warnings.append(
                    f"{pkg_name} dist-tag 'next' ({t_next}) is older than 'latest' ({t_latest}); "
                    f"use resolved version {resolved or t_latest} instead of @next."
                )

    recommended_dsh = target_version if exact_dsh else f"^{target_version}"
    recommended_versions = {
        "dsh": recommended_dsh,
        "node": node_range or "",
        "@deepseek-ai/cordis": cordis_resolved or "",
        "@deepseek-ai/dsh-tools": target_version,
        "@deepseek-ai/schemastery": schemastery_resolved or "",
        "typescript": typescript_version,
    }

    return {
        "version": target_version,
        "exactDsh": exact_dsh,
        "nodeRange": node_range,
        "packages": {
            "@deepseek-ai/dsh": {
                "published": bool(dsh_meta),
                "distTags": dsh_dist_tags,
                "engines": engines,
                "cordisDependency": cordis_dep_range,
                "schemasteryDependency": dsh_deps.get("@deepseek-ai/schemastery"),
            },
            "@deepseek-ai/dsh-tools": {
                "published": bool(tools_meta),
                "distTags": tools_dist_tags,
                "schemasteryDependency": tools_deps.get("@deepseek-ai/schemastery"),
            },
            "@deepseek-ai/cordis": {
                "distTags": cordis_dist_tags,
                "requestedRange": cordis_dep_range,
                "resolvedVersion": cordis_resolved,
            },
            "@deepseek-ai/schemastery": {
                "distTags": schemastery_dist_tags,
                "requestedRange": schemastery_dep_range,
                "resolvedVersion": schemastery_resolved,
            },
        },
        "recommendedVersions": recommended_versions,
        "warnings": warnings,
    }


def parse_frontmatter(text: str) -> dict[str, str]:
    """Parse flat YAML frontmatter key/value pairs (supports quotes and > / | blocks)."""
    lines = text.replace("\r\n", "\n").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}

    fm_lines = lines[1:end_idx]
    result: dict[str, str] = {}
    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not match:
            idx += 1
            continue
        key, raw_value = match.group(1), match.group(2).strip()
        if raw_value in (">", "|", ">-", "|-"):
            block_style = raw_value[0]
            block: list[str] = []
            idx += 1
            while idx < len(fm_lines) and (fm_lines[idx].startswith((" ", "\t")) or not fm_lines[idx].strip()):
                block.append(fm_lines[idx].strip())
                idx += 1
            joined = " ".join(part for part in block if part) if block_style == ">" else "\n".join(block).strip()
            result[key] = joined
            continue

        if len(raw_value) >= 2 and raw_value[0] == '"' and raw_value[-1] == '"':
            value = raw_value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        elif len(raw_value) >= 2 and raw_value[0] == "'" and raw_value[-1] == "'":
            value = raw_value[1:-1].replace("''", "'")
        else:
            value = raw_value
        result[key] = value
        idx += 1
    return result


def extract_markdown_title(text: str) -> str | None:
    """Extract the first level-1 Markdown heading after optional frontmatter."""
    body = text.replace("\r\n", "\n")
    if body.startswith("---\n"):
        closing = body.find("\n---\n", 4)
        if closing != -1:
            body = body[closing + 5 :]
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return None


def map_guide_to_skill_files(guide_path: str, description: str = "", title: str = "") -> list[str]:
    """Map an upstream upgrade guide path/metadata to impacted dsh-plugin-development files."""
    normalized = guide_path.replace("\\", "/")
    if normalized.startswith("docs/upgrade-guide/"):
        normalized = normalized[len("docs/upgrade-guide/") :]
    if normalized.endswith("/guide.md"):
        normalized = normalized[: -len("/guide.md")]
    haystack = f"{normalized} {title} {description}"
    matched: list[str] = []
    for pattern, targets in GUIDE_IMPACT_RULES:
        if pattern.search(haystack):
            for target in targets:
                if target not in matched:
                    matched.append(target)
    if not matched:
        matched.append("references/sources-and-versions.md")
    return matched


def git_batch_read_blobs(source: Path, specs: list[str], timeout: int = 60) -> dict[str, str | None]:
    """Read many <ref>:<path> blobs in one `git cat-file --batch` invocation."""
    if not specs:
        return {}
    cmd = ["git", "-C", str(source), "-c", "core.quotepath=false", "cat-file", "--batch"]
    payload = ("\n".join(specs) + "\n").encode("utf-8")
    try:
        proc = subprocess.run(cmd, input=payload, capture_output=True, timeout=timeout, check=False)
    except OSError as error:
        raise RuntimeError(f"failed to invoke git cat-file: {error}") from error
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git cat-file --batch failed: {err}")

    raw = proc.stdout
    pos = 0
    results: dict[str, str | None] = {}
    for spec in specs:
        nl = raw.find(b"\n", pos)
        if nl == -1:
            results[spec] = None
            continue
        header = raw[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if header.endswith(" missing") or header.endswith(" ambiguous"):
            results[spec] = None
            continue
        parts = header.rsplit(" ", 2)
        if len(parts) != 3 or not parts[2].isdigit():
            results[spec] = None
            continue
        size = int(parts[2])
        blob = raw[pos : pos + size]
        pos += size
        if pos < len(raw) and raw[pos : pos + 1] == b"\n":
            pos += 1
        results[spec] = blob.decode("utf-8", errors="replace")
    return results


def _surface_matches_path(surface_pattern: str, rel_path: str) -> bool:
    if surface_pattern.endswith("*"):
        prefix = surface_pattern[:-1]
        return rel_path.startswith(prefix)
    return rel_path == surface_pattern or rel_path.startswith(surface_pattern + "/")


def diff_guides_report(source: Path, from_tag: str, to_tag: str) -> dict[str, Any]:
    """Diff upgrade guides and core plugin surfaces between two tags in a DSH checkout."""
    if not source.is_dir():
        raise ValueError(f"DSH source repository does not exist: {source}")
    for ref in (from_tag, to_tag):
        check = run_git(["rev-parse", "--verify", f"{ref}^{{commit}}"], cwd=source)
        if check.returncode != 0:
            raise ValueError(f"git ref {ref!r} not found in {source}: {(check.stderr or check.stdout).strip()}")

    from_ver = parse_semver(from_tag)
    to_ver = parse_semver(to_tag)

    name_status_proc = run_git(
        ["diff", "--name-status", from_tag, to_tag, "--", "docs/upgrade-guide"],
        cwd=source,
    )
    if name_status_proc.returncode != 0:
        raise RuntimeError(f"git diff failed: {(name_status_proc.stderr or name_status_proc.stdout).strip()}")

    guide_entries: list[tuple[str, str, str]] = []
    blob_specs: list[str] = []
    for raw_line in name_status_proc.stdout.splitlines():
        if not raw_line.strip():
            continue
        fields = raw_line.split("\t")
        status_code = fields[0]
        status = status_code[0]
        if status == "R" and len(fields) >= 3:
            rel_path = fields[2]
        elif len(fields) >= 2:
            rel_path = fields[1]
        else:
            continue
        if not rel_path.endswith("/guide.md"):
            continue

        ref_to_read = from_tag if status == "D" else to_tag
        zh_path = rel_path[:-len("guide.md")] + "guide.zh.md"
        guide_entries.append((status, ref_to_read, rel_path))
        blob_specs.append(f"{ref_to_read}:{rel_path}")
        blob_specs.append(f"{ref_to_read}:{zh_path}")

    blobs = git_batch_read_blobs(source, blob_specs)

    guides: list[dict[str, Any]] = []
    for status, ref_to_read, rel_path in guide_entries:
        en_text = blobs.get(f"{ref_to_read}:{rel_path}") or ""
        fm = parse_frontmatter(en_text)
        en_title = extract_markdown_title(en_text)
        description = fm.get("description", "")

        zh_path = rel_path[:-len("guide.md")] + "guide.zh.md"
        zh_text = blobs.get(f"{ref_to_read}:{zh_path}")
        zh_title: str | None = None
        zh_description: str | None = None
        if zh_text is not None:
            zh_title = extract_markdown_title(zh_text)
            zh_fm = parse_frontmatter(zh_text)
            zh_description = zh_fm.get("description") or None

        parts = rel_path.split("/")
        version_dir = parts[2] if len(parts) >= 5 else ""
        slug = parts[3] if len(parts) >= 5 else rel_path
        guide_ver = parse_semver(version_dir) if version_dir else None
        in_window: bool | None = None
        if from_ver is not None and to_ver is not None and guide_ver is not None:
            in_window = from_ver <= guide_ver < to_ver

        impacted = map_guide_to_skill_files(rel_path, description, en_title or "")
        guides.append(
            {
                "status": status,
                "versionDir": version_dir,
                "slug": slug,
                "path": rel_path,
                "zhPath": zh_path if zh_text is not None else None,
                "title": en_title,
                "zhTitle": zh_title,
                "description": description,
                "zhDescription": zh_description,
                "inUpgradeWindow": in_window,
                "affectedSkillFiles": impacted,
            }
        )

    guides.sort(
        key=lambda g: (
            parse_semver(g["versionDir"]) or (0, 0, 0, 0, ()),
            g["slug"],
        )
    )

    pathspecs = [surface for surface, _ in UPSTREAM_SURFACES]
    stat_proc = run_git(["diff", "--stat", from_tag, to_tag, "--", *pathspecs], cwd=source)
    numstat_proc = run_git(["diff", "--numstat", from_tag, to_tag, "--", *pathspecs], cwd=source)
    if stat_proc.returncode != 0 or numstat_proc.returncode != 0:
        raise RuntimeError(
            f"git diff --stat failed: {(stat_proc.stderr or numstat_proc.stderr).strip()}"
        )

    surface_stats: list[dict[str, Any]] = [
        {
            "surface": surface,
            "filesChanged": 0,
            "insertions": 0,
            "deletions": 0,
            "affectedSkillFiles": list(targets),
        }
        for surface, targets in UPSTREAM_SURFACES
    ]

    for raw_line in numstat_proc.stdout.splitlines():
        parts = raw_line.split("\t")
        if len(parts) < 3:
            continue
        ins_raw, del_raw, file_path = parts[0], parts[1], parts[-1]
        # Handle rename paths like "a/{old => new}/b" by normalizing for prefix matching.
        norm_path = re.sub(r"\{[^}]*=>\s*([^}]*)\}", r"\1", file_path)
        insertions = int(ins_raw) if ins_raw.isdigit() else 0
        deletions = int(del_raw) if del_raw.isdigit() else 0
        for bucket in surface_stats:
            if _surface_matches_path(bucket["surface"], norm_path):
                bucket["filesChanged"] += 1
                bucket["insertions"] += insertions
                bucket["deletions"] += deletions
                break

    changed_surfaces = [item for item in surface_stats if item["filesChanged"] > 0]
    checklist_files: dict[str, list[str]] = {}
    for guide in guides:
        label = f"guide:{guide['versionDir']}/{guide['slug']}"
        for target in guide["affectedSkillFiles"]:
            checklist_files.setdefault(target, []).append(label)
    for surface in changed_surfaces:
        label = f"surface:{surface['surface']} ({surface['filesChanged']} files)"
        for target in surface["affectedSkillFiles"]:
            checklist_files.setdefault(target, []).append(label)

    stat_lines = [line for line in stat_proc.stdout.splitlines() if line.strip()]
    stat_summary = stat_lines[-1].strip() if stat_lines else "0 files changed"

    return {
        "source": str(source),
        "fromTag": from_tag,
        "toTag": to_tag,
        "guideCount": len(guides),
        "inWindowGuideCount": sum(1 for g in guides if g["inUpgradeWindow"] is True),
        "guides": guides,
        "surfaces": surface_stats,
        "changedSurfaceCount": len(changed_surfaces),
        "diffStatSummary": stat_summary,
        "diffStat": stat_proc.stdout.strip(),
        "affectedSkillChecklist": [
            {"file": target, "reasons": reasons}
            for target, reasons in sorted(checklist_files.items())
        ],
    }


def format_diff_guides_markdown(report: dict[str, Any]) -> str:
    """Render a concise Markdown upgrade checklist from diff_guides_report."""
    lines: list[str] = [
        f"# DSH RC Upgrade Audit: `{report['fromTag']}` -> `{report['toTag']}`",
        "",
        f"- **Upgrade guides changed:** {report['guideCount']} "
        f"(in adjacent `[from, to)` window: {report['inWindowGuideCount']})",
        f"- **Core plugin surfaces touched:** {report['changedSurfaceCount']} / {len(report['surfaces'])} "
        f"({report['diffStatSummary']})",
        "",
        "## 1. Affected Skill Files Checklist",
        "",
    ]
    if report["affectedSkillChecklist"]:
        for item in report["affectedSkillChecklist"]:
            reasons = ", ".join(item["reasons"][:4])
            if len(item["reasons"]) > 4:
                reasons += f" (+{len(item['reasons']) - 4} more)"
            lines.append(f"- [ ] `{item['file']}` — {reasons}")
    else:
        lines.append("- No impacted skill files detected.")

    lines.extend(
        [
            "",
            "## 2. Core Plugin Surface Diff Summary",
            "",
            "| Upstream Surface | Files | +Insertions | -Deletions | Mapped Skill Files |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for surface in report["surfaces"]:
        if surface["filesChanged"] == 0:
            continue
        mapped = ", ".join(f"`{f}`" for f in surface["affectedSkillFiles"])
        lines.append(
            f"| `{surface['surface']}` | {surface['filesChanged']} | "
            f"+{surface['insertions']} | -{surface['deletions']} | {mapped} |"
        )
    if report["changedSurfaceCount"] == 0:
        lines.append("| _(none)_ | 0 | +0 | -0 | — |")

    lines.extend(["", "## 3. Upgrade Guides", ""])
    if not report["guides"]:
        lines.append("_No `docs/upgrade-guide/**/guide.md` changes between these tags._")
    else:
        in_window = [g for g in report["guides"] if g["inUpgradeWindow"] is not False]
        outside_window = [g for g in report["guides"] if g["inUpgradeWindow"] is False]

        def append_guide_section(heading: str, items: list[dict[str, Any]]) -> None:
            if not items:
                return
            lines.extend([f"### {heading}", ""])
            for guide in items:
                title_part = f"**{guide['versionDir']}/{guide['slug']}**"
                if guide["zhTitle"]:
                    title_part += f" — {guide['zhTitle']}"
                elif guide["title"]:
                    title_part += f" — {guide['title']}"
                targets = ", ".join(f"`{f}`" for f in guide["affectedSkillFiles"])
                desc = guide["description"] or "(no frontmatter description)"
                lines.append(f"- [{guide['status']}] {title_part}")
                lines.append(f"  - Description: {desc}")
                lines.append(f"  - Impact: {targets}")
            lines.append("")

        append_guide_section("In Adjacent Upgrade Window `[from, to)`", in_window)
        append_guide_section("Outside Window (Historical Back-Edits or Pre-Window Guides)", outside_window)

    return "\n".join(lines).rstrip() + "\n"


def validate_versions_payload(raw: Any) -> dict[str, str]:
    """Validate versions.example.json payload with the same conservative rules as scaffold.py."""
    if isinstance(raw, dict) and "recommendedVersions" in raw and isinstance(raw["recommendedVersions"], dict):
        raw = raw["recommendedVersions"]
    if not isinstance(raw, dict):
        raise ValueError("versions payload must be a JSON object")

    result: dict[str, str] = {}
    for key in REQUIRED_VERSION_KEYS:
        value = raw.get(key)
        if not isinstance(value, str) or not value or not value.strip():
            raise ValueError(f"versions[{key!r}] must be a nonempty string")
        if not VERSION_CHARS.fullmatch(value) or not any(ch.isdigit() for ch in value):
            raise ValueError(f"invalid version/range for {key}: use explicit semver-safe text")
        if "*" in value or re.search(r"(?:^|[. <>=~^|])[xX](?=$|[. |])", value):
            raise ValueError(f"invalid version/range for {key}: wildcards are not accepted")
        if "latest" in value.lower():
            raise ValueError(f"invalid version/range for {key}: 'latest' is not accepted")
        result[key] = value
    return result


def load_versions_argument(value: str) -> dict[str, str]:
    """Parse --versions-json from either an inline JSON object or a file path."""
    stripped = value.strip()
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
        except ValueError as error:
            raise ValueError(f"invalid inline --versions-json: {error}") from error
    else:
        path = Path(value)
        parsed = load_json_object(path, "versions JSON file")
    return validate_versions_payload(parsed)


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via a sibling temporary file and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def build_unified_diff(path: Path, new_content: str) -> str:
    """Build a unified diff against the existing file (if any)."""
    old_content = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    diff_lines = difflib.unified_diff(
        old_content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"a/{path.name}",
        tofile=f"b/{path.name}",
    )
    return "".join(diff_lines) or f"(no changes to {path.name})\n"


def apply_versions_update(
    *,
    tag: str,
    version: str,
    commit: str,
    versions: dict[str, str],
    baseline_path: Path,
    versions_file: Path,
    verified_at: str | None = None,
    repo: str | None = None,
    write: bool = False,
) -> dict[str, Any]:
    """Validate and preview or atomically write baseline.json and versions.example.json."""
    expected_version = rc_tag_to_version(tag)
    if expected_version is None:
        raise ValueError(f"--tag must match dsh-vX.Y.Z-rc.N, got {tag!r}")
    if version != expected_version:
        raise ValueError(f"--version ({version!r}) does not match --tag ({tag!r}, expected {expected_version!r})")
    if not COMMIT_RE.fullmatch(commit):
        raise ValueError(f"--commit must be a 7-40 character hex SHA, got {commit!r}")
    validated_versions = validate_versions_payload(versions)

    existing_baseline: dict[str, Any] = {}
    if baseline_path.exists():
        existing_baseline = load_json_object(baseline_path, "baseline file")

    resolved_repo = repo or existing_baseline.get("repo") or DEFAULT_REPO
    resolved_channel = existing_baseline.get("channel") or "rc"
    resolved_date = verified_at or dt.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", resolved_date):
        raise ValueError(f"--verified-at must be YYYY-MM-DD, got {resolved_date!r}")

    new_baseline = {
        "repo": resolved_repo,
        "channel": resolved_channel,
        "releaseTag": tag,
        "version": version,
        "commit": commit.lower(),
        "verifiedAt": resolved_date,
        "dshRange": validated_versions["dsh"],
        "nodeRange": validated_versions["node"],
    }

    baseline_text = json.dumps(new_baseline, indent=2, ensure_ascii=False) + "\n"
    versions_text = json.dumps(validated_versions, indent=2, ensure_ascii=False) + "\n"

    baseline_diff = build_unified_diff(baseline_path, baseline_text)
    versions_diff = build_unified_diff(versions_file, versions_text)

    if write:
        atomic_write_text(baseline_path, baseline_text)
        atomic_write_text(versions_file, versions_text)

    return {
        "written": write,
        "baselinePath": str(baseline_path),
        "versionsPath": str(versions_file),
        "baseline": new_baseline,
        "versions": validated_versions,
        "diffs": {
            "baseline": baseline_diff,
            "versions": versions_diff,
        },
    }


def _default_typescript_from_file(versions_file: Path) -> str:
    if versions_file.exists():
        try:
            data = load_json_object(versions_file, "versions file")
            ts = data.get("typescript")
            if isinstance(ts, str) and ts.strip():
                return ts.strip()
        except ValueError:
            pass
    return DEFAULT_TYPESCRIPT


def cmd_discover(args: argparse.Namespace) -> int:
    report = discover_rc(args.repo, args.baseline, args.tags_file)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "UP TO DATE" if report["upToDate"] else "UPDATE AVAILABLE"
        print(f"Status:        {status}")
        print(f"Repo:          {report['repo']}")
        print(f"Current tag:   {report['currentTag']} ({report['currentCommit'] or 'unknown'})")
        print(f"Latest RC tag: {report['latestTag']} ({report['latestCommit'] or 'unknown'})")
        print(f"Total RC tags: {report['totalRcTags']}")
        if report["newerTags"]:
            print(f"Newer RC tags: {', '.join(report['newerTags'])}")
        if report["commitMatches"] is False:
            print("Warning:       baseline commit differs from remote commit for currentTag.")
    if args.fail_on_outdated and not report["upToDate"]:
        return 2
    return 0


def cmd_inspect_npm(args: argparse.Namespace) -> int:
    packages = (
        "@deepseek-ai/dsh",
        "@deepseek-ai/dsh-tools",
        "@deepseek-ai/cordis",
        "@deepseek-ai/schemastery",
    )
    payloads = {pkg: fetch_npm_packument(pkg, registry=args.registry) for pkg in packages}
    ts_ver = args.typescript or _default_typescript_from_file(args.versions_file)
    report = analyze_npm_payloads(
        args.version,
        payloads,
        exact_dsh=args.exact_dsh,
        typescript_version=ts_ver,
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Target DSH version: {report['version']}")
        print(f"Node engine range:  {report['nodeRange'] or '(missing)'}")
        print("\nRecommended versions.example.json:")
        print(json.dumps(report["recommendedVersions"], indent=2, ensure_ascii=False))
        if report["warnings"]:
            print("\nWarnings:")
            for warning in report["warnings"]:
                print(f"  - {warning}")
    return 0


def cmd_diff_guides(args: argparse.Namespace) -> int:
    report = diff_guides_report(args.source, args.from_tag, args.to_tag)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_diff_guides_markdown(report), end="")
    return 0


def cmd_apply_versions(args: argparse.Namespace) -> int:
    versions = load_versions_argument(args.versions_json)
    result = apply_versions_update(
        tag=args.tag,
        version=args.version,
        commit=args.commit,
        versions=versions,
        baseline_path=args.baseline,
        versions_file=args.versions_file,
        verified_at=args.verified_at,
        repo=args.repo,
        write=args.write,
    )
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        mode = "APPLIED" if result["written"] else "DRY-RUN (pass --write to apply)"
        print(f"[{mode}]")
        print(f"\n--- {result['baselinePath']} ---")
        print(result["diffs"]["baseline"], end="")
        print(f"\n--- {result['versionsPath']} ---")
        print(result["diffs"]["versions"], end="")
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    """Save a standalone development kit. Never recurse into legacy or copy build products."""
    baseline = load_json_object(DEFAULT_BASELINE, "baseline")
    deps = load_json_object(DEFAULT_VERSIONS_FILE, "versions")
    version = baseline["version"]
    tag = baseline["releaseTag"]
    if (rc_tag_to_version(tag) != version or not re.fullmatch(r"[0-9a-f]{40}", baseline["commit"])
            or deps["dsh"] != baseline["dshRange"] or deps["node"] != baseline["nodeRange"]
            or deps["@deepseek-ai/dsh-tools"] != version):
        raise ValueError("inconsistent release metadata")
    archive = SKILL_ROOT / "legacy"
    directory = archive / version
    index_file = archive / "index.json"
    index = load_json_object(index_file, "legacy index")
    if version in index["versions"] or os.path.lexists(directory):
        raise ValueError(f"refusing to replace existing snapshot: {version}")
    notes = args.notes.read_text(encoding="utf-8-sig").strip()
    if not notes:
        raise ValueError("migration notes must not be empty")
    files = run_git(["ls-files", "-z", "--", "LICENSE", "SKILL.md", "assets", "evals",
                     "references", "scripts/scaffold.py", "scripts/audit_bundle.py",
                     "tests/test_tools.py", "tests/source_contracts.test.mjs"], cwd=SKILL_ROOT)
    if files.returncode:
        raise RuntimeError(files.stderr.strip())
    paths = set(files.stdout.rstrip("\0").split("\0"))
    paths.discard("references/rc-release-workflow.md")
    required = {"SKILL.md", "assets/baseline.json", "assets/versions.example.json",
                "assets/tool-plugin/package.json", "assets/tool-plugin/src/index.ts",
                "references/tools.md", "evals/evals.json", "scripts/scaffold.py",
                "scripts/audit_bundle.py", "tests/test_tools.py", "tests/source_contracts.test.mjs"}
    if not required <= paths:
        raise ValueError(f"missing tracked files: {sorted(required - paths)}")
    print(f"{'Archiving' if args.write else 'Preview'} {tag} -> {directory} ({len(paths)+1} files)")
    if not args.write:
        return 0
    with tempfile.TemporaryDirectory(dir=archive) as temp:
        stage = Path(temp) / version
        for name in sorted(paths):
            source = SKILL_ROOT / name
            if source.is_symlink() or not source.resolve().is_relative_to(SKILL_ROOT):
                raise ValueError(f"invalid archive source: {name}")
            target = stage / ("GUIDE.md" if name == "SKILL.md" else name)
            target.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith(".md"):
                text = source.read_text(encoding="utf-8")
                text = re.sub(r"<!-- current-only -->.*?<!-- /current-only -->", "", text, flags=re.S)
                if name == "SKILL.md":
                    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
                    text = f"本快照适用于 DSH `{version}`。`<skill-dir>` 指本目录。[迁移说明](CHANGELOG.md)\n" + text
                target.write_text(text, encoding="utf-8", newline="\n")
            else:
                target.write_bytes(source.read_bytes())
        (stage / "CHANGELOG.md").write_text(notes + "\n", encoding="utf-8", newline="\n")
        index["versions"][version] = {"guide": f"{version}/GUIDE.md", "releaseTag": tag,
                                      "commit": baseline["commit"]}
        stage.rename(directory)
        try:
            atomic_write_text(index_file, json.dumps(index, ensure_ascii=False, indent=2) + "\n")
        except OSError:
            directory.rename(stage)
            raise
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sync_rc.py",
        description="Track official DSH dsh-vX.Y.Z-rc.N pre-releases and sync skill artifacts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_discover = sub.add_parser("discover", help="Compare upstream RC tags against baseline.json")
    p_discover.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repo (default: %(default)s)")
    p_discover.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="Path to baseline.json")
    p_discover.add_argument("--tags-file", type=Path, default=None, help="Offline git ls-remote tags output file")
    p_discover.add_argument(
        "--fail-on-outdated",
        action="store_true",
        help="Exit with code 2 when a newer RC tag exists upstream",
    )
    p_discover.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_discover.set_defaults(func=cmd_discover)

    p_npm = sub.add_parser("inspect-npm", help="Inspect npm registry metadata for a target DSH RC version")
    p_npm.add_argument("--version", required=True, help="Target DSH version, e.g. 0.4.0-rc.1")
    p_npm.add_argument(
        "--exact-dsh",
        action="store_true",
        help="Pin recommended dsh version exactly instead of ^<version>",
    )
    p_npm.add_argument("--typescript", default=None, help="Override TypeScript version in recommended output")
    p_npm.add_argument(
        "--versions-file",
        type=Path,
        default=DEFAULT_VERSIONS_FILE,
        help="Existing versions.example.json used to preserve default typescript version",
    )
    p_npm.add_argument("--registry", default=DEFAULT_REGISTRY, help="npm registry base URL")
    p_npm.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_npm.set_defaults(func=cmd_inspect_npm)

    p_diff = sub.add_parser("diff-guides", help="Diff upstream upgrade guides and plugin surfaces across tags")
    p_diff.add_argument("--source", required=True, type=Path, help="Local deepseek-harness git checkout")
    p_diff.add_argument("--from", dest="from_tag", required=True, help="Base release tag (e.g. dsh-v0.3.0-rc.5)")
    p_diff.add_argument("--to", dest="to_tag", required=True, help="Target release tag (e.g. dsh-v0.4.0-rc.1)")
    p_diff.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_diff.set_defaults(func=cmd_diff_guides)

    p_archive = sub.add_parser("archive", help="Archive current development files and update legacy/index.json")
    p_archive.add_argument("--notes", type=Path, required=True, help="Migration notes for CHANGELOG.md")
    p_archive.add_argument("--write", action="store_true", help="Write the snapshot (default: preview)")
    p_archive.set_defaults(func=cmd_archive)

    p_apply = sub.add_parser("apply-versions", help="Preview or atomically update baseline.json & versions.example.json")
    p_apply.add_argument("--tag", required=True, help="Release tag, e.g. dsh-v0.4.0-rc.1")
    p_apply.add_argument("--version", required=True, help="Release version, e.g. 0.4.0-rc.1")
    p_apply.add_argument("--commit", required=True, help="Full or abbreviated git commit SHA")
    p_apply.add_argument(
        "--versions-json",
        required=True,
        help="Path to JSON file or inline JSON string (supports inspect-npm --json output)",
    )
    p_apply.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="Target baseline.json path")
    p_apply.add_argument(
        "--versions-file",
        type=Path,
        default=DEFAULT_VERSIONS_FILE,
        help="Target versions.example.json path",
    )
    p_apply.add_argument("--verified-at", default=None, help="ISO date YYYY-MM-DD (default: today)")
    p_apply.add_argument("--repo", default=None, help="Override repo in baseline.json")
    p_apply.add_argument("--write", action="store_true", help="Atomically write files (default is dry-run)")
    p_apply.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_apply.set_defaults(func=cmd_apply_versions)

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
