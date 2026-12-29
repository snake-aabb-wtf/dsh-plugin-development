"""Offline behavior tests for scripts/sync_rc.py; Python 3.10+ stdlib only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import sync_rc  # noqa: E402


SAMPLE_TAGS = """\
1111111111111111111111111111111111111111\trefs/tags/dsh-v0.2.2-alpha.3
2222222222222222222222222222222222222222\trefs/tags/dsh-v0.2.2-rc.2
3333333333333333333333333333333333333333\trefs/tags/dsh-v0.2.2-rc.10
4444444444444444444444444444444444444444\trefs/tags/dsh-v0.2.2-rc.5
5555555555555555555555555555555555555555\trefs/tags/dsh-v0.3.0-alpha.1
6666666666666666666666666666666666666666\trefs/tags/dsh-v0.3.0-rc.1
7777777777777777777777777777777777777777\trefs/tags/dsh-v0.3.0-rc.1^{}
8888888888888888888888888888888888888888\trefs/tags/v0.3.0
9999999999999999999999999999999999999999\trefs/tags/random-tag
aaaaaaaaaaaaaaa0000000000000000000000000\trefs/tags/dsh-v0.3.0-beta.2
"""

SAMPLE_BASELINE = {
    "repo": "deepseek-ai/deepseek-harness",
    "channel": "rc",
    "releaseTag": "dsh-v0.3.0-rc.1",
    "version": "0.3.0-rc.1",
    "commit": "6666666666666666666666666666666666666666",
    "verifiedAt": "2026-12-14",
    "dshRange": "^0.3.0-rc.1",
    "nodeRange": "^24.22.3 || >=26.13.1",
}

SAMPLE_VERSIONS = {
    "dsh": "^0.3.0-rc.2",
    "node": "^24.22.3 || >=26.13.1",
    "@deepseek-ai/cordis": "4.2.0",
    "@deepseek-ai/dsh-tools": "0.3.0-rc.2",
    "@deepseek-ai/schemastery": "3.20.0",
    "typescript": "6.0.3",
}


class SyncRcTestBase(unittest.TestCase):
    def setUp(self) -> None:
        temp_parent = Path(os.environ.get("DSH_SKILL_TEST_TMP", str(Path.cwd() / "work"))).resolve()
        temp_parent.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="dsh-sync-rc-test-", dir=temp_parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "rc 空间"
        self.root.mkdir(parents=True, exist_ok=True)

    def run_cli(self, *args: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "sync_rc.py"), *map(str, args)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )

    def write_json(self, path: Path, payload: object) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path


class TagParsingAndSortingTests(unittest.TestCase):
    def test_filters_non_rc_tags_and_sorts_numerically(self) -> None:
        parsed = sync_rc.parse_ls_remote_tags(SAMPLE_TAGS)
        tags = [item["tag"] for item in parsed]
        self.assertEqual(
            tags,
            [
                "dsh-v0.2.2-rc.2",
                "dsh-v0.2.2-rc.5",
                "dsh-v0.2.2-rc.10",
                "dsh-v0.3.0-rc.1",
            ],
        )
        self.assertEqual(parsed[-1]["commit"], "6666666666666666666666666666666666666666")
        self.assertEqual(parsed[-1]["version"], "0.3.0-rc.1")

    def test_semver_rc_numeric_comparison(self) -> None:
        self.assertGreater(sync_rc.parse_rc_tag("dsh-v0.2.2-rc.10"), sync_rc.parse_rc_tag("dsh-v0.2.2-rc.2"))
        self.assertGreater(sync_rc.parse_rc_tag("dsh-v0.3.0-rc.1"), sync_rc.parse_rc_tag("dsh-v0.2.2-rc.5"))
        self.assertGreater(sync_rc.parse_rc_tag("dsh-v0.10.0-rc.1"), sync_rc.parse_rc_tag("dsh-v0.3.0-rc.9"))
        for bad in ("dsh-v0.3.0-alpha.1", "dsh-v0.3.0-beta.1", "dsh-v0.3.0", "v0.3.0-rc.1", "dsh-v0.3-rc.1"):
            with self.subTest(tag=bad):
                self.assertIsNone(sync_rc.parse_rc_tag(bad))


class DiscoverTests(SyncRcTestBase):
    def test_discover_up_to_date(self) -> None:
        baseline = self.write_json(self.root / "baseline.json", SAMPLE_BASELINE)
        tags_file = self.root / "tags.txt"
        tags_file.write_text(SAMPLE_TAGS, encoding="utf-8")

        result = self.run_cli(
            "discover",
            "--baseline",
            baseline,
            "--tags-file",
            tags_file,
            "--fail-on-outdated",
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["upToDate"])
        self.assertEqual(data["currentTag"], "dsh-v0.3.0-rc.1")
        self.assertEqual(data["latestTag"], "dsh-v0.3.0-rc.1")
        self.assertEqual(data["latestCommit"], "6666666666666666666666666666666666666666")
        self.assertEqual(data["newerTags"], [])
        self.assertTrue(data["commitMatches"])

    def test_discover_outdated_exit_codes(self) -> None:
        old_baseline = dict(
            SAMPLE_BASELINE,
            releaseTag="dsh-v0.2.2-rc.5",
            version="0.2.2-rc.5",
            commit="4444444444444444444444444444444444444444",
        )
        baseline = self.write_json(self.root / "baseline.json", old_baseline)
        tags_file = self.root / "tags.txt"
        tags_file.write_text(SAMPLE_TAGS, encoding="utf-8")

        # Without --fail-on-outdated -> exit 0 with upToDate=false
        res_soft = self.run_cli("discover", "--baseline", baseline, "--tags-file", tags_file, "--json")
        self.assertEqual(res_soft.returncode, 0, res_soft.stderr)
        data = json.loads(res_soft.stdout)
        self.assertFalse(data["upToDate"])
        self.assertEqual(data["latestTag"], "dsh-v0.3.0-rc.1")
        self.assertEqual(data["newerTags"], ["dsh-v0.2.2-rc.10", "dsh-v0.3.0-rc.1"])

        # With --fail-on-outdated -> exit 2
        res_strict = self.run_cli(
            "discover",
            "--baseline",
            baseline,
            "--tags-file",
            tags_file,
            "--fail-on-outdated",
            "--json",
        )
        self.assertEqual(res_strict.returncode, 2)
        strict_data = json.loads(res_strict.stdout)
        self.assertFalse(strict_data["upToDate"])

    def test_discover_fails_when_no_rc_tags_present(self) -> None:
        baseline = self.write_json(self.root / "baseline.json", SAMPLE_BASELINE)
        tags_file = self.root / "only-alpha.txt"
        tags_file.write_text("1111111111111111111111111111111111111111\trefs/tags/dsh-v0.3.0-alpha.1\n", encoding="utf-8")
        res = self.run_cli("discover", "--baseline", baseline, "--tags-file", tags_file)
        self.assertEqual(res.returncode, 1)
        self.assertIn("no official", res.stderr.lower())


class FrontmatterAndImpactTests(SyncRcTestBase):
    def test_frontmatter_parsing_variants(self) -> None:
        quoted = '---\nkind: upgrade-guide\ndescription: "Escaped \\"quote\\" in `ctx.tools`."\n---\n# Title\n'
        fm = sync_rc.parse_frontmatter(quoted)
        self.assertEqual(fm["kind"], "upgrade-guide")
        self.assertEqual(fm["description"], 'Escaped "quote" in `ctx.tools`.')

        single_quoted = "---\ndescription: 'It''s a cordis loader change'\n---\n# Heading\n"
        self.assertEqual(sync_rc.parse_frontmatter(single_quoted)["description"], "It's a cordis loader change")

        folded = "---\nkind: upgrade-guide\ndescription: >\n  Line one about\n  bundle profile node.\n---\n# Folded\n"
        self.assertEqual(sync_rc.parse_frontmatter(folded)["description"], "Line one about bundle profile node.")

        self.assertEqual(sync_rc.parse_frontmatter("# No frontmatter\n"), {})
        self.assertEqual(sync_rc.extract_markdown_title(quoted), "Title")

    def test_guide_impact_mapping(self) -> None:
        for slug in ("cordis-std-timer", "job-registry-detach", "llm-type-map-declarations"):
            files = sync_rc.map_guide_to_skill_files(f"docs/upgrade-guide/v0.4.0-alpha.2/{slug}/guide.md")
            self.assertIn("references/migration-0.4.md", files)
        for slug in ("computer-use-skill", "cua-default-enabled"):
            files = sync_rc.map_guide_to_skill_files(f"docs/upgrade-guide/v0.3.0-rc.2/{slug}/guide.md")
            self.assertIn("references/packaging.md", files)
        files = sync_rc.map_guide_to_skill_files("docs/upgrade-guide/v0.3.0-rc.4/pwsh-description/guide.md")
        self.assertIn("references/tool-advanced.md", files)
        tools_files = sync_rc.map_guide_to_skill_files(
            "docs/upgrade-guide/v0.2.2-rc.5/ptc-bootstrap-protocol/guide.md",
            "Changes PTC tool bootstrap protocol.",
        )
        self.assertIn("references/tools.md", tools_files)
        self.assertIn("references/tool-advanced.md", tools_files)

        cordis_files = sync_rc.map_guide_to_skill_files(
            "docs/upgrade-guide/v0.2.2-rc.5/cordis-emit/guide.md",
            "Cordis emit and loader behavior updated.",
        )
        for expected in ("references/runtime.md", "references/services-events.md", "references/basics-config.md"):
            self.assertIn(expected, cordis_files)

        bundle_files = sync_rc.map_guide_to_skill_files(
            "docs/upgrade-guide/v0.2.2-rc.5/node-engine/guide.md",
            "Bundle profile node engine bump.",
        )
        for expected in ("references/packaging.md", "references/profile-integration.md", "assets/versions.example.json"):
            self.assertIn(expected, bundle_files)

        llm_files = sync_rc.map_guide_to_skill_files(
            "docs/upgrade-guide/v0.2.2-rc.5/session-agent/guide.md",
            "LLM adapter and session agent updates.",
        )
        self.assertIn("references/advanced-patterns.md", llm_files)

        fallback_files = sync_rc.map_guide_to_skill_files(
            "docs/upgrade-guide/v0.2.2-rc.5/misc-note/guide.md",
            "Unrelated cosmetic tweak.",
        )
        self.assertEqual(fallback_files, ["references/sources-and-versions.md"])

    def test_diff_guides_end_to_end_on_local_git_fixture(self) -> None:
        repo = self.root / "mock-dsh-repo"
        repo.mkdir()

        def git(*cmd: str) -> None:
            proc = subprocess.run(
                ["git", "-C", str(repo), *cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"git {cmd} failed: {proc.stderr}")

        git("init")
        git("config", "user.email", "test@example.com")
        git("config", "user.name", "Test User")

        # Initial commit at dsh-v0.2.2-rc.5
        (repo / "packages" / "core" / "tools" / "src").mkdir(parents=True)
        (repo / "packages" / "core" / "tools" / "src" / "index.ts").write_text("export const v = 1;\n", encoding="utf-8")
        old_guide = repo / "docs" / "upgrade-guide" / "v0.2.1-alpha.1" / "legacy-note"
        old_guide.mkdir(parents=True)
        (old_guide / "guide.md").write_text(
            '---\nkind: upgrade-guide\ndescription: "Old note."\n---\n# Legacy\n', encoding="utf-8"
        )
        git("add", ".")
        git("commit", "-m", "base release")
        git("tag", "dsh-v0.2.2-rc.5")

        # Second commit at dsh-v0.3.0-rc.1
        (repo / "packages" / "core" / "tools" / "src" / "index.ts").write_text("export const v = 2;\n", encoding="utf-8")
        (repo / "packages" / "boot" / "app-boot" / "src").mkdir(parents=True)
        (repo / "packages" / "boot" / "app-boot" / "src" / "profile.ts").write_text("export const p = 1;\n", encoding="utf-8")
        pwsh = repo / "packages" / "shell" / "tool-pwsh" / "src"
        pwsh.mkdir(parents=True)
        (pwsh / "index.ts").write_text("export const pwsh = true;\n", encoding="utf-8")
        new_guide = repo / "docs" / "upgrade-guide" / "v0.2.2-rc.5" / "ptc-tool-registry"
        new_guide.mkdir(parents=True)
        (new_guide / "guide.md").write_text(
            '---\nkind: upgrade-guide\ndescription: "PTC tools move to tool-registry-ptc."\n---\n# PTC Tool Registry\n',
            encoding="utf-8",
        )
        (new_guide / "guide.zh.md").write_text(
            '---\nkind: upgrade-guide\ndescription: "PTC 工具迁移到 tool-registry-ptc。"\n---\n# PTC 工具注册表迁移\n',
            encoding="utf-8",
        )
        (old_guide / "guide.md").write_text(
            '---\nkind: upgrade-guide\ndescription: "Old note revised."\n---\n# Legacy\n', encoding="utf-8"
        )
        git("add", ".")
        git("commit", "-m", "next rc")
        git("tag", "dsh-v0.3.0-rc.1")

        # JSON output
        res_json = self.run_cli(
            "diff-guides",
            "--source",
            repo,
            "--from",
            "dsh-v0.2.2-rc.5",
            "--to",
            "dsh-v0.3.0-rc.1",
            "--json",
        )
        self.assertEqual(res_json.returncode, 0, res_json.stderr)
        report = json.loads(res_json.stdout)
        self.assertEqual(report["guideCount"], 2)
        self.assertEqual(report["inWindowGuideCount"], 1)
        by_slug = {g["slug"]: g for g in report["guides"]}
        self.assertEqual(by_slug["ptc-tool-registry"]["zhTitle"], "PTC 工具注册表迁移")
        self.assertTrue(by_slug["ptc-tool-registry"]["inUpgradeWindow"])
        self.assertIn("references/tools.md", by_slug["ptc-tool-registry"]["affectedSkillFiles"])
        self.assertFalse(by_slug["legacy-note"]["inUpgradeWindow"])
        self.assertEqual(report["changedSurfaceCount"], 3)
        shell = next(s for s in report["surfaces"] if s["surface"] == "packages/shell/tool-pwsh/src")
        self.assertEqual(shell["filesChanged"], 1)
        self.assertIn("scripts/build_compatibility.py", shell["affectedSkillFiles"])
        self.assertIn("tests/source_contracts.test.mjs", shell["affectedSkillFiles"])

        # Markdown output
        res_md = self.run_cli(
            "diff-guides",
            "--source",
            repo,
            "--from",
            "dsh-v0.2.2-rc.5",
            "--to",
            "dsh-v0.3.0-rc.1",
        )
        self.assertEqual(res_md.returncode, 0, res_md.stderr)
        self.assertIn("PTC 工具注册表迁移", res_md.stdout)
        self.assertIn("packages/core/tools", res_md.stdout)
        self.assertIn("packages/boot/app-boot", res_md.stdout)


class NpmPayloadAnalysisTests(unittest.TestCase):
    def make_payloads(self) -> dict[str, dict[str, object]]:
        return {
            "@deepseek-ai/dsh": {
                "dist-tags": {"latest": "0.3.0-rc.1", "next": "0.3.0-rc.1", "alpha": "0.3.0-alpha.1"},
                "versions": {
                    "0.3.0-rc.1": {
                        "version": "0.3.0-rc.1",
                        "engines": {"node": "^24.22.3 || >=26.13.1"},
                        "dependencies": {
                            "@deepseek-ai/cordis": "~4.2.0",
                            "@deepseek-ai/schemastery": "~3.20.0",
                        },
                    }
                },
            },
            "@deepseek-ai/dsh-tools": {
                "dist-tags": {"latest": "0.0.1-rc.1", "next": "0.3.0-rc.1"},
                "versions": {
                    "0.0.1-rc.1": {"version": "0.0.1-rc.1"},
                    "0.3.0-rc.1": {
                        "version": "0.3.0-rc.1",
                        "dependencies": {"@deepseek-ai/schemastery": "~3.20.0"},
                    },
                },
            },
            "@deepseek-ai/cordis": {
                "dist-tags": {"latest": "4.2.1", "next": "4.2.0-alpha.4"},
                "versions": {
                    "4.1.0": {},
                    "4.2.0-alpha.4": {},
                    "4.2.0": {},
                    "4.2.1": {},
                    "4.3.0": {},
                },
            },
            "@deepseek-ai/schemastery": {
                "dist-tags": {"latest": "3.20.0", "next": "3.20.0-alpha.4"},
                "versions": {
                    "3.19.0": {},
                    "3.20.0-alpha.4": {},
                    "3.20.0": {},
                },
            },
        }

    def test_derives_recommended_versions_and_flags_dist_tag_pitfalls(self) -> None:
        report = sync_rc.analyze_npm_payloads("0.3.0-rc.1", self.make_payloads())
        rec = report["recommendedVersions"]
        self.assertEqual(rec["dsh"], "^0.3.0-rc.1")
        self.assertEqual(rec["node"], "^24.22.3 || >=26.13.1")
        # ~4.2.0 matches 4.2.1 (highest in 4.2.x, excludes 4.3.0)
        self.assertEqual(rec["@deepseek-ai/cordis"], "4.2.1")
        self.assertEqual(rec["@deepseek-ai/dsh-tools"], "0.3.0-rc.1")
        self.assertEqual(rec["@deepseek-ai/schemastery"], "3.20.0")
        self.assertEqual(rec["typescript"], "7.1.2")
        self.assertTrue(
            any("@deepseek-ai/dsh-tools" in w and "lags behind" in w for w in report["warnings"]),
            report["warnings"],
        )
        self.assertTrue(
            any("@deepseek-ai/cordis" in w and "older than" in w for w in report["warnings"]),
            report["warnings"],
        )

    def test_exact_dsh_flag_and_missing_version_warning(self) -> None:
        payloads = self.make_payloads()
        exact = sync_rc.analyze_npm_payloads("0.3.0-rc.1", payloads, exact_dsh=True, typescript_version="6.0.4")
        self.assertEqual(exact["recommendedVersions"]["dsh"], "0.3.0-rc.1")
        self.assertEqual(exact["recommendedVersions"]["typescript"], "6.0.4")

        missing = sync_rc.analyze_npm_payloads("0.9.9-rc.1", payloads)
        self.assertFalse(missing["packages"]["@deepseek-ai/dsh"]["published"])
        self.assertTrue(any("not published" in w for w in missing["warnings"]))


class ApplyVersionsTests(SyncRcTestBase):
    def test_dry_run_does_not_modify_files(self) -> None:
        baseline = self.write_json(self.root / "baseline.json", SAMPLE_BASELINE)
        versions_file = self.write_json(self.root / "versions.example.json", {
            "dsh": "0.2.2-rc.5",
            "node": ">=24.9.0",
            "@deepseek-ai/cordis": "4.1.0",
            "@deepseek-ai/dsh-tools": "0.2.2-rc.5",
            "@deepseek-ai/schemastery": "3.19.0",
            "typescript": "6.0.3",
        })
        before_baseline = baseline.read_bytes()
        before_versions = versions_file.read_bytes()

        res = self.run_cli(
            "apply-versions",
            "--tag",
            "dsh-v0.3.0-rc.2",
            "--version",
            "0.3.0-rc.2",
            "--commit",
            "abcdef1234567890abcdef1234567890abcdef12",
            "--versions-json",
            json.dumps(SAMPLE_VERSIONS),
            "--baseline",
            baseline,
            "--versions-file",
            versions_file,
            "--verified-at",
            "2026-12-15",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("DRY-RUN", res.stdout)
        self.assertIn("dsh-v0.3.0-rc.2", res.stdout)
        self.assertEqual(baseline.read_bytes(), before_baseline)
        self.assertEqual(versions_file.read_bytes(), before_versions)

    def test_write_atomically_updates_both_files_and_unwraps_inspect_output(self) -> None:
        baseline = self.write_json(self.root / "baseline.json", SAMPLE_BASELINE)
        versions_file = self.write_json(self.root / "versions.example.json", SAMPLE_VERSIONS)
        inspect_output = self.write_json(
            self.root / "inspect-out.json",
            {"recommendedVersions": SAMPLE_VERSIONS, "warnings": []},
        )

        res = self.run_cli(
            "apply-versions",
            "--tag",
            "dsh-v0.3.0-rc.2",
            "--version",
            "0.3.0-rc.2",
            "--commit",
            "ABCDEF1234567890ABCDEF1234567890ABCDEF12",
            "--versions-json",
            inspect_output,
            "--baseline",
            baseline,
            "--versions-file",
            versions_file,
            "--verified-at",
            "2026-12-15",
            "--write",
            "--json",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["written"])

        written_baseline = json.loads(baseline.read_text(encoding="utf-8"))
        self.assertEqual(written_baseline["releaseTag"], "dsh-v0.3.0-rc.2")
        self.assertEqual(written_baseline["version"], "0.3.0-rc.2")
        self.assertEqual(written_baseline["commit"], "abcdef1234567890abcdef1234567890abcdef12")
        self.assertEqual(written_baseline["verifiedAt"], "2026-12-15")
        self.assertEqual(written_baseline["dshRange"], "^0.3.0-rc.2")
        self.assertEqual(written_baseline["nodeRange"], "^24.22.3 || >=26.13.1")

        written_versions = json.loads(versions_file.read_text(encoding="utf-8"))
        self.assertEqual(written_versions, SAMPLE_VERSIONS)
        # No stray temp files left behind
        self.assertEqual([p.name for p in self.root.glob("*.tmp")], [])

    def test_apply_versions_rejects_invalid_inputs(self) -> None:
        baseline = self.write_json(self.root / "baseline.json", SAMPLE_BASELINE)
        versions_file = self.write_json(self.root / "versions.example.json", SAMPLE_VERSIONS)

        # Tag / version mismatch
        res = self.run_cli(
            "apply-versions",
            "--tag",
            "dsh-v0.3.0-rc.2",
            "--version",
            "0.3.0-rc.1",
            "--commit",
            "abcdef1234",
            "--versions-json",
            json.dumps(SAMPLE_VERSIONS),
            "--baseline",
            baseline,
            "--versions-file",
            versions_file,
        )
        self.assertEqual(res.returncode, 1)
        self.assertIn("does not match", res.stderr)

        # Invalid version value ('latest' / wildcard)
        for bad_val in ("latest", "*", "workspace:^", "1.x"):
            with self.subTest(bad_val=bad_val):
                bad_versions = dict(SAMPLE_VERSIONS, typescript=bad_val)
                res_bad = self.run_cli(
                    "apply-versions",
                    "--tag",
                    "dsh-v0.3.0-rc.2",
                    "--version",
                    "0.3.0-rc.2",
                    "--commit",
                    "abcdef1234",
                    "--versions-json",
                    json.dumps(bad_versions),
                    "--baseline",
                    baseline,
                    "--versions-file",
                    versions_file,
                )
                self.assertEqual(res_bad.returncode, 1)


class RepoBaselineSanityTests(unittest.TestCase):
    def test_checked_in_baseline_json_is_valid(self) -> None:
        baseline_path = SKILL_ROOT / "assets" / "baseline.json"
        self.assertTrue(baseline_path.is_file(), "assets/baseline.json must exist")
        data = json.loads(baseline_path.read_text(encoding="utf-8"))
        for key in ("repo", "channel", "releaseTag", "version", "commit", "verifiedAt", "dshRange", "nodeRange"):
            self.assertIn(key, data)
            self.assertIsInstance(data[key], str)
            self.assertTrue(data[key].strip())
        self.assertEqual(sync_rc.rc_tag_to_version(data["releaseTag"]), data["version"])
        self.assertRegex(data["commit"], sync_rc.COMMIT_RE)
        versions = json.loads((baseline_path.parent / "versions.example.json").read_text(encoding="utf-8"))
        self.assertEqual(versions["dsh"], data["dshRange"])
        self.assertEqual(versions["node"], data["nodeRange"])
        self.assertEqual(versions["@deepseek-ai/dsh-tools"], data["version"])


if __name__ == "__main__":
    unittest.main()
