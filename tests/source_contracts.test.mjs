/**
 * Optional upstream characterization tests; Node ^24.22.3 || >=26.13.1, standard library only.
 * Run: DSH_SOURCE_ROOT=/checkout node --test tests/source_contracts.test.mjs
 * No source checkout configured means SKIP, never source validation success.
 *
 * Pure readers and selected job methods execute verbatim extracted source after
 * Node's TypeScript stripping. External profile resolution/compatibility and job
 * scope/policy/session logging, shell escalation and spill detection are stubbed.
 * Cordis and Cosmokit load raw checkout source through Node hooks. These tests
 * install no dependencies and omit full launcher, live producer, output pump,
 * and plugin lifecycle integration.
 */
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import * as fs from 'node:fs'
import { registerHooks, stripTypeScriptTypes } from 'node:module'
import * as path from 'node:path'
import test from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const sourceRoot = process.env.DSH_SOURCE_ROOT && path.resolve(process.env.DSH_SOURCE_ROOT)
const boot = 'packages/boot/app-boot/src/'
const jobs = 'packages/jobs/jobs-local/src/'

if (!sourceRoot) {
  test('optional upstream source contracts', {
    skip: 'DSH_SOURCE_ROOT is not set; no upstream source behavior was checked',
  }, () => {})
} else {
  const [major, minor, patch] = process.versions.node.split('.').map(Number)
  const supportedNode =
    (major === 24 && (minor > 22 || (minor === 22 && patch >= 3))) ||
    (major === 26 && (minor > 13 || (minor === 13 && patch >= 1))) ||
    major > 26
  assert.ok(supportedNode, 'source tests require Node ^24.22.3 || >=26.13.1')
  assert.ok(fs.existsSync(path.join(sourceRoot, boot, 'index.ts')), 'DSH_SOURCE_ROOT must name a DSH source checkout')

  const { version: baselineVersion } = JSON.parse(fs.readFileSync(new URL('../assets/baseline.json', import.meta.url), 'utf8'))
  assert.equal(JSON.parse(source('package.json')).version, baselineVersion, 'use the release matching assets/baseline.json')

  // Node 26 dropped stripTypeScriptTypes({ mode: 'transform' }) in favor of
  // strip-only mode, which rejects TypeScript enums, namespaces, and
  // constructor parameter properties used in vendor/cordis and vendor/cosmokit.
  // The helpers below deterministically lower those three constructs so the
  // same strip-only path works identically on Node ^24.22.3 and >=26.13.1.
  function skipStringOrComment(code, index) {
    const ch = code[index]
    const next = code[index + 1]
    if (ch === '/' && next === '/') {
      const nl = code.indexOf('\n', index + 2)
      return nl === -1 ? code.length : nl + 1
    }
    if (ch === '/' && next === '*') {
      const end = code.indexOf('*/', index + 2)
      return end === -1 ? code.length : end + 2
    }
    if (ch === '\'' || ch === '"') {
      let i = index + 1
      while (i < code.length) {
        if (code[i] === '\\') { i += 2; continue }
        if (code[i] === ch) return i + 1
        i++
      }
      return code.length
    }
    if (ch === '`') {
      let i = index + 1
      while (i < code.length) {
        if (code[i] === '\\') { i += 2; continue }
        if (code[i] === '`') return i + 1
        if (code[i] === '$' && code[i + 1] === '{') {
          i = findMatching(code, i + 1, '{', '}') + 1
          continue
        }
        i++
      }
      return code.length
    }
    return index
  }

  function findMatching(code, openIndex, openChar, closeChar) {
    assert.equal(code[openIndex], openChar, `expected '${openChar}' at offset ${openIndex}`)
    let depth = 0
    for (let i = openIndex; i < code.length;) {
      const skipped = skipStringOrComment(code, i)
      if (skipped !== i) { i = skipped; continue }
      if (code[i] === openChar) depth++
      else if (code[i] === closeChar) {
        depth--
        if (depth === 0) return i
      }
      i++
    }
    throw new Error(`unterminated '${openChar}' starting at offset ${openIndex}`)
  }

  function rewriteEnums(code) {
    const pattern = /^([ \t]*)(export\s+)?(?:const\s+)?enum\s+([A-Za-z_$][\w$]*)\s*\{/gm
    let out = ''
    let last = 0
    for (const match of code.matchAll(pattern)) {
      const openBrace = match.index + match[0].length - 1
      const closeBrace = findMatching(code, openBrace, '{', '}')
      const body = code.slice(openBrace + 1, closeBrace)
        .replace(/\/\*[\s\S]*?\*\//g, '')
        .replace(/\/\/[^\n]*/g, '')
      let nextValue = 0
      const entries = []
      for (const raw of body.split(',')) {
        const entry = raw.trim()
        if (!entry) continue
        const eq = entry.indexOf('=')
        if (eq >= 0) {
          const key = entry.slice(0, eq).trim()
          const expr = entry.slice(eq + 1).trim()
          if (/^-?\d+$/.test(expr)) nextValue = Number(expr) + 1
          entries.push(`${key}: ${expr}`)
        } else {
          entries.push(`${entry}: ${nextValue++}`)
        }
      }
      out += code.slice(last, match.index)
      out += `${match[1]}${match[2] ?? ''}const ${match[3]} = { ${entries.join(', ')} }`
      last = closeBrace + 1
    }
    return out + code.slice(last)
  }

  function rewriteNamespaceBody(name, body) {
    // Walk the full body (not line-by-line) so multi-line comments and template
    // literals keep accurate brace depth while lowering top-level exports.
    const exportedNames = []
    let out = ''
    let depth = 0
    for (let i = 0; i < body.length;) {
      if (depth === 0 && (i === 0 || body[i - 1] === '\n')) {
        const lineEnd = body.indexOf('\n', i)
        const line = body.slice(i, lineEnd === -1 ? body.length : lineEnd)
        const typeMatch = /^([ \t]*)export\s+(?:type|interface)\b/.exec(line)
        const fnMatch = /^([ \t]*)export\s+(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\b/.exec(line)
        const varMatch = /^([ \t]*)export\s+(?:const|let|var)\s+([A-Za-z_$][\w$]*)\b/.exec(line)
        if (typeMatch || fnMatch || varMatch) {
          if (fnMatch) exportedNames.push(fnMatch[2])
          if (varMatch) exportedNames.push(varMatch[2])
          const exportOffset = line.indexOf('export')
          out += body.slice(i, i + exportOffset)
          i += exportOffset + 'export'.length
          while (i < body.length && (body[i] === ' ' || body[i] === '\t')) i++
          continue
        }
      }
      const skipped = skipStringOrComment(body, i)
      if (skipped !== i) {
        out += body.slice(i, skipped)
        i = skipped
        continue
      }
      const ch = body[i]
      if (ch === '{') depth++
      else if (ch === '}') depth--
      out += ch
      i++
    }
    const assignments = exportedNames.map((member) => `  ${name}.${member} = ${member};`).join('\n')
    return `${out}\n${assignments}\n`
  }

  function rewriteNamespaces(code) {
    const pattern = /^([ \t]*)(export\s+)?namespace\s+([A-Za-z_$][\w$]*)\s*\{/gm
    let out = ''
    let last = 0
    for (const match of code.matchAll(pattern)) {
      const indent = match[1]
      const exportKw = match[2] ?? ''
      const name = match[3]
      const openBrace = match.index + match[0].length - 1
      const closeBrace = findMatching(code, openBrace, '{', '}')
      const body = code.slice(openBrace + 1, closeBrace)
      const strippedComments = body.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '')
      const hasRuntimeValue = /^\s*(?:export\s+)?(?:const|let|var|async\s+function|function|class)\b/m.test(strippedComments)
      out += code.slice(last, match.index)
      if (hasRuntimeValue) {
        const alreadyDeclared = new RegExp(
          `^[ \\t]*(?:export\\s+)?(?:abstract\\s+)?(?:class|function)\\s+${name}\\b`, 'm',
        ).test(code)
        const decl = alreadyDeclared ? '' : `${indent}${exportKw}const ${name}: any = {};\n`
        out += `${decl}${indent}((${name}: any) => {\n${rewriteNamespaceBody(name, body)}${indent}})(${name});`
      }
      last = closeBrace + 1
    }
    return out + code.slice(last)
  }

  function splitTopLevelParams(paramList) {
    const parts = []
    let start = 0
    let parens = 0, brackets = 0, braces = 0, angles = 0
    for (let i = 0; i < paramList.length;) {
      const skipped = skipStringOrComment(paramList, i)
      if (skipped !== i) { i = skipped; continue }
      const ch = paramList[i]
      if (ch === '(') parens++
      else if (ch === ')') parens--
      else if (ch === '[') brackets++
      else if (ch === ']') brackets--
      else if (ch === '{') braces++
      else if (ch === '}') braces--
      else if (ch === '<') angles++
      else if (ch === '>' && paramList[i - 1] !== '=') angles = Math.max(0, angles - 1)
      else if (ch === ',' && parens === 0 && brackets === 0 && braces === 0 && angles === 0) {
        parts.push(paramList.slice(start, i))
        start = i + 1
      }
      i++
    }
    parts.push(paramList.slice(start))
    return parts
  }

  function rewriteParameterProperties(code) {
    const pattern = /\bconstructor\s*\(/g
    let out = ''
    let last = 0
    for (const match of code.matchAll(pattern)) {
      if (match.index < last) continue
      const openParen = match.index + match[0].length - 1
      const closeParen = findMatching(code, openParen, '(', ')')
      const rawParams = code.slice(openParen + 1, closeParen)
      if (!/\b(?:public|private|protected|readonly)\b/.test(rawParams)) continue

      const props = []
      const rewrittenParams = splitTopLevelParams(rawParams).map((part) => {
        const propMatch = /^(\s*)((?:(?:public|private|protected|readonly)\s+)+)([A-Za-z_$][\w$]*)(.*)$/s.exec(part)
        if (!propMatch) return part
        props.push(propMatch[3])
        return `${propMatch[1]}${propMatch[3]}${propMatch[4]}`
      })
      if (!props.length) continue

      let cursor = closeParen + 1
      while (cursor < code.length && /\s/.test(code[cursor])) cursor++
      if (code[cursor] !== '{') continue
      const bodyStart = cursor + 1

      // If the constructor calls super(...), assign parameter properties after it.
      let insertAt = bodyStart
      let scan = bodyStart
      while (scan < code.length) {
        if (/\s/.test(code[scan])) { scan++; continue }
        const skipped = skipStringOrComment(code, scan)
        if (skipped !== scan) { scan = skipped; continue }
        break
      }
      if (code.startsWith('super', scan) && !/[\w$]/.test(code[scan + 5] ?? '')) {
        let superParen = scan + 5
        while (superParen < code.length && /\s/.test(code[superParen])) superParen++
        if (code[superParen] === '(') {
          insertAt = findMatching(code, superParen, '(', ')') + 1
          if (code[insertAt] === ';') insertAt++
        }
      }

      const assignments = `\n    ${props.map((p) => `this.${p} = ${p}`).join('; ')};`
      out += code.slice(last, openParen + 1)
      out += rewrittenParams.join(',')
      out += code.slice(closeParen, insertAt)
      out += assignments
      last = insertAt
    }
    return out + code.slice(last)
  }

  function transpileTypeScript(code, sourceUrl) {
    const lowered = rewriteParameterProperties(rewriteNamespaces(rewriteEnums(code)))
    return stripTypeScriptTypes(
      lowered,
      sourceUrl ? { mode: 'strip', sourceUrl } : { mode: 'strip' },
    )
  }

  function source(file) {
    return fs.readFileSync(path.join(sourceRoot, file), 'utf8').replaceAll('\r\n', '\n')
  }

  // Deliberately narrow extraction: top-level functions or two-space class
  // methods only. Shape drift fails with a diagnostic instead of using a copy.
  function extract(file, name, method = false) {
    const text = source(file)
    const start = new RegExp(method
      ? `^  (?:private )?(?:async )?${name}\\(`
      : `^(?:export )?(?:async )?function ${name}\\(`, 'm').exec(text)
    assert.ok(start, `cannot extract ${name} from ${file}; review upstream shape`)
    // A multiline parameter type can end with `}): ReturnType {` at the same indentation.
    const close = method ? /^  }$/gm : /^}$/gm
    close.lastIndex = start.index
    assert.ok(close.exec(text), 'cannot find end of ' + name + ' in ' + file)
    return text.slice(start.index, close.lastIndex).replace(/^export /, '')
  }

  function evaluate(code, expression, bindings = {}) {
    const js = transpileTypeScript(code)
    return Function(...Object.keys(bindings), `${js}\nreturn ${expression}`)(...Object.values(bindings))
  }

  function functions(file, names, bindings = {}) {
    return evaluate(names.map(name => extract(file, name)).join('\n'), `{${names.join(',')}}`, bindings)
  }

  function temporary(t) {
    const base = path.resolve(process.env.DSH_SKILL_TEST_TMP ?? path.join(process.cwd(), 'work'))
    fs.mkdirSync(base, { recursive: true })
    const dir = fs.mkdtempSync(path.join(base, 'source-contract-'))
    t.after(() => {
      const target = path.resolve(dir)
      assert.notEqual(target, base, 'temporary cleanup must not delete its base')
      assert.equal(path.dirname(target), base, 'temporary cleanup must stay inside its base')
      assert.ok(path.basename(target).startsWith('source-contract-'), 'temporary cleanup requires its created prefix')
      fs.rmSync(target, { recursive: true, force: true })
    })
    return dir
  }

  test('inserted ./ and ../ names anchor beside the patch; assertion names remain literal', t => {
    const { anchorInsertedPluginNames } = functions(boot + 'index.ts', ['anchorInsertedPluginNames'], {
      dirname: path.dirname, resolve: path.resolve, isAbsolute: path.isAbsolute, pathToFileURL,
    })
    const dir = temporary(t)
    const file = path.join(dir, 'layers', 'overlay.yml')
    const patches = [{ name: './assertion.ts', insert: [
      { name: './same.ts' }, { name: '../parent.ts' }, { name: 'bare-package' },
      { group: true, config: [{ name: './nested.ts' }] },
    ] }]
    const result = anchorInsertedPluginNames(patches, file)
    const base = pathToFileURL(file)
    assert.equal(result[0].name, './assertion.ts')
    assert.equal(result[0].insert[0].name, new URL('./same.ts', base).href)
    assert.equal(result[0].insert[1].name, new URL('../parent.ts', base).href)
    assert.equal(result[0].insert[2].name, 'bare-package')
    assert.equal(result[0].insert[3].config[0].name, new URL('./nested.ts', base).href)
  })

  const profileReaders = functions(boot + 'profile.ts', ['readProfileManifest', 'bundlePatchFiles', 'bundlePatchPaths'], {
    join: path.join, readFileSync: fs.readFileSync,
  })

  function profileLoader(packageDir) {
    // These seams avoid module resolution, platform/version policy and user
    // profile edits; the actual manifest reader and bundle-loop remain real.
    return functions(boot + 'profile.ts', ['loadProfileDirectory'], {
      ...profileReaders, join: path.join, basename: path.basename,
      existsSync: fs.existsSync, PROFILE_PATCH_FILENAME: 'cordis.patch.yml',
      dropRetiredBundles: (_dir, manifest) => manifest,
      migrateCuaBundle: (_dir, manifest) => manifest,
      readProfileVersionExemptions: () => ({}),
      resolveBundleDir: () => packageDir,
      assertBundlePlatform: () => {}, evaluatePluginCompatibility: () => undefined,
      pluginCompatibilityWarning: () => { throw new Error('unexpected compatibility issue') },
      loadOverlayPatches: (_bin, file) => JSON.parse(fs.readFileSync(file, 'utf8')),
    }).loadProfileDirectory
  }

  function manifestFixture(t, bundle) {
    const dir = temporary(t)
    const packageDir = path.join(dir, 'bundle')
    fs.mkdirSync(packageDir)
    fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({
      dsh: { profile: { bundles: ['example-bundle'] } },
    }))
    fs.writeFileSync(path.join(packageDir, 'package.json'), JSON.stringify(bundle))
    return { dir, packageDir }
  }

  test('upstream profile loader accepts one package declaring both bundle and profile roles', t => {
    const { dir, packageDir } = manifestFixture(t, {
      name: 'example-bundle', dsh: { bundle: { patch: './patch.json' }, profile: { bundles: [] } },
    })
    fs.writeFileSync(path.join(packageDir, 'patch.json'), '[]')
    const result = profileLoader(packageDir)('probe', dir, path.join(dir, 'installation.json'), { userLayer: false })
    assert.deepEqual(result.skippedBundles, [])
    assert.equal(result.layers.length, 1)
    assert.equal(result.layers[0].packageName, 'example-bundle')
  })

  test('upstream empty bundle patch list contributes an empty layer without reading patch files', t => {
    assert.deepEqual(profileReaders.bundlePatchFiles({ patch: [] }), [])
    assert.throws(() => profileReaders.bundlePatchFiles({ patch: [42] }))
    const { dir, packageDir } = manifestFixture(t, { dsh: { bundle: { patch: [] } } })
    const result = profileLoader(packageDir)('probe', dir, path.join(dir, 'installation.json'), { userLayer: false })
    assert.deepEqual(result.skippedBundles, [])
    assert.equal(result.layers.length, 1)
    assert.deepEqual(result.layers[0].patchPaths, [])
    assert.deepEqual(result.layers[0].patches, [])
  })

  test('upstream evaluatePluginCompatibility enforces engines.dsh precedence, rejects workspace engines.dsh, and honors exact exemptions', () => {
    // Minimal stdlib semver stub for exact/caret prerelease checks used here;
    // the real upstream manifest validation, precedence, workspace peer rule,
    // and exemption lookup execute verbatim.
    const semver = {
      valid(v) {
        return /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$/.test(v) ? v : null
      },
      satisfies(version, range, opts) {
        assert.equal(opts?.includePrerelease, true)
        if (range === version) return true
        return range === '^' + baselineVersion && version === baselineVersion
      },
    }
    const { evaluatePluginCompatibility } = functions(
      boot + 'plugin-compatibility.ts',
      ['objectOf', 'runtimeVersionOf', 'identityField', 'satisfies', 'unmetRequirements', 'evaluatePluginCompatibility'],
      { semver, getDshRuntimeVersion: () => baselineVersion },
    )

    // Own engines.dsh decides alone even if a @deepseek-ai/dsh-* peer mismatches.
    assert.equal(evaluatePluginCompatibility({
      name: 'demo', version: '1.0.0',
      engines: { dsh: '^' + baselineVersion },
      peerDependencies: { '@deepseek-ai/dsh-tools': '^0.2.2-rc.5' },
    }, {}, baselineVersion), undefined)

    // workspace:^ is accepted for @deepseek-ai/dsh-* peers when engines.dsh is absent.
    assert.equal(evaluatePluginCompatibility({
      name: 'demo', version: '1.0.0',
      peerDependencies: { '@deepseek-ai/dsh-tools': 'workspace:^' },
    }, {}, baselineVersion), undefined)

    // workspace:^ in engines.dsh is always rejected as unmet.
    const workspaceEngine = evaluatePluginCompatibility({
      name: 'demo', version: '1.0.0',
      engines: { dsh: 'workspace:^' },
    }, {}, baselineVersion)
    assert.deepEqual(workspaceEngine, {
      name: 'demo', version: '1.0.0', runtimeVersion: baselineVersion,
      requirements: { 'engines.dsh': 'workspace:^' }, exempted: false,
    })

    // Exact plugin@version -> [runtimeVersion] exemption marks an unmet requirement exempted.
    const exempted = evaluatePluginCompatibility({
      name: 'demo', version: '1.0.0',
      engines: { dsh: '^0.2.2-rc.5' },
    }, { 'demo@1.0.0': [baselineVersion] }, baselineVersion)
    assert.deepEqual(exempted, {
      name: 'demo', version: '1.0.0', runtimeVersion: baselineVersion,
      requirements: { 'engines.dsh': '^0.2.2-rc.5' }, exempted: true,
    })
  })

  test('upstream core service inject graph and composable tool registries', () => {
    const toolsSource = source('packages/core/tools/src/index.ts')
    assert.match(toolsSource, /export class ToolsService extends Service implements ToolRegistry/)
    assert.match(toolsSource, /static inject = \['systemPrompt'\]/)

    const registrySource = source('packages/core/tools/src/registry.ts')
    assert.match(registrySource, /export interface ToolRegistry\b/)

    const nativeRegistrySource = source('packages/core/tools/src/native-registry.ts')
    assert.match(nativeRegistrySource, /export class NativeToolRegistry implements ToolRegistry/)

    const nativePluginSource = source('packages/core/tool-registry-native/src/index.ts')
    assert.match(nativePluginSource, /export const inject = \['tools'\]/)

    assert.equal(
      fs.existsSync(path.join(sourceRoot, 'packages/core/tool-executor-native')),
      false,
      'legacy tool-executor-native package must be absent in the target release',
    )

    const systemPromptPath = path.join(sourceRoot, 'packages/core/system-prompt/src/index.ts')
    if (fs.existsSync(systemPromptPath)) {
      const systemPromptSource = source('packages/core/system-prompt/src/index.ts')
      assert.match(systemPromptSource, /export class SystemPrompt extends Service/)
      assert.match(systemPromptSource, /static inject = \['sessionProjections'\]/)
    }

    const projectionPath = path.join(sourceRoot, 'packages/session/session-projection/src/index.ts')
    if (fs.existsSync(projectionPath)) {
      const projectionSource = source('packages/session/session-projection/src/index.ts')
      assert.match(projectionSource, /export class SessionProjectionRegistry extends Service/)
      assert.match(projectionSource, /static inject = \['sessionData'\]/)
    }
  })

  test('registration lookup honors shadowing and inheritance independently of the root', () => {
    // Only unambiguous candidates are used. The layer storage and read scope are stubs.
    const method = extract('packages/core/tools/src/index.ts', 'getRegistration', true)
    const { resolveToolCandidate } = functions('packages/core/tools/src/entries.ts',
      ['resolveToolCandidate'], { AmbiguousCandidate: class {} })
    const registry = evaluate('class Registry {\n' + method + '\n}', 'new Registry()', { resolveToolCandidate })
    const inherited = { name: 'greet' }
    const shadow = { name: 'greet' }
    const agent = {}
    let allowed = true
    let local
    const own = { admits: () => allowed, candidate: () => local }
    registry.read = fn => fn()
    registry.layers = {
      peek: scope => scope === agent ? own : undefined,
      chainLayers: scope => scope === agent ? [own] : [],
      global: { candidate: name => name === 'greet' ? inherited : undefined },
    }
    assert.equal(registry.getRegistration('greet', agent), inherited)
    local = shadow
    assert.equal(registry.getRegistration('greet', agent), shadow)
    assert.equal(registry.getRegistration('greet'), inherited)
    local = undefined
    allowed = false
    assert.equal(registry.getRegistration('greet', agent), undefined)
  })

  test('native plugin applies allow to scoped lookup and enumeration, including late registrations', () => {
    // Run upstream apply verbatim. The backing store only models direct registrations
    // and one live source, so scope forwarding is observable without a full Host.
    class NativeToolRegistry {
      own = []
      register(tool) { this.own.push(tool) }
      include(source) { this.source = source }
      getAll(scope) { return [...this.own, ...this.source.getAll(scope)] }
      get(name, scope) { return this.getAll(scope).find(tool => tool.name === name) }
    }
    const { apply } = functions('packages/core/tool-registry-native/src/index.ts', ['apply'], { NativeToolRegistry })
    const agent = {}
    const greet = { name: 'greet' }
    const web = { name: 'web_search' }
    for (const [config, expected] of [
      [{}, [greet, web]],
      [{ allow: [] }, []],
      [{ allow: ['web_search', 'missing'] }, [web]],
    ]) {
      let root
      apply({ tools: { setRoot(value) { root = value } } }, config)
      root.register(greet)
      let visible = false
      root.include({ getAll: scope => visible && scope === agent ? [web] : [] })
      assert.equal(root.get('web_search', agent), undefined)
      visible = true
      assert.deepEqual(root.getAll(agent), expected)
      assert.equal(root.get('missing', agent), undefined)
      assert.equal(root.get('web_search', {}), undefined)
      for (const tool of [greet, web]) {
        assert.equal(root.get(tool.name, agent), expected.includes(tool) ? tool : undefined)
      }
      visible = false
      assert.equal(root.get('web_search', agent), undefined)
    }
  })

  function jobHarness(spec = {}) {
    const names = ['start', 'killJob', 'view', 'settle', 'disposeOwned', 'cancelForTeardown', 'drop',
      'get', 'list', 'detach', 'expect', 'assertAccess']
    const methods = names.map(name => extract(jobs + 'index.ts', name, true)).join('\n')
    const { isTerminal } = functions(jobs + 'index.ts', ['isTerminal'])
    // No output source is configured. Ring retention is outside this contract.
    class EmptyRing { total = 0; earliest = 0; trim() {} }
    // rc.1/rc.5 use JobId and the newer jobs-local uses brandString<JobId>.
    // Both add a TypeScript brand and return the original string at runtime.
    const brandString = value => value
    const proto = evaluate(`class ExtractedJobs {\n${methods}\n}`, 'ExtractedJobs.prototype', {
      isTerminal, randomUUID, JobId: brandString, brandString, OutputRing: EmptyRing, JobError: Error,
      startPump: () => { throw new Error('output pump is outside this test') },
    })
    const events = []
    const registry = Object.assign(Object.create(proto), {
      store: new Map(), maxConcurrentJobsPerOwner: 10, settledRetainBytes: 0,
      resolveOwner: owner => owner, servesOwner: () => true,
      ensureOwnerCleanup: () => {}, activeJobCount: () => 0,
      recordSessionEvent: () => {}, emitOutput: () => {},
      emit: event => events.push(event),
      selfCtx: { logger: { warn: message => { throw new Error(message) } } },
    })
    const owner = { id: 'session-1' }
    const done = Promise.withResolvers()
    const cancels = []
    const id = registry.start({ kind: 'probe', label: 'pending producer', owner, ...spec,
      run: () => ({ done: done.promise, cancel: reason => { cancels.push(reason) } }),
    })
    return { registry, owner, done, cancels, events, job: registry.store.get(id) }
  }

  test('pwsh advertises both fields but its execution validator accepts omitted descriptions', () => {
    const file = 'packages/shell/tool-pwsh/src/index.ts'
    assert.match(source(file), /parameters: \{ \.\.\.tool\.parameters, required: \['description', 'command'\]/)
    const { validatePwshArgs } = functions(file, ['rejectUnadvertisedArgs', 'validatePwshArgs'], {
      ToolArgsError: Error, validateEscalationArgs() {},
    })
    const validate = args => validatePwshArgs(args, { escalation: false, background: true })
    const command = 'Get-Location'
    validate({ command })
    validate({ command, run_in_background: true })
    validate({ command, description: 'Show the current directory' })
    assert.throws(() => validate({ command, description: '  ' }), /invalid description/)
    assert.throws(() => validate({ command: ' ' }), /invalid command/)
  })

  test('terminal cards use recorded cwd for one-shot shells and never infer exit on promotion', () => {
    const models = 'packages/client/ui-tool/src/client/tool/models/'
    const file = models + 'terminal-card-model.ts'
    const marker = source(file).match(/^const PROMOTED_MARKER = .+$/m)
    assert.ok(marker, 'review the upstream background promotion marker')
    const { isAbsoluteWorkspacePath } = functions('packages/util/workspace-path/src/index.ts',
      ['isWindowsStylePath', 'isAbsoluteWorkspacePath'])
    const { recordedAbsolutePath } = functions(models + 'recorded-path.ts', ['recordedAbsolutePath'], { isAbsoluteWorkspacePath })
    const { parsedToolCall, singleResultText } = functions(models + 'raw-tool-call.ts',
      ['parsedToolCall', 'singleResultText'], { parsedCalls: new WeakMap() })
    const { isStatuslessShellCall, terminalCardModel } = functions(file, [
      'shellCall', 'resolveTerminalCwd', 'parseExitStatus', 'isStatuslessShellCall', 'terminalCardModel',
    ], {
      parsedToolCall, singleResultText, recordedAbsolutePath, hasSpillNotice: () => false,
      PROMOTED_MARKER: evaluate(marker[0], 'PROMOTED_MARKER'),
    })
    for (const name of ['bash', 'pwsh']) {
      const cwd = name === 'bash' ? '/work' : 'C:\\work'
      const settled = (text, args = {}) => ({
        kind: 'tool-result', call: { name, argsRaw: JSON.stringify({ command: 'pwd', ...args }) },
        meta: { cwd }, isError: false, content: [{ type: 'text', text }],
      })
      const done = settled('output\n[exit code: 7]')
      const model = terminalCardModel(done)
      assert.equal(model.copy.description, undefined)
      assert.equal(model.card.cwd, cwd)
      assert.equal(model.card.exitCode, 7)
      for (const meta of [undefined, { cwd: 'relative' }]) {
        assert.equal(terminalCardModel({ ...done, meta }, cwd), null)
      }
      const promoted = 'partial\n[still running after 3000ms; moved to background job ' + name + '-1]'
      assert.equal(isStatuslessShellCall(settled(promoted)), true)
      assert.equal(terminalCardModel(settled(promoted)), null)
      assert.equal(terminalCardModel(settled(promoted, { description: 'Show current directory' })), null)
      assert.equal(isStatuslessShellCall(settled(promoted + '\nmore output')), false)
      const launched = settled('job started', { run_in_background: true })
      assert.equal(isStatuslessShellCall(launched), false)
      assert.deepEqual(terminalCardModel(launched).card, { cwd, running: false, background: true })
    }
  })

  test('only the owner can detach a foreground job and the transition is announced once', async () => {
    const { registry, job, owner, events, done } = jobHarness({ attached: true, description: '  Compile  ' })
    const caller = owner.id
    try {
      assert.equal(registry.get(job.id, caller).description, 'Compile')
      assert.equal(registry.list(caller)[0].attached, true)
      assert.equal(registry.list('another-session').length, 0)
      assert.throws(() => registry.detach(job.id, 'another-session'), /another session/)
      assert.equal(registry.get(job.id, caller).attached, true)
      // The registry still tracks attached jobs. The model-facing list filters them.
      assert.match(source('packages/jobs/tool-jobs/src/index.ts'), /\.filter\(job => !job\.attached\)/)
      registry.detach(job.id, caller)
      registry.detach(job.id, caller)
      assert.equal(registry.get(job.id, caller).attached, undefined)
      const updates = events.filter(event => event.type === 'detached')
      assert.equal(updates.length, 1)
      assert.equal(updates[0].job.id, job.id)
      assert.equal(updates[0].job.attached, undefined)
    } finally {
      done.resolve({ status: 'completed' })
      await job.settled
    }
  })

  test('Agent creation rejects imported history and delegates only shared options to the factory', () => {
    const file = 'packages/core/agent/src/index.ts'
    const { freshSessionMeta, startOptions } = functions(file, ['freshSessionMeta', 'startOptions'], {
      HarnessError: Error, AGENT_INVALID_OPTIONS: 'AGENT_INVALID_OPTIONS',
    })
    const meta = { cwd: '/work' }
    assert.equal(freshSessionMeta({ meta, seed: [], inheritedEventCount: 0 }), meta)
    for (const invalid of [{ seed: [{}] }, { inheritedEventCount: 1 }, { parentSource: {} }, { meta: { isSeeded: true } }]) {
      assert.throws(() => freshSessionMeta(invalid), /createFromData/)
    }
    assert.deepEqual(startOptions({ kind: 'resume', sessionId: 'other', agentOptions: {} }), { agentOptions: {} })
    assert.match(source(file), /start\(ownerCtx: Context, request: AgentStartRequest\)/)
    const events = source('packages/core/agent/src/runtime-types.ts')
    assert.match(events, /'agent\/request-finish'\(/)
    assert.doesNotMatch(events, /'agent\/request-error'\(/)
  })

  test('0.4 declarations expose persistence deletion, workspace environments and LLM map augmentation', () => {
    const persistence = source('packages/session/session-persistence/src/index.ts')
    assert.match(persistence, /abstract capabilities\(\): SessionPersistenceCapabilities/)
    assert.match(persistence, /abstract reserveDeletion\(/)
    assert.match(persistence, /readonly continuation: readonly SessionEvent\[\]/)
    assert.match(source('packages/workspace/workspace/src/types.ts'), /readonly defaultEnvironmentId: EnvironmentId/)
    assert.match(source('packages/core/tools/src/types.ts'),
      /declare module '@deepseek-ai\/dsh-llm\/types' \{\s*interface MessageSourceMap/)
    assert.doesNotMatch(source('packages/subagent/subagent/src/types.ts'), /readonly outputSchema\?:/)
    assert.match(source('packages/ptc-runtime/ptc-runtime-node/src/config.ts'), /executionMode: z\.const\('persistent-in-memory'\)/)
    assert.match(source('packages/ptc-runtime/ptc-runtime-node/src/index.ts'), /get retainsState\(\): boolean \{ return true \}/)
  })

  test('kill returns requested/stopping while the producer done and record settlement remain pending', async () => {
    const { registry, job, done, cancels, events } = jobHarness()
    let producerFinished = false
    let recordSettled = false
    done.promise.then(() => { producerFinished = true })
    job.settled.then(() => { recordSettled = true })
    assert.equal(registry.killJob(job, 'cancel probe'), 'requested')
    assert.equal(job.status, 'stopping')
    assert.deepEqual(cancels, ['cancel probe'])
    assert.equal(events.at(-1).type, 'stopping')
    await new Promise(setImmediate)
    assert.equal(producerFinished, false)
    assert.equal(recordSettled, false)
    assert.equal(job.finishedAt, undefined)
    done.resolve({ status: 'killed' })
    await job.settled
    assert.equal(job.status, 'killed')
    assert.equal(registry.killJob(job), 'already-finished')
  })

  test('owner teardown waits for producer settlement before dropping its record', async () => {
    const { registry, job, owner, done, cancels } = jobHarness()
    let disposed = false
    const disposal = registry.disposeOwned(owner).then(() => { disposed = true })
    assert.deepEqual(cancels, ['owner disposed'])
    assert.equal(job.status, 'stopping')
    await new Promise(setImmediate)
    assert.equal(disposed, false)
    assert.equal(registry.store.has(job.id), true)
    done.resolve({ status: 'killed' })
    await disposal
    assert.equal(job.status, 'killed')
    assert.equal(registry.store.has(job.id), false)
  })

  test('throwing teardown cancel force-fails the record without proving the producer stopped', async () => {
    const { registry, job, owner, done } = jobHarness()
    const warnings = []
    registry.selfCtx.logger.warn = message => { warnings.push(message) }
    job.cancel = () => { throw new Error('cancel failed') }
    let producerFinished = false
    done.promise.then(() => { producerFinished = true })
    await registry.disposeOwned(owner)
    assert.equal(job.status, 'failed')
    assert.equal(registry.store.has(job.id), false)
    assert.equal(producerFinished, false)
    assert.match(job.detail, /work may be orphaned/)
    assert.equal(warnings.length, 1)
    assert.match(warnings[0], /job record forced failed and work may be orphaned/)
    done.resolve({ status: 'completed' })
    await new Promise(setImmediate)
    assert.equal(job.status, 'failed', 'late producer completion cannot replace forced record failure')
  })

  let cordisPromise
  function rawCordis() {
    if (cordisPromise) return cordisPromise
    const bindings = new Map([
      ['@deepseek-ai/cordis', 'vendor/cordis/src/index.ts'],
      ['@deepseek-ai/cosmokit', 'vendor/cosmokit/src/index.ts'],
    ])
    registerHooks({
      resolve(specifier, context, nextResolve) {
        if (bindings.has(specifier)) return {
          url: pathToFileURL(path.join(sourceRoot, bindings.get(specifier))).href, shortCircuit: true,
        }
        return nextResolve(specifier, context)
      },
      load(url, context, nextLoad) {
        if (url.startsWith('file:') && url.endsWith('.ts')) {
          const file = fileURLToPath(url)
          const relative = path.relative(sourceRoot, file)
          if (!relative.startsWith('..') && !path.isAbsolute(relative)) return {
            format: 'module', shortCircuit: true,
            source: transpileTypeScript(fs.readFileSync(file, 'utf8'), url),
          }
        }
        return nextLoad(url, context)
      },
    })
    return cordisPromise = import('@deepseek-ai/cordis')
  }

  test('Cordis unload signals active tasks and awaits them before releasing effects', async () => {
    const { Context } = await rawCordis()
    const ctx = new Context()
    const order = []
    const ready = Promise.withResolvers()
    const finish = Promise.withResolvers()
    const child = ctx.plugin(scoped => {
      const signal = scoped.fiber.signal
      scoped.effect(() => () => { order.push('dispose') })
      scoped.fiber.task(async () => {
        signal.addEventListener('abort', () => {
          order.push('abort')
          ready.resolve()
        }, { once: true })
        await finish.promise
        order.push('settled')
      })
    })
    try {
      await child.await()
      const stopping = child.dispose()
      await ready.promise
      assert.deepEqual(order, ['abort'])
      finish.resolve()
      await stopping
      assert.deepEqual(order, ['abort', 'settled', 'dispose'])
    } finally {
      finish.resolve()
      await ctx.fiber.dispose()
    }
  })

  test('Cordis 4.3 binds std:timer to ctx.std.timer and honors object listener options', async () => {
    const { Context } = await rawCordis()
    const { TimerService } = await import(pathToFileURL(path.join(sourceRoot, 'vendor/timer/src/index.ts')).href)
    const ctx = new Context()
    try {
      await ctx.plugin(TimerService)
      let ran = false
      await ctx.inject(['std:timer'], scoped => {
        assert.equal(typeof scoped.std.timer.timeout, 'function')
        assert.equal(typeof scoped.get('std:timer').interval, 'function')
        assert.equal(typeof scoped.timeout, 'function')
        ran = true
      })
      assert.equal(ran, true)
      const events = source('vendor/cordis/src/events.ts')
      assert.doesNotMatch(events, /options\?: boolean \| EventOptions/)
      const calls = []
      ctx.on('probe', () => calls.push('tail'))
      ctx.on('probe', () => calls.push('head'), { prepend: true })
      ctx.once('probe', () => calls.push('once'), { prepend: true })
      ctx.emit('probe')
      ctx.emit('probe')
      assert.deepEqual(calls, ['once', 'head', 'tail', 'head', 'tail'])
    } finally {
      await ctx.fiber.dispose()
    }
  })

  for (const registration of ['on', 'once']) {
    test(`raw Cordis ${registration} disposer removes callback although its return is undefined`, async () => {
      const { Context } = await rawCordis()
      const ctx = new Context()
      try {
        let calls = 0
        const dispose = ctx[registration]('source-contract/event', () => { calls++ })
        if (registration === 'on') ctx.emit('source-contract/event')
        const before = calls
        assert.equal(dispose(), undefined)
        ctx.emit('source-contract/event')
        assert.equal(calls, before)
        // Also retain once's self-removal behavior, independently of cancellation.
        if (registration === 'once') {
          ctx.once('source-contract/event', () => { calls++ })
          ctx.emit('source-contract/event')
          ctx.emit('source-contract/event')
          assert.equal(calls, before + 1)
        }
      } finally {
        await ctx.fiber.dispose()
      }
    })
  }

  test('raw Cordis ctx.emit runs all remaining listeners after a synchronous throw and throws AggregateError', async () => {
    const { Context } = await rawCordis()
    const ctx = new Context()
    try {
      const order = []
      const firstError = new Error('first listener failed')
      const thirdError = new Error('third listener failed')
      ctx.on('source-contract/aggregate', () => {
        order.push('first')
        throw firstError
      })
      ctx.on('source-contract/aggregate', () => {
        order.push('second')
      })
      ctx.on('source-contract/aggregate', () => {
        order.push('third')
        throw thirdError
      })
      assert.throws(
        () => ctx.emit('source-contract/aggregate'),
        (error) => {
          assert.ok(error instanceof AggregateError, `expected AggregateError, got ${error}`)
          assert.deepEqual(error.errors, [firstError, thirdError])
          return true
        },
      )
      assert.deepEqual(order, ['first', 'second', 'third'])
    } finally {
      await ctx.fiber.dispose()
    }
  })

  test('raw Cordis listener removed during active emit or waterfall dispatch is skipped before its turn', async () => {
    const { Context } = await rawCordis()
    const ctx = new Context()
    try {
      // emit: listener A removes listener B before B's turn
      const emitSeen = []
      let disposeEmitB
      ctx.on('source-contract/emit-removal', () => {
        emitSeen.push('A')
        disposeEmitB()
      })
      disposeEmitB = ctx.on('source-contract/emit-removal', () => {
        emitSeen.push('B')
      })
      ctx.on('source-contract/emit-removal', () => {
        emitSeen.push('C')
      })
      ctx.emit('source-contract/emit-removal')
      assert.deepEqual(emitSeen, ['A', 'C'])

      // waterfall: listener A removes listener B before B's turn; chain continues to C and inner
      const waterfallSeen = []
      let disposeWfB
      ctx.on('source-contract/waterfall-removal', (next) => {
        waterfallSeen.push('A')
        disposeWfB()
        return next()
      })
      disposeWfB = ctx.on('source-contract/waterfall-removal', (next) => {
        waterfallSeen.push('B')
        return next()
      })
      ctx.on('source-contract/waterfall-removal', (next) => {
        waterfallSeen.push('C')
        return next()
      })
      const result = ctx.waterfall('source-contract/waterfall-removal', () => {
        waterfallSeen.push('inner')
        return 'ok'
      })
      assert.equal(result, 'ok')
      assert.deepEqual(waterfallSeen, ['A', 'C', 'inner'])
    } finally {
      await ctx.fiber.dispose()
    }
  })
}
