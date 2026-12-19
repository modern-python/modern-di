# Benchmarks

There are two tiers, and they share one scenario vocabulary. Guard-tier results are local artifacts. Published comparative runs are archived under
`benchmarks/comparative/results/`.

## Guard tier (`benchmarks/`, zero external deps)

Decomposes modern-di's resolve hot path so a regression points at a specific
cost. Runs in CI (informational, non-gating) and locally via `just bench`.

| ID | Scenario | Isolates |
|----|----------|----------|
| G1 | Transient resolve, single dep, warm container | pure wiring cost |
| G2 | Cached resolve, warm cache | cache-hit lookup |
| G3 | Deep chain, depth 6, uncached | per-edge wiring |
| G4 | Wide, one object with 10 sibling deps | fan-out |
| G5 | Cross-scope resolve, REQUEST -> APP dep | `find_container` traversal |
| G6 | `build_child_container(REQUEST)` | per-request setup |
| G7 | Full lifecycle batch: K=100 x (build REQUEST -> sync-init cached resolve -> `await close_async()`) | real per-request cost incl. async teardown |
| G7b | One request cycle: build REQUEST -> first-resolve one cached REQUEST provider -> `close_sync()` | per-request cost of a cached item, no event loop |
| G7c | Control: K=100 empty awaits in one loop entry | residual event-loop floor inside G7 |
| G8 | Cold first-resolve: build root container + compile + resolve, depth 6 | construction + first-compile cost |
| G8b | G8 with every provider `cache=True` | the cached template's cold-miss `build`/`create`, read against G8 |
| G9 | Context resolve: request value by type + APP dep, warm child | a `ContextProvider` dependency's own resolver |
| G10 | `validate()` on a depth-6 chain (isolated via `pedantic`) | graph-validation traversal, deep |
| G11 | `validate()` on a wide 10-sibling graph (isolated via `pedantic`) | graph-validation traversal, fan-out |
| G11b | `validate()` with 100 factories sharing a three-hop alias chain | reuse of effective scope lookups |
| G12 | Resolve a depth-6 chain with one unrelated override active | that an active override costs the unrelated chain nothing |
| G13 | Per-request cycle finalizing 10 cached resources (`close_sync`) | LIFO teardown at scale |
| G13b | Batch of K=100 request cycles, 10 finalizer-less cached REQUEST providers, `await close_async()` | the async close loop when there is nothing to finalize |
| G14 | Concurrent cached-hit throughput, N threads (lock-free read) | free-threaded read scaling |
| G15 | Concurrent first-resolve, N threads (per-item double-checked creation lock) | free-threaded creation-lock contention |
| G15b | Concurrent first-resolve, N threads, each in its own REQUEST child | that sibling children's creations do not contend |
| G15c | Control: an empty job on the G14/G15 worker pool, N threads | barrier floor inside every G14/G15/G15b batch |
| G16 | Warm by-type `resolve(SomeType)`, small graph | `find_provider` lookup on the integration/`@inject` path |
| G17 | Warm by-type `resolve(SomeType)`, 200-provider registry | lookup cost at realistic registry scale |
| G18 | Warm resolve through an `Alias` to a cached source | the alias hop, read against G2 |

Containers are built and warmed in setup, outside the timed call. G8 is the one exception: it
builds the root container inside the timed call on purpose, to measure the one-time construction
and graph compile that the other scenarios amortize away.
Cold-resolve scenarios (G1, G3, G4) use transient (uncached) providers so each
timed call does the full wiring. G10/G11 use `benchmark.pedantic` with a
per-round setup that builds a fresh unvalidated container (untimed), which isolates `validate()`
from construction. Because each round gets a fresh registry, every round runs the full graph walk.
Every benchmark asserts the resolved graph is correct. G7 and G13b are wall-clock only, since
instruction-count tooling cannot measure the awaited teardown.
G7 times a batch of K=100 request cycles inside a single `run_until_complete`. One loop
entry costs ~27us on any body, which previously swamped the ~2us of real work when each
iteration entered the loop separately. Divide the G7 number by 100 for per-request cost. G7c has
the same batch shape with an empty body; read it as the residual floor still inside G7
(~15% at K=100).

