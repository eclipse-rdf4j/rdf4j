# Common rules for red-test diagnosis agents (read fully before doing anything)

Repository: `/Users/havardottestad/Documents/Programming/rdf4j-small-things` (RDF4J fork, module `core/sail/lmdb`,
branch `GH-0000-lmdb-predicate-guarantees`, many uncommitted changes). This is the REAL tree.

## Hard rules
- Never edit, create or delete anything in the real tree. Never run git commands that touch its working tree or
  index (no checkout, restore, stash, add, commit, reset, worktree). Read-only git queries are fine, always with
  `GIT_OPTIONAL_LOCKS=0`.
- No commits, no pushes, no merges. You deliver a diagnosis; the owner decides and merges.
- Do not start other agents.
- Scope: only the test classes named in your task. If you find something outside it, note it in one line and
  move on.
- Never weaken an assertion, add a sleep or retry, catch-and-ignore, or use reflection to bypass an interface.
- Never SIGKILL a JVM (a hung run: `jstack <pid>` to a file, then SIGTERM).

## Private copy (all builds, runs and experimental edits happen only here)
S = `/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad`
1. `rsync -a --exclude .git --exclude .mvnf --exclude .m2_repo --exclude target --exclude node_modules --exclude '/.agent/research' <real tree>/ S/trees/<your copy name>/`
2. `ln -s <real tree>/.m2_repo S/trees/<your copy name>/.m2_repo`
Reference trees you may read but must not modify: `S/trees/commit-2007a9fdbb` (clean archive of the commit of
2026-11-07; nearly all of these tests are already red there).

## Running tests (from your copy's root; one Maven run at a time)
```
MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading' \
python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --workspace <your copy name> --retain-logs -- \
  -Dimpsort.skip=true -DskipFrontend=true -Djapicmp.skip=true "-Dtest=<Class>[#method][,<Class2>]" \
  -DskipITs -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.test.redirectTestOutputToFile=true
```
- The first run in a fresh workspace needs `--no-offline` once (add it before `--`), then never again.
- Never `-am`, never `-q`. Test forks stay at the module's 4 GB default.
- Reports: `.mvnf/workspaces/<your copy name>/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/`
  (`*.txt`, `TEST-*.xml`, `*-output.txt`).
- Before each run: `python3 -I /private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/evidence/requal14-runner-scripts/semprobe.py`
  and stop if it prints fewer than 500.
- After editing OR RESTORING a file in your copy make sure Maven recompiles it: it compares timestamps, and a file
  restored with `rsync -a`/`cp -p` keeps an old timestamp, so the previously compiled class (and the jar already
  installed in the workspace) stays in use. `touch` every changed or restored `.java` file, in every module you
  changed (`core/queryalgebra/model`, `core/queryalgebra/evaluation`, `core/sail/lmdb`), and check the install log
  shows that module compiling. A result obtained without that proof does not count.

## What "diagnosis" means here
For each cluster of failing cases with the same cause:
1. The exact mechanism: which production method returns/does what, at which file:line, and why the test's
   expectation is not met. Prove it (a temporary print or assertion in your COPY, a debugger, or a one-hunk revert
   experiment in your copy). Do not guess from reading alone; if you could not prove it, say so.
2. History: the commit that added the test (`git log --diff-filter=A`), whether the test could have been green
   then, and the commit or uncommitted change that made it red (`git log -S`, `git show`, diff against
   `S/trees/commit-2007a9fdbb`). Useful known patterns in this code base (verify, do not assume):
   - merge hybrids from the merges a9b477c32a (2026-10-28), 87ac925b4a and 17f5004874 (2026-10-30), 89e3e9c0e7
     (2026-10-23): one side's test kept with the other side's product behaviour;
   - plan-shape assertions that predate the semantic projection boundary (`NativeRootPipeline`, 2026-11-04) or
     the measured strategy selector (PR #6360, commit 855a77e816, 2026-11-06);
   - fixtures that act before the store's post-ready maintenance has finished (fix pattern:
     `LmdbTestUtil.awaitBackgroundMaintenance(store, 30, TimeUnit.SECONDS)`), or that race the asynchronous
     value cleanup (`setAsyncValueCleanup(false)`);
   - forced strategies that decline (`could not be forced ... offered and declined (...)`);
   - plans without a price (the planner's "unknown stays unknown" rules) — those belong to the planner owner:
     report the mechanism, propose nothing.
3. Verdict, one of: REAL-BUG (say the user-visible effect: wrong results / lost rows / hang / slower plan / only a
   metric or explain text), OUTDATED-TEST (name the deliberate change that the test contradicts and the evidence
   that it was deliberate), WRONG-FIXTURE (say what the fixture gets wrong).
4. Proposed fix in two or three sentences (which file, what change). Do NOT implement it unless your task says so.

## Reporting — keep the owner informed
- Maintain `<your evidence dir>/STATUS.md`: append one dated line after every significant step (what you ran,
  what you learned). The owner reads this file while you work.
- Hard stop after 40 minutes of wall time or when the diagnosis is complete, whichever comes first; hand back
  what you have, marking what is proven and what is not.
- Final message: conclusion first; then one block per cluster (cases, mechanism with file:line, proof, history,
  verdict, proposed fix); then what is unproven. Plain prose and small tables. Paths of evidence files.
