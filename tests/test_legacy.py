"""Offline checks for release routing and standalone historical developer kits."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "legacy"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def cli(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


class LegacyTests(unittest.TestCase):
    def setUp(self):
        parent = Path(os.environ.get("DSH_SKILL_TEST_TMP", Path.cwd() / "work"))
        parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name).resolve()
        self.versions = read(LEGACY / "index.json")["versions"]
        self.current = read(ROOT / "assets/baseline.json")["version"]

    def test_complete_independent_snapshots(self):
        expected = {f"{series}-rc.{i}" for series, count in (
            ("0.1.2", 1), ("0.1.5", 3), ("0.1.7", 2),
            ("0.2.0", 2), ("0.2.1", 5), ("0.2.2", 5), ("0.3.0", 5)
        ) for i in range(1, count + 1)}
        self.assertTrue(expected <= self.versions.keys())
        self.assertEqual(set(self.versions), {p.name for p in LEGACY.iterdir() if p.is_dir()})
        self.assertNotIn(self.current, self.versions)
        for version, entry in self.versions.items():
            with self.subTest(version=version):
                kit = LEGACY / version
                self.assertEqual(entry["guide"], f"{version}/GUIDE.md")
                self.assertFalse(list(kit.rglob("SKILL.md")))
                self.assertTrue(read(kit / "evals/evals.json")["evals"])
                base = read(kit / "assets/baseline.json")
                deps = read(kit / "assets/versions.example.json")
                self.assertEqual(base["version"], version)
                self.assertEqual(entry["releaseTag"], f"dsh-v{version}")
                self.assertEqual(base["releaseTag"], entry["releaseTag"])
                self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$")
                self.assertEqual(base["commit"], entry["commit"])
                self.assertEqual(base["dshRange"], deps["dsh"])
                self.assertEqual(base["nodeRange"], deps["node"])
                self.assertEqual(deps["@deepseek-ai/dsh-tools"], version)
                for name in ("GUIDE.md", "CHANGELOG.md", "tests/test_tools.py", "tests/source_contracts.test.mjs",
                             "assets/tool-plugin/tests/plugin.test.mjs", "assets/tool-plugin/tsconfig.json"):
                    self.assertTrue((kit / name).is_file(), name)
                for topic in ("basics-config", "tools", "tool-advanced", "runtime", "services-events",
                              "advanced-patterns", "packaging", "profile-integration", "verification",
                              "sources-and-versions"):
                    self.assertTrue((kit / f"references/{topic}.md").is_file(), topic)
                for doc in kit.rglob("*.md"):
                    text = re.sub(r"```.*?```|`[^`\n]+`", "", doc.read_text(encoding="utf-8"), flags=re.S)
                    for link in re.findall(r"\]\(([^)]+)\)", text):
                        if "://" not in link and not link.startswith("#"):
                            target = (doc.parent / link.split("#")[0]).resolve()
                            self.assertTrue(target.is_relative_to(kit.resolve()) and target.is_file(), (doc, link))

    def test_matrix_matches_every_kit_and_the_current_release(self):
        matrix = read(LEGACY / "compatibility.json")
        self.assertEqual(matrix["schemaVersion"], 1)
        self.assertEqual(matrix["current"], self.current)
        self.assertEqual(set(matrix["versions"]), {*self.versions, self.current})
        for version, row in matrix["versions"].items():
            with self.subTest(version=version):
                kit = ROOT if version == self.current else LEGACY / version
                base = read(kit / "assets/baseline.json")
                self.assertEqual(row["releaseTag"], base["releaseTag"])
                self.assertEqual(row["commit"], base["commit"])
                self.assertEqual(row["scaffoldVersions"], read(kit / "assets/versions.example.json"))
                self.assertEqual(row["tools"]["defineTool"]["executeReturns"], "canonical")
                self.assertTrue({"add", "remove"} <= set(row["plugins"]["cli"]))
                self.assertTrue(row["cordis"]["asyncDispose"])
                self.assertTrue(row["hmr"]["profilePatch"])

    def test_single_call_runtime_and_transition_to_batches(self):
        rows = read(LEGACY / "compatibility.json")["versions"]
        for series, count in (("0.1.2", 1), ("0.1.5", 3), ("0.1.7", 2), ("0.2.0", 2), ("0.2.1", 5)):
            for rc in range(1, count + 1):
                version = f"{series}-rc.{rc}"
                with self.subTest(version=version):
                    tools = rows[version]["tools"]
                    plugins = rows[version]["plugins"]
                    self.assertEqual(tools["executeInput"], "ToolExecutionInput")
                    self.assertEqual(tools["nativePackage"], "@deepseek-ai/dsh-tools")
                    self.assertEqual(tools["ptcPackage"], tools["nativePackage"])
                    self.assertIsNone(tools["rootMethod"])
                    self.assertFalse(tools["registrationWhen"])
                    modes = ["native", "ptc"] + (["both"] if series != "0.2.1" else [])
                    self.assertEqual(tools["toolsConfigModes"], modes)
                    self.assertEqual(tools["nestedPresentationMeta"], series == "0.2.1")
                    self.assertEqual(plugins["enginesDshPrecedence"], series == "0.2.1")
                    self.assertFalse(plugins["bundlePlatforms"])
                    self.assertIsNone(plugins["bundleInfoField"])
        batch = rows["0.2.2-rc.1"]
        self.assertEqual(batch["tools"]["executeInput"], "ToolBatchInput")
        self.assertEqual(batch["tools"]["toolsConfigModes"], [])
        self.assertTrue(batch["plugins"]["bundlePlatforms"])

    def test_early_profiles_and_jobs(self):
        rows = read(LEGACY / "compatibility.json")["versions"]
        for version in ("0.1.2-rc.1", "0.1.5-rc.1", "0.1.5-rc.2", "0.1.5-rc.3",
                        "0.1.7-rc.1", "0.1.7-rc.2"):
            with self.subTest(version=version):
                managed = version.startswith("0.1.7")
                row = rows[version]
                plugins, hmr, tools = row["plugins"], row["hmr"], row["tools"]
                self.assertEqual(plugins["versionCheck"], "peers" if managed else "none")
                self.assertIs(plugins["includePrerelease"], True if managed else None)
                self.assertIs(plugins["pluginManager"], managed)
                self.assertIs(plugins["bundlePatchArray"], managed)
                self.assertIs(plugins["skippedBundles"], version == "0.1.7-rc.2")
                self.assertIs("allow-version" in plugins["cli"], managed)
                self.assertIs(hmr["bundleList"], managed)
                self.assertFalse(hmr["cliPatch"])
                package = "dsh-hmr" if managed else "cordis-plugin-hmr"
                self.assertEqual(hmr["package"], "@deepseek-ai/" + package)
                self.assertEqual(tools["jobOwner"], "SessionId" if managed else "Agent")
                self.assertIs(tools["jobHandle"], managed)
                self.assertEqual(tools["integratedPtcService"], "ptcRuntime" if managed else "codeRuntime")
                self.assertIs(tools["projectContent"], managed)
                self.assertIs(row["llm"]["toolHistory"], version == "0.1.7-rc.2")
                self.assertEqual(row["llm"]["deepseekRefusal"], "MALFORMED_RESPONSE" if managed else None)
        self.assertEqual(rows["0.2.1-rc.1"]["plugins"]["versionCheck"], "engines-or-peers")

    def test_release_boundaries(self):
        rows = read(LEGACY / "compatibility.json")["versions"]
        one, two, three, four, five = (rows[f"0.2.2-rc.{i}"] for i in range(1, 6))
        for row, supported in ((one, False), (two, True)):
            for feature in ("structuredGuardDenial", "contextUnavailableError", "postBlockInfo",
                            "jobError", "ptcMaxSubCallsPerMinute"):
                self.assertIs(row["tools"][feature], supported)
            self.assertIs(row["llm"]["fromFailure"], supported)
            self.assertIs(row["plugins"]["wslPlatform"], supported)
        self.assertEqual(one["plugins"]["bundleInfoField"], "updatable")
        self.assertEqual(two["plugins"]["bundleInfoField"], "update")
        self.assertFalse(two["client"]["workspacePickerFactory"])
        self.assertTrue(three["client"]["workspacePickerFactory"])
        self.assertEqual(three["llm"]["deepseekRefusal"], "MALFORMED_RESPONSE")
        self.assertEqual(four["llm"]["deepseekRefusal"], "CONTENT_REFUSED")
        self.assertEqual(one["baseSearchProvider"], "deepseek-official")
        self.assertEqual(four["baseSearchProvider"], "deepseek-search-api")
        self.assertIsNone(five["baseSearchProvider"])
        r1, r2, r3, r4, r5 = (rows[f"0.3.0-rc.{i}"] for i in range(1, 6))
        for row, method, emit, watch in ((five, "setExecutor", "fail-fast", False),
                                         (r1, "setRoot", "AggregateError", True)):
            self.assertEqual(row["tools"]["rootMethod"], method)
            self.assertEqual(row["cordis"]["emitSyncFailure"], emit)
            self.assertIs(row["hmr"]["cliPatch"], watch)
        self.assertIsNone(r1["builtInCua"])
        self.assertFalse(r2["builtInCua"]["enabled"])
        self.assertFalse(r2["tools"]["nativeAllow"])
        self.assertTrue(r3["tools"]["nativeAllow"])
        self.assertTrue(r3["builtInCua"]["enabled"])
        self.assertEqual(r3["webChatAllow"], ["web_search", "web_fetch"])
        self.assertTrue(r3["tools"]["bashExecutionRequiresDescription"])
        for row in (r4, r5):
            self.assertFalse(row["tools"]["bashExecutionRequiresDescription"])
            self.assertTrue(row["tools"]["pwshModelRequiresDescription"])
        for row, supported in ((r4, False), (r5, True)):
            self.assertIs(row["tools"]["pwshExecutionRequiresDescription"], not supported)
            self.assertIs(row["client"]["pwshOneShotFromRecordedCwd"], supported)
            self.assertIs(row["client"]["shellPromotionWithoutExitStatus"], supported)

    def test_04_release_boundaries(self):
        rows = read(LEGACY / "compatibility.json")["versions"]
        for version, modern in (("0.3.0-rc.5", False), ("0.4.0-rc.1", True)):
            with self.subTest(version=version):
                row = rows[version]
                self.assertEqual(row["tools"]["rootMethod"], "setRoot")
                self.assertEqual(row["tools"]["executeInput"], "ToolBatchInput")
                self.assertIs(row["tools"]["agentToolPresentation"], not modern)
                self.assertIs(row["tools"]["ptcNodeSelectableMode"], not modern)
                self.assertIs(row["tools"]["jobDetach"], modern)
                self.assertIs(row["tools"]["getRegistration"], modern)
                self.assertEqual(row["cordis"]["timerService"], "std:timer" if modern else "timer")
                self.assertIs(row["cordis"]["booleanEventOptions"], not modern)
                self.assertIs(row["cordis"]["fiberTask"], modern)
                self.assertIs(row["agent"]["factoryStart"], modern)
                self.assertIs(row["agent"]["subagentOutputSchema"], not modern)
                self.assertEqual(row["agent"]["requestEvent"], "agent/request-finish" if modern else "agent/request-error")
                self.assertIs(row["session"]["persistenceDeletion"], modern)
                self.assertIs(row["session"]["workspaceEnvironment"], modern)
                self.assertIs(row["client"]["workspaceHeaderAction"], modern)
                module = "@deepseek-ai/dsh-llm" + ("/types" if modern else "")
                self.assertEqual(row["llm"]["toolMessageSourceModule"], module)
        self.assertIsNone(rows["0.1.2-rc.1"]["tools"]["ptcNodeSelectableMode"])

    def test_target_and_standalone_generation(self):
        for version in [*self.versions, self.current]:
            with self.subTest(version=version):
                source = ROOT if version == self.current else LEGACY / version
                output = self.temp / version / "工程 demo"
                options = ["--name", "@example/demo", "--output", output]
                generated = cli(ROOT / "scripts/scaffold.py", *options, "--target", version)
                self.assertEqual(generated.returncode, 0, generated.stderr)
                deps = read(source / "assets/versions.example.json")
                package = read(output / "package.json")
                self.assertEqual(package["engines"], {"dsh": deps["dsh"], "node": deps["node"]})
                self.assertEqual(package["peerDependencies"]["@deepseek-ai/dsh-tools"], version)
                if source == ROOT:
                    continue
                kit = self.temp / version / "standalone"
                shutil.copytree(source, kit)
                direct = self.temp / version / "direct"
                result = cli(kit / "scripts/scaffold.py", "--name", "@example/demo", "--output", direct,
                             "--versions", kit / "assets/versions.example.json")
                self.assertEqual(result.returncode, 0, result.stderr)
                for file in direct.rglob("*"):
                    if file.is_file() and file.name != "cordis.local.yml":
                        self.assertEqual(file.read_bytes(), (output / file.relative_to(direct)).read_bytes())
                audit = cli(kit / "scripts/audit_bundle.py", direct, "--json")
                self.assertEqual(audit.returncode, 0, audit.stderr)
                self.assertTrue(json.loads(audit.stdout)["ok"])

    def test_invalid_target_never_falls_back(self):
        output = self.temp / "unknown"
        for args in (["--target", "0.0.1-rc.90"], ["--target", "../0.3.0-rc.1"],
                     ["--target", self.current, "--versions", ROOT / "assets/versions.example.json"]):
            result = cli(ROOT / "scripts/scaffold.py", "--name", "demo", "--output", output, *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_archive_preview_write_and_refuse_overwrite(self):
        repo = self.temp / "repo"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "work", "__pycache__", "legacy"))
        (repo / "legacy").mkdir()
        index = repo / "legacy/index.json"
        index.write_text('{"versions": {}}', encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
        notes = self.temp / "notes.md"
        notes.write_text("# Release notes", encoding="utf-8")
        args = [repo / "scripts/sync_rc.py", "archive", "--notes", notes]
        target = repo / "legacy" / self.current
        preview = cli(*args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse(target.exists())
        self.assertEqual(read(index)["versions"], {})
        result = cli(*args, "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.current, read(index)["versions"])
        self.assertFalse((target / "SKILL.md").exists())
        self.assertNotIn("legacy/index.json", (target / "GUIDE.md").read_text(encoding="utf-8"))
        self.assertTrue((target / "assets/tool-plugin/src/index.ts").is_file())
        self.assertFalse((target / "legacy").exists())
        notes.write_text("changed", encoding="utf-8")
        self.assertNotEqual(cli(*args, "--write").returncode, 0)
        self.assertEqual((target / "CHANGELOG.md").read_text(encoding="utf-8").strip(), "# Release notes")