### The sub-2 microsecond guard scenarios are pinned

Scenarios costing under ~2 us are pinned to a fixed `rounds x iterations`
(`benchmarks/_pinned.py`), so one round spans 50-150 us and the `time.perf_counter` pair is
under 0.2% of the value. Everything at or above ~10 us keeps pytest-benchmark's calibration,
because the timer is already under 0.5% there. So do the scenarios that need per-round setup:
raising `iterations` would make them time a warm repeat instead of the cold case they exist for.

Pinning is recent. Unpinned, the short scenarios calibrate to `iterations=1` and their medians
quantize to one tick, ~41 ns on an Apple M4. That was 23% of G2 and 16-18% of the by-type
scenarios. Two runs of an unchanged G6 would report 541 ns and 584 ns, exactly one tick apart,
which reads as an 8% regression where nothing changed. That was tolerable while the alert
threshold sat at 150%, far above any tick noise. It stopped being tolerable once individual
changes were worth 20-33% each: a complete revert of the arity-specialised creator call reads as
149.3%, which the old threshold would not have caught.

Pinning changes the reported statistic from a median of single calls to a median of per-round
means, the same statistic the comparative tier reports. Pre-pinning numbers are therefore not
comparable to post-pinning ones, so the stored CI baseline was reset (the cache key carries a
`-v2-` prefix, and the old entries were orphaned, not deleted). Expect apparent one-off
"improvements" across that boundary: G16 moved 250 -> 168 ns purely by coming off the grid.

The alert threshold is 120%, and the job stays non-gating. 120% catches a full revert of
three of the four optimizations landed on 2026-08-03 (arity ladder 149.3%, alias hop 127.8%,
by-type inline 124.5%). It misses the fourth (the context fold, ~106%), which no threshold that
survives shared-runner variance would catch.

To measure headroom, the full tier ran four consecutive times on a quiet machine after pinning.
Every scenario stayed within 3.3% except G2, the smallest at ~156 ns, which produced one run at
135 ns, a 17.9% spread. That outlier read faster, so it would not trip a regression alert, but
it is why G2 is the scenario to distrust first. Before pinning, a single tick alone was 23% of
G2.

The number is still provisional. Shared `ubuntu-latest` runners are noisier than this, and the
threshold should be revisited once there is CI history to measure. Because `fail-on-alert` is
false, a false positive costs a comment and leaves the build green, and that is what makes a
threshold this low workable.

### Concurrency (G14/G15)

G14, G15 and G15b use a custom N-thread harness (`test_guard_concurrency.py`). pytest-benchmark
times a parallel batch: one job run by each of N persistent worker threads, released together
behind a barrier and parametrized over thread count `{1, 2, 4}` so the scaling trend shows within
one run. The workers start once per benchmark, outside the timed call, so thread start-up and
join are not in the number; G15c times an empty job on the same pool, which is the floor left in
every batch. G15 compiles its resolvers once and empties the cache in an untimed per-round
setup, so each round times creation and nothing else. Each scenario asserts on what the timed
batch resolved.
The GIL vs free-threaded (PEP 703) comparison comes from running the file under each
build (same version/arch):

```
uv run --python 3.14t --with pytest-benchmark pytest benchmarks/test_guard_concurrency.py
```

CI's guard-bench runs one GIL interpreter, so the free-threaded numbers are a manual
run. Resolution is thread-safe, but its throughput does not scale with threads on a
free-threaded build. Cached-hit batch time stays flat or gets worse as threads rise and matches
the GIL build, while a pure-compute control on the same harness scales ~3.5x at 4 threads. The
bottleneck is concurrent access to shared hot-path objects (registry resolver/cache dicts,
container, cached value), not the GIL. First-resolve also serializes on the double-checked
creation lock. Read the thread-count trend, not the absolute numbers: throughput benches are
noisy, and guard-bench is non-gating.

