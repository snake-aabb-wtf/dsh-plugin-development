#!/usr/bin/env python3
"""Check the offline DSH matrix against pinned upstream Git objects. No checkout or network required."""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys

from sync_rc import atomic_write_text, parse_rc_tag

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "legacy"
OUTPUT = LEGACY / "compatibility.json"

# All paths are relative to the upstream Git root.
FILES = {
    "manifest": "package.json",
    "tools": "packages/core/tools/src/index.ts",
    "dsl": "packages/core/tools/src/schema.ts",
    "events": "vendor/cordis/src/events.ts",
    "timer": "vendor/timer/src/index.ts",
    "jobRegistry": "packages/jobs/jobs/src/index.ts",
    "agent": "packages/core/agent/src/index.ts",
    "agentEvents": "packages/core/agent/src/runtime-types.ts",
    "subagent": "packages/subagent/subagent/src/types.ts",
    "persistence": "packages/session/session-persistence/src/index.ts",
    "workspaceTypes": "packages/workspace/workspace/src/types.ts",
    "fiber": "vendor/cordis/src/fiber.ts",
    "jobTypes": "packages/jobs/jobs/src/types.ts",
    "boot": "apps/cli/src/profile-boot.ts",
    "profile": "packages/boot/app-boot/src/profile.ts",
    "cli": "apps/cli/src/plugin.ts",
    "llm": "packages/llm/llm/src/index.ts",
    "llmTypes": "packages/llm/llm/src/types.ts",
    "deepseek": "packages/llm/llm-deepseek/src/translate.ts",
    "bash": "packages/shell/tool-bash/src/index.ts",
    "pwsh": "packages/shell/tool-pwsh/src/index.ts",
    "terminal": "packages/client/ui-tool/src/client/tool/models/terminal-card-model.ts",
    "base": "packages/bundle/base/cordis.patch.yml",
    "sidebar": "packages/client/ui-sidebar/src/client/contract/slots.ts",
    "workspace": "packages/client/ui-workspace/src/client/contract/slots.ts",
    "questions": "packages/interaction/user-questions/src/index.ts",
}
OPTIONAL = {
    "presentation": "packages/core/agent-tool-presentation/package.json",
    "ptcNodeConfig": "packages/ptc-runtime/ptc-runtime-node/src/config.ts",
    "toolTypes": "packages/core/tools/src/types.ts",
    "hmr": "packages/boot/hmr/src/index.ts",
    "vendorHmr": "vendor/hmr/src/index.ts",
    "compat": "packages/boot/app-boot/src/plugin-compatibility.ts",
    "manager": "packages/boot/plugin-manager/src/types.ts",
    "contracts": "packages/core/tools/src/contracts.ts",
    "pipeline": "packages/core/tools/src/pipeline.ts",
    "platform": "packages/boot/app-boot/src/bundle-platform.ts",
    "executor": "packages/core/tool-executor-native/src/index.ts",
    "registry": "packages/core/tool-registry-native/src/index.ts",
    "executorPtc": "packages/core/tool-executor-ptc/src/config.ts",
    "registryPtc": "packages/core/tool-registry-ptc/src/config.ts",
    "jobErrors": "packages/jobs/jobs/src/error.ts",
    "doc": "packages/preset/agent-preset/skills/dsh-doc/SKILL.md",
    "chat": "packages/bundle/web-app/presets/chat.patch.yml",
    "cua": "packages/computer-use/cua/src/index.ts",
    "cuaConfig": "packages/computer-use/cua/src/config.ts",
}


def read_sources(repo: Path, tag: str, commit: str) -> dict[str, str]:
    """Read the tag without changing the developer's working tree or loading upstream code."""
    git = ["git", "-C", str(repo)]
    actual = subprocess.check_output([*git, "rev-parse", "--verify", tag + "^{commit}"]).decode().strip()
    if actual != commit:
        raise ValueError(f"{tag}: expected {commit}, found {actual}")
    paths = FILES | OPTIONAL
    names = "".join(f"{commit}:{path}\n" for path in paths.values()).encode()
    data = BytesIO(subprocess.check_output([*git, "cat-file", "--batch"], input=names))
    sources = {}
    for key, path in paths.items():
        header = data.readline().split()
        if header[-1:] == [b"missing"] and key in OPTIONAL:
            sources[key] = ""
        elif len(header) == 3 and header[1] == b"blob":
            sources[key] = data.read(int(header[2])).decode("utf-8")
            if data.read(1) != b"\n":
                raise ValueError(f"{tag}: truncated {path}")
        else:
            raise ValueError(f"{tag}: missing or invalid {path}")
    return sources


