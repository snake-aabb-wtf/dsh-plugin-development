/**
 * Optional upstream characterization tests; Node >=24.9, standard library only.
 * Run: DSH_SOURCE_ROOT=/checkout node --test tests/source_contracts.test.mjs
 * No source checkout configured means SKIP, never source validation success.
 *
 * Pure readers and selected job methods execute verbatim extracted source after
 * Node's TypeScript transform. External profile resolution/compatibility and job
 * scope/policy/session logging are explicit stubs. Cordis and Cosmokit load raw
 * checkout source through Node hooks. This is not full launcher, live producer,
 * output pump, or plugin lifecycle integration, and installs no dependencies.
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
  const [major, minor] = process.versions.node.split('.').map(Number)
  assert.ok(major > 24 || major === 24 && minor >= 9, 'source tests require Node >=24.9')
  assert.ok(fs.existsSync(path.join(sourceRoot, boot, 'index.ts')), 'DSH_SOURCE_ROOT must name a DSH source checkout')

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
    const end = text.indexOf(method ? '\n  }' : '\n}', start.index)
    assert.ok(end >= 0, `cannot find end of ${name} in ${file}`)
    return text.slice(start.index, end + (method ? 4 : 2)).replace(/^export /, '')
  }

  function evaluate(code, expression, bindings = {}) {
    const js = stripTypeScriptTypes(code, { mode: 'transform' })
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

  function jobHarness() {
    const names = ['start', 'killJob', 'view', 'settle', 'disposeOwned', 'cancelForTeardown', 'drop']
    const methods = names.map(name => extract(jobs + 'index.ts', name, true)).join('\n')
    const { isTerminal } = functions(jobs + 'index.ts', ['isTerminal'])
    // No output source is configured. Ring retention is outside this contract.
    class EmptyRing { total = 0; earliest = 0; trim() {} }
    // rc.1/rc.5 use JobId and the newer jobs-local uses brandString<JobId>.
    // Both add a TypeScript brand and return the original string at runtime.
    const brandString = value => value
    const proto = evaluate(`class ExtractedJobs {\n${methods}\n}`, 'ExtractedJobs.prototype', {
      isTerminal, randomUUID, JobId: brandString, brandString, OutputRing: EmptyRing,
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
    const id = registry.start({ kind: 'probe', label: 'pending producer', owner,
      run: () => ({ done: done.promise, cancel: reason => { cancels.push(reason) } }),
    })
    return { registry, owner, done, cancels, events, job: registry.store.get(id) }
  }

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
            source: stripTypeScriptTypes(fs.readFileSync(file, 'utf8'), { mode: 'transform', sourceUrl: url }),
          }
        }
        return nextLoad(url, context)
      },
    })
    return cordisPromise = import('@deepseek-ai/cordis')
  }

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
}