## Comparative tier

The isolated project in `benchmarks/comparative/` pins released packages and the benchmark
runner in its own lockfile. It compares modern-di, Dishka, dependency-injector, wireup and
that-depends. Published results cover synchronous resolution and sequential request work.

| ID | Scenario |
|---|---|
| C1 | Transient resolve with one dependency |
| C2 | Warm singleton lookup |
| C3 | Uncached chain of six objects |
| C4 | Scope entry, cached connection resolution and async cleanup |
| C5 | Fresh six-node graph registration, initialization and first resolve |
| C6 | Request context value plus a shared application dependency |
| C7 | Checkout graph with two application singletons, a request resource and three transient objects |

C1-C3 use the supported lookup API for each library. modern-di runs both by-type and
by-reference variants. C4 and C6 use modern-di's by-reference API. C7 uses its by-type API.
The C7 subject classes are shared in `comparative/graph.py`: two repositories depend on
one unit of work, which uses a shared client and settings. The checkout receives both
repositories and settings. Each timed request creates a fresh resource, resolves the
checkout and closes the resource. Assertions verify sharing, isolation and cleanup.
The dependency-injector C4 and C7 scenarios reset a resource on the same container sequentially.

### Cold initialization

C5 creates a fresh graph in a warmed Python process and excludes imports. It includes fresh provider declaration or registration, graph
construction and the first resolution. modern-di calls `validate()`; Dishka and wireup
validate during container construction. dependency-injector and that-depends use their
usual initialization without equivalent full graph validation.

| Framework | Timed operations |
|---|---|
| modern-di | Declare Group with six factories, create Container, validate, resolve |
| Dishka | Create Provider, register six factories, make_container, get |
| dependency-injector | Declare six providers in a DeclarativeContainer class, instantiate, call provider |
| that-depends | Create six linked Factory providers, resolve_sync |
| wireup | create_sync_container from six decorated classes, enter scope, get, exit scope |

that-depends has no separate container construction; its class-based registry normally
holds the providers from import. Wireup's decorators are applied before timing, with graph
registration and compilation inside container creation. These boundaries differ, so C5
publishes absolute times without speed ratios.

### Timing

Each suite run uses pytest-benchmark's pedantic mode with identical rounds and iterations
for every framework in a scenario. C1-C3, C6 and C7 run 200 rounds of 1,000 calls.
C4 runs 100 rounds of three batches, each batch containing 100 requests in one event-loop
entry. C5 runs 100 rounds of ten fresh initializations. Every scenario has one warmup round.
The report uses a median of each run's per-round means, then the median across five
independent pytest invocations. It reports the interquartile range (IQR) relative to the
median. For ratios, it divides within each run before reducing the paired ratios.

C4 finalizers only set a closed flag, with no scheduler yield or external I/O.
Dishka, that-depends, wireup and dependency-injector await resource resolution and cleanup.
modern-di resolves synchronously and awaits cleanup. The batch includes event-loop
entry overhead. C6 handlers are transient, with a shared application dependency.
Each library uses its default locking configuration.

## Running

- `just bench` runs the guard tier.
- `just bench-compare` runs the comparative tier.
- `just bench-report [runs]` prints comparative tables.

To retain evidence and regenerate the chart:

```bash
uv run --no-sync python benchmarks/report.py --runs 5 --json-dir /tmp/di-runs
uv run --no-sync python benchmarks/report.py --from-json /tmp/di-runs/run-*.json
uv run --no-sync python -m benchmarks.comparative.chart --output /tmp/latency.svg /tmp/di-runs/run-*.json
```

See the [Performance](../docs/introduction/performance.md) page for the published results
and limitations.