def capabilities(s: dict[str, str]) -> dict:
    """Record declaration-level evidence. Reject unknown shapes instead of guessing a release range."""
    def require(key: str, *tokens: str) -> None:
        for token in tokens:
            if token not in s[key]:
                raise ValueError(f"review {key}: expected {token!r}")

    def variant(key: str, first: str, second: str) -> bool:
        if (first in s[key]) == (second in s[key]):
            raise ValueError(f"review {key}: expected exactly one of {first!r}, {second!r}")
        return first in s[key]

    single = variant("tools", "execute(exec: ToolExecutionInput)", "execute(input: ToolBatchInput)")
    modes = []
    integrated_ptc = None
    if single:
        # In early releases ToolRuntime implements both presentations in dsh-tools.
        require("tools", "export class ToolRuntime", "presentAs(mode:", "maxParallelSubCalls:")
        s = {**s, "contracts": s["tools"]}
        declaration = re.search(r"^export type ToolPresentationMode = (.+)$", s["tools"], re.MULTILINE)
        if not declaration or s["executor"] or s["registry"]:
            raise ValueError("review single-call tool presentation")
        modes = re.findall(r"'(\w+)'", declaration[1])
        if not {"native", "ptc"}.issubset(modes):
            raise ValueError("unknown tool presentation modes")
        native = ptc = "@deepseek-ai/dsh-tools"
        root_method = None
        ptc_config = s["tools"]
        code_runtime = variant("tools", "this.ctx.get('codeRuntime')", "this.ctx.get('ptcRuntime')")
        integrated_ptc = "codeRuntime" if code_runtime else "ptcRuntime"
    else:
        registry = variant("tools", "setRoot(registry:", "setExecutor(executor:")
        kind = "registry" if registry else "executor"
        require(kind, "ctx.tools.setRoot(" if registry else "ctx.tools.setExecutor(")
        native = f"@deepseek-ai/dsh-tool-{kind}-native"
        ptc = f"@deepseek-ai/dsh-tool-{kind}-ptc"
        root_method = "setRoot" if registry else "setExecutor"
        ptc_config = s[kind + "Ptc"]
    require("dsl", "function defineTool", "required?: true", "Promise<InferValue<NoInfer<O>>>")
    require("contracts", "readonly output: ToolOutputDefinition", "render(args: unknown, value: JsonValue)")
    nested_meta = variant("tools" if single else "pipeline",
                          "if (tool.output.presentationMeta !== undefined)",
                          "if (exec.parent === undefined && tool.output.presentationMeta !== undefined)")
    parent = variant("contracts", "readonly parent?: ToolCallParent", "readonly parent?: ToolExecutionToken")
    structured = variant("contracts", "=> string | ToolGuardDenial | undefined",
                         "Readonly<ToolExecution>) => string | undefined")
    require("fiber", "effect(execute:", "readonly dispose: () => Promise<void>")
    aggregate = "one or more listeners of event" in s["events"]
    if not aggregate:
        variant("events", "this.dispatch('emit', args).map(cb => cb(...args))",
                "for (const callback of callbacks) Reflect.apply")
    managed = bool(s["manager"])
    commands = ["add", "remove"]
    engines = False
    if managed:
        require("hmr", "profile.patchPath", "join(profile.home, PROFILE_PATCH_FILENAME)", "hmr/reload",
                "manifestPath", "watchConfig(manifestPath")
        require("cli", "runPluginCommand", "'allow-version'", "'version-exemptions'", "'revoke-version'")
        commands.extend(["allow-version", "version-exemptions", "revoke-version"])
        require("compat", "includePrerelease: true", "peerDependencies")
        engines = "Object.hasOwn(engines, 'dsh')" in s["compat"]
        if not engines:
            require("compat", "if (!Object.hasOwn(fields, 'peerDependencies')) return undefined")
        require("manager", "export interface BundleInfo")
        require("profile", "bundlePatchFiles(", "bundlePatchPaths(", "evaluatePluginCompatibility(")
    else:
        if not single or s["compat"] or s["hmr"]:
            raise ValueError("review unmanaged profile loader")
        require("cli", "function runPlugin(", "spawnSync('pnpm'", "reconcilePlugins(before, dir)")
        require("profile", "const patchPath = join(packageDir, declared)", "DEFAULT_PROFILE_PATCH_RELOAD")
        require("vendorHmr", "hmr/reload", "registerConfig(")
        require("boot", "composed.profile.patchReload === 'live'", "filename: composed.profile.patchPath",
                "filename: homePatchPath()", "@deepseek-ai/cordis-plugin-hmr", "...composed.overlays")
    fiber_task = "task<T>(callback: () => Awaitable<T>)" in s["fiber"]
    if fiber_task:
        require("fiber", "get signal(): AbortSignal", "await Promise.allSettled(execution.tasks)")
    timer = variant("timer", "super(ctx, 'std:timer')", "super(ctx, 'timer')")
    boolean_options = variant("events", "options?: boolean | EventOptions", "options?: EventOptions")
    factory_start = variant("agent", "start(ownerCtx: Context, request: AgentStartRequest)", "resume(ownerCtx: Context,")
    finished = variant("agentEvents", "'agent/request-finish'(", "'agent/request-error'(")
    workspace_env = variant("workspaceTypes", "readonly defaultEnvironmentId: EnvironmentId",
                            "status(): Promise<'ok' | 'missing-dir'>")
    deletion = "abstract reserveDeletion(" in s["persistence"]
    if deletion != ("abstract capabilities(): SessionPersistenceCapabilities" in s["persistence"]):
        raise ValueError("review SessionPersistence deletion capability")
    detach = "abstract detach(id: JobId, caller?: SessionId): void" in s["jobRegistry"]
    if detach != ("'detached'" in s["jobTypes"]) or detach != ("attached?: boolean" in s["jobTypes"]):
        raise ValueError("review JobRegistry.detach and JobSpec.attached")
    # This is the tool package's own augmentation site, when one exists.
    augmentation = re.search(r"declare module '(@deepseek-ai/dsh-llm(?:/types)?)' \{\s*interface MessageSourceMap",
                             s["toolTypes"] + "\n" + s["tools"])
    ptc_modes = None
    if s["ptcNodeConfig"]:
        ptc_modes = variant("ptcNodeConfig", "executionMode?: 'per-call'", "executionMode?: 'persistent-in-memory'")
        if not ptc_modes:
            require("ptcNodeConfig", "scoped-repl is the only execution mode")
    agent_owner = variant("jobTypes", "owner?: Agent", "owner?: SessionId")
    require("jobTypes", "run(): JobHooks" if agent_owner else "run(job: JobHandle): JobHooks")
    update_field = None
    if not single:
        update_field = "update" if variant("manager", "update?: 'registry' | 'git'", "updatable: boolean") else "updatable"
    elif re.search(r"^  updat(?:e|able)\??:", s["manager"], re.MULTILINE):
        raise ValueError("review early BundleInfo update fields")
    builtin = variant("llm", "constructor(message: string, code: BuiltinLlmFailureCode",
                      "constructor(message: string, code: string")
    if "function mapFinishReason(" in s["deepseek"]:
        require("deepseek", "mapFinishReason(choice.finish_reason)", "code: reason.toUpperCase()")
        refusal = None  # Chat Completions has no Messages delta.stop_reason field.
    else:
        require("deepseek", "default: return malformed(", "MALFORMED_RESPONSE")
        refusal = "CONTENT_REFUSED" if "delta.stop_reason === 'refusal'" in s["deepseek"] else "MALFORMED_RESPONSE"
    bash_optional = variant("bash", "args.description?.trim()", "args.description.trim()")
    pwsh_optional = variant("pwsh", "args.description?.trim()", "args.description.trim()")
    # Model-facing required fields are independent of execution and replay validation.
    if pwsh_optional:
        require("pwsh", "description?: string", "required: ['description', 'command']")
    elif not re.search(r"description: \{\s*type: 'string',\s*required: true", s["pwsh"]):
        raise ValueError("review pwsh description schema")
    require("terminal", "name !== 'bash' && name !== 'pwsh'", "if (description === undefined)", "persistent: true")
    pwsh_cwd = "if (!oneShot) return" in s["terminal"]
    if pwsh_cwd:
        require("terminal", "const oneShot = 'kind' in block && recordedAbsolutePath(block.meta, 'cwd') !== undefined")
    else:
        variant("terminal", "const oneShotBash = name === 'bash' &&",
                "description: undefined, workdir: undefined, persistent: true")
    promotion = "PROMOTED_MARKER.test(output)" in s["terminal"]
    if promotion:
        require("terminal", "moved to background job", "|| isStatuslessShellCall(block)) return null")
    else:
        variant("terminal", "|| isSpilledShellCall(block)) return null", "&& call.persistent)) return null")
    provider = re.search(r"^\s*searchProvider:\s*(\S+)", s["base"], re.MULTILINE)
    allow = re.search(r"^\s*allow:\s*\[([^\]]*)\]", s["chat"], re.MULTILINE)
    if "allow:" in s["chat"] and not allow:
        raise ValueError("review the Chat preset allow list")
    built_in = "migrateCuaBundle" in s["profile"]
    if built_in:
        enabled = variant("cua", "enabled: Schema.boolean().default(true)", "enabled: Schema.boolean().default(false)")
        offer = variant("cuaConfig", "offerSkill: Schema.boolean().default(true)",
                        "offerSkill: Schema.boolean().default(false)")
    return {
        "tools": {
            "nativePackage": native,
            "ptcPackage": ptc,
            "rootMethod": root_method,
            "integratedPtcService": integrated_ptc,
            "toolsConfigModes": modes,
            "executeInput": "ToolExecutionInput" if single else "ToolBatchInput",
            "defineTool": {"requiredField": "required: true", "executeReturns": "canonical",
                           "output": ["schema", "render"]},
            "parent": "ToolCallParent" if parent else "ToolExecutionToken",
            "registrationWhen": "options: ToolRegistrationOptions" in s["tools"],
            "structuredGuardDenial": structured,
            "postBlockInfo": "kind: 'block'; feedback: ContentBlock[]; info?:" in s["contracts"],
            "contextUnavailableError": "class ToolContextUnavailableError" in s["contracts"],
            "getRegistration": "getRegistration(name: string, scope?: ScopeKey)" in s["tools"],
            "nativeAllow": "allow?: string[]" in s["registry"],
            "ptcMaxSubCallsPerMinute": "maxSubCallsPerMinute:" in ptc_config,
            "nestedPresentationMeta": nested_meta,
            "jobOwner": "Agent" if agent_owner else "SessionId",
            "jobHandle": not agent_owner,
            "jobDetach": detach,
            "agentToolPresentation": bool(s["presentation"]),
            "ptcNodeSelectableMode": ptc_modes,
            "projectContent": "projectContent?(" in s["dsl"],
            "jobError": "class JobError" in s["jobErrors"],
            "bashExecutionRequiresDescription": not bash_optional,
            "pwshModelRequiresDescription": True,
            "pwshExecutionRequiresDescription": not pwsh_optional,
        },
        "agent": {"factoryStart": factory_start,
                  "requestEvent": "agent/request-finish" if finished else "agent/request-error",
                  "subagentOutputSchema": "readonly outputSchema?: ObjectJsonSchema" in s["subagent"]},
        "session": {"persistenceDeletion": deletion, "workspaceEnvironment": workspace_env},
        "cordis": {"effect": True, "asyncDispose": True, "fiberTask": fiber_task,
                   "timerService": "std:timer" if timer else "timer", "booleanEventOptions": boolean_options,
                   "emitSyncFailure": "AggregateError" if aggregate else "fail-fast"},
        "hmr": {"moduleReload": True, "profilePatch": True, "homePatch": True,
                "cliPatch": "profile.overlayPaths" in s["hmr"], "bundleList": managed,
                "package": "@deepseek-ai/dsh-hmr" if managed else "@deepseek-ai/cordis-plugin-hmr"},
        "plugins": {
            "cli": commands, "bundlePatchArray": managed, "pluginManager": managed,
            "versionCheck": "engines-or-peers" if engines else "peers" if managed else "none",
            "skippedBundles": "skippedBundles: SkippedBundle[]" in s["profile"],
            "enginesDshPrecedence": engines, "includePrerelease": True if managed else None,
            "bundleInfoField": update_field, "bundlePlatforms": bool(s["platform"]),
            "wslPlatform": "'wsl'" in s["platform"], "dshDoc": bool(s["doc"]),
        },
        "llm": {
            "constructorCode": "BuiltinLlmFailureCode" if builtin else "string",
            "fromFailure": "static fromFailure(" in s["llm"],
            "toolHistory": "toolHistory?: ToolHistory" in s["llmTypes"],
            "deepseekRefusal": refusal,
            "toolMessageSourceModule": augmentation[1] if augmentation else None,
        },
        "baseSearchProvider": provider[1] if provider else None,
        "webChatAllow": [name.strip() for name in allow[1].split(",") if name.strip()] if allow else None,
        "builtInCua": {"enabled": enabled, "offerSkill": offer} if built_in else None,
        "client": {"sidebarSessionAction": "'sidebar.session.action':" in s["sidebar"],
                   "workspaceHeaderAction": "'sidebar.workspaces.header.action':" in s["workspace"],
                   "workspacePickerFactory": "'workspace.picker':" in s["workspace"],
                   "pwshOneShotFromRecordedCwd": pwsh_cwd,
                   "shellPromotionWithoutExitStatus": promotion,
                   "blockingQuestionTimeout": "watchTimeout(" in s["questions"]},
    }


def build(repo: Path) -> dict:
    current = json.loads((ROOT / "assets/baseline.json").read_text(encoding="utf-8"))["version"]
    archived = json.loads((LEGACY / "index.json").read_text(encoding="utf-8"))["versions"]
    versions = {}
    for version in sorted({*archived, current}, key=lambda v: parse_rc_tag("dsh-v" + v)):
        tag = "dsh-v" + version
        if not parse_rc_tag(tag):
            raise ValueError(f"invalid release {version}")
        kit = ROOT if version == current else LEGACY / version
        baseline = json.loads((kit / "assets/baseline.json").read_text(encoding="utf-8"))
        deps = json.loads((kit / "assets/versions.example.json").read_text(encoding="utf-8"))
        commit = baseline["commit"]
        if (baseline["version"] != version or baseline["releaseTag"] != tag
                or deps["dsh"] != baseline["dshRange"] or deps["node"] != baseline["nodeRange"]
                or deps["@deepseek-ai/dsh-tools"] != version
                or (version in archived and archived[version]["commit"] != commit)):
            raise ValueError(f"{version}: inconsistent release metadata")
        source = read_sources(repo, tag, commit)
        if json.loads(source["manifest"])["version"] != version:
            raise ValueError(f"{tag}: unexpected manifest version")
        try:
            versions[version] = {"releaseTag": tag, "commit": commit, "scaffoldVersions": deps, **capabilities(source)}
        except ValueError as error:
            raise ValueError(f"{tag}: {error}") from error
    return {"schemaVersion": 1, "current": current, "versions": versions}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Upstream repo with all indexed release tags")
    parser.add_argument("--write", action="store_true", help="Replace compatibility.json after all checks")
    args = parser.parse_args()
    try:
        matrix = build(args.source)
        if args.write:
            atomic_write_text(OUTPUT, json.dumps(matrix, indent=2, ensure_ascii=False) + "\n")
        elif matrix != json.loads(OUTPUT.read_text(encoding="utf-8")):
            raise ValueError("matrix is stale. Review upstream changes before using --write")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{'Wrote' if args.write else 'Verified'} {len(matrix['versions'])} releases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
