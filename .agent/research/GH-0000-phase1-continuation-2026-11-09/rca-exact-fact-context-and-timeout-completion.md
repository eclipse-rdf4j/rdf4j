# RCA: the exact-cardinality fact of `?s lib:name ?o` flips between 45,337 and 1 (LIBRARY q10 / q11)

Routine C (investigation). No production code was changed anywhere. A test-only change exists in the private
copy `<scratch>/trees/exactfact` (`changes.diff`, `changed-files.txt`). All evidence is in `evidence.txt`;
raw run output is in `runs/`; the scratch drivers are in `probe-src/`.

## Verdict: (b), enabled by (d)

It is one expression, and its key is right for what the planner believed. The two publications are the same
alpha-normalised statement pattern `?v0 lib:name ?v2`, under the same applicability: no bound input, no correlation.

- **(b) Bound open recorded as context-free.** q11's node `?member lib:name ?memberName` was planned as an
  independent, unbound, exact-fact-eligible leaf. That is its own OPTIONAL region, physical key `9c088465…`
  ("independent-hash"). The executor ran the enclosing OPTIONAL as a bind join (`LeftJoinIterator`). The inner
  OPTIONAL ran as `BadlyDesignedLeftJoinIterator`, which evaluates this leaf with the outer row's bindings, so
  `?member` was bound. That open returned the one name of one member. The runtime records an exact fact from any
  single exhausted open. It never checks whether that open's input bound the node's variables.
- **(d) Time-limit cut reported as completion.** The bound execution had `opens == 1` only because q11 was cut by
  its time limit after the first outer row. The feedback root reported that cut as a completed execution
  (`rootCompleted=true`). The cause: `LookAheadIteration` turns the time limit's thread interrupt into
  `hasNext() == false`. `RuntimeFeedbackRootIterator` then records that as exhaustion.

Either defect alone would have prevented this flip. Each one is a defect in its own right, and both have a
deterministic red test.

## 1. The two sub-expressions and why their keys are equal

**Shared key.** Logical key `f89ab86d…`, decoded:
`llk1 | statement-pattern | expr 167627a6… | children 80852ffc… | pred 167627a6… | visible v0,v2 | requiredOuter none | bag|duplicate-sensitive|sparql-unbound | store-defaults|DEFAULT_CONTEXTS|mapped-read-v2:planes:1`.

Applicability `9b097852…` =
`lap1[bindingShape=-2923398497251088046, correlation=5513419737518906913 (=avalanche(mix(fnv("none"),0))), bucket=input:0e2a58cb… (=sha256("unbound"))|range:unknown|guarantee:scalar_fallback, dataEpoch=630, catalogEpoch=…, modelEpoch=2]`.

**q10, "branch inventory excluding branch 0".** The writer of 45,337 is `StatementPattern(?branch lib:name ?name)`.
- SPARQL: the second UNION branch, `{ ?branch a lib:Branch ; lib:name ?name . }`.
- Algebra: `Join[R] < Union[R] < Join[R] < Filter < Extension < Filter < Group < Extension < Projection < QueryRoot`.
- Physical key: `7eca57bb…`.
- In plan `757a38434e5bbda9` this node runs as one unbound open: `predicted=45337 actual=45337 opens=1 exhausted=1`.

**q11, "denormalized catalog and loans view".** The writer of 1 is `StatementPattern(?member lib:name ?memberName)`.
- SPARQL: `OPTIONAL { ?member lib:name ?memberName . OPTIONAL { ?branch lib:name ?branchName . OPTIONAL { ?book lib:title ?bookTitle . } } }`.
- Algebra: `LeftJoin[L] < LeftJoin[R] < LeftJoin[L] < LeftJoin[L] < Projection < Order < Reduced < QueryRoot`.
- Physical key: `9c088465…`.
- `?author lib:name ?authorName` (physical key `e3964a30…`) carries the same key too. It was never opened before
  the time limit, so the recording shows it as "rejected".

**Key construction.** `LmdbMappedFrontierLearningSession.java:463-481`:

```java
long correlationFingerprint = ownInput || context == null ? 0L : context.correlationMaskId();
Collection<String> inputNames = ownInput ? List.of() : inputBindingNames(context);
...
inputShape = inputNames.isEmpty() ? "unbound" : LeoOperatorKey.alphaNormalizedInputBindingShape(basis.expression(), inputNames);
String requiredOuter = correlationFingerprint == 0L ? "none" : "alpha-correlation:" + LearningKeyCodec.digest(inputShape);
LogicalLearningKey logicalKey = "unbound".equals(inputShape) && "none".equals(requiredOuter)
        ? basis.uncorrelatedKey()
        : LogicalLearningKey.of(basis.operator(), ..., requiredOuter, basis.semantics(), basis.datasetScope());
```

The same method builds the applicability at lines 491-497. It goes from `"input:" + digest(inputShape)`, the
correlation, the range and the guarantee into `new LearningApplicability(bindingShape, correlationContract, bucket, ...)`.

Eligibility is set at line 281, `stamp(..., exactFactEligible && unconditioned(identity), ...)`. Lines 1453-1459
define `unconditioned`: correlation `"none"` and an `input:digest("unbound")` bucket. Lines 815-817 add
`EXACT_FACT_ELIGIBLE`.

The fact cell is resolved and keyed by `LmdbOperatorFeedbackStats.java:446-449` and `2134-2141`:

```java
return "efk1|" + LearningKeyCodec.encode(logicalKey.externalForm()) + '|' + LearningKeyCodec.encode(applicability.externalForm());
```

**What is missing.** The key's "input/correlation" fields come from the planner's cost context. That is the
`PackedCostContext` prefix and correlation mask, which are empty for a leaf priced inside its own OPTIONAL region.
The fields do not come from the input the executor actually supplies when it opens the node. Nothing at runtime
checks that a fact under an `unbound` applicability was observed with an unbound input.

The write guard is `LmdbOperatorFeedbackStats.java:718-721`:

```java
if (destination.exactFact != null && observation.exactLogicalCardinality() && observation.opens() == 1L) {
    destination.exactFact.rows = observation.actualRowsSum();
```

This uses `opens == 1` as a proxy for "unbound". The open's `BindingSet` is available:
- `DefaultEvaluationStrategy.java:2318` calls `target.open(bindings)`.
- `RuntimeFeedbackAccumulator.java:100-106` forwards it to `destination.open(input)`.
- `BoundRuntimeFeedbackDestination.open` (`LmdbOperatorFeedbackStats.java:835-843`) uses it only for
  learned-filter qualification.

`InvocationAggregateView.exactLogicalCardinality()` (`InvocationAggregateView.java:113-117`) is purely
termination-based. In q11 the input was bound because:
- The enclosing OPTIONAL executed as `LeftJoinIterator` (r2 `ALGORITHMS`).
- Its right side ran as `BadlyDesignedLeftJoinIterator`.
- That iterator evaluates its left arg (this leaf) with `getFilteredBindings(inputBindings, problemVars)`
  (`BadlyDesignedLeftJoinIterator.java:76`). That removes `?branch` and `?book` but keeps `?member`.

## 2. True cardinality: 45,337

| Source | Count of `?s lib:name ?o` |
| --- | --- |
| `getStatements(null, lib:name, null, false)` on a clone | 45,337 |
| `SELECT (COUNT(*) …)`, includeInferred=false | 45,337 |
| By subject type | Author 40,251 + Member 5,081 + Branch 5 |

q10's value is correct. q11's value of 1 is the count for one bound `?member`. Each member has one name.

q11 reported `exactLogicalCardinality=true` with `opens=1` for three reasons:
1. The leaf really did exhaust its one bound open.
2. Only one outer row ever arrived. The 5-pattern join chain produced its first row. Then
   `BadlyDesignedLeftJoinIterator` evaluated `?branch lib:name ?branchName ⟕ ?book lib:title ?bookTitle` without
   `?branch` and `?book`: roughly a 45K x 257K product. That stalled until the time limit. q11 timed out in all 5
   recorded rounds, again here at 10 s, and still at 240 s (r2).
3. The time-limit cut was published as a completed root. The time limit's escalation step 2 interrupts the
   evaluating thread (evalMs 12,016 = 10 s plus the 2 s interrupt grace). Then:
   - `LookAheadIteration.hasNext()` returns `false` on an interrupted thread (`LookAheadIteration.java:61-65`).
   - `RuntimeFeedbackRootIterator.hasNext()` sets `exhausted = true` (`DefaultEvaluationStrategy.java:3283-3286`).
   - `close()` publishes `rootCompleted = exhausted && !failed` (line 3336).
   - Captured stack: `TimeLimitIteration.hasNext → RuntimeFeedbackRootIterator.hasNext:3286 → close:3336 →
     RuntimeFeedbackCompilation.publish → … → publishInScope:724`.

The same publication accepted other truncated observations as "exact":
- `ac1bf433`: predicted 5.5e7, actual 0, `exhausted=1`.
- `0f10972f`: predicted 1.0e6, actual 0, `exhausted=1`.
- The root: predicted 1.2e18, actual 1.

It also accepted 15 leaves that were closed partially (`exhausted=0`).

Not involved: dataset, inference or graph scope (c). The dataset scope and read plane (`planes:1`) are identical in
both queries.

## 3. Impact: yes, the other query reads it, and it changes the plan

The planner reads the fact at `LmdbMappedFrontierLearningSession.java:302-312`. A finite fact replaces the output
rows, sets the guarantee to `DATABASE_EXACT`, and sets the estimate source to `frontier-v2-exact-fact`.

**Controlled experiment (r1 S6).** One learned state after q10 and q11 had run. Only the fact cell was changed, by
reflection. The pipeline decision cache was cleared and the epoch bumped:

| Fact value | q10 plan | q10 `?branch lib:name ?name` | q11 plan | q11 member/author/branch name nodes | q11 root estimate |
| --- | --- | --- | --- | --- | --- |
| 45,337 or absent | `9c741570df78bbb2` | 45,337 | `2c304b98…` | 45,337 | 1.21e18 |
| 1 | **`757a38434e5bbda9`** | **1 (source exact-fact)** | `2c304b98…` | 1 | 1.83e12 |

`757a38434e5bbda9` is exactly the q10 plan in the recorded F1 run from P1 to P5. P0 and E1 had `f46a3c84`, before
any fact existed. In every round, q11's E-round write decided q10's next plan:
- In each E round q10 runs first, so it plans with q11's 1. It then writes 45,337 with its single unbound open.
- q11 then plans with 45,337 and writes 1 again.
- So each query always plans with the other query's value.

The natural sequence (r1 S5) reproduces q10 → `757a38434e5bbda9` after q11.

Runtime effect in this state, on a loaded machine with 2 runs each:

| q10 plan | Fact | evalMs |
| --- | --- | --- |
| `757a38434e5bbda9` | 1 | 2,958 and 2,695 |
| `9c741570df78bbb2` | 45,337 | 4,801 and 3,858 |

So the wrong fact makes the plan flip with every round, but I could not show that it slows anything down. The
plan it selects happened to be faster here.

## 4. How widespread

**In the recorded data, this is the only key whose stored value changes.** But both mechanisms are general.

**(d) is systemic for the "denormalized view" family.**
- Of 301 timed-out evaluations in F1, 19 had accepted publications (`rootCompleted=true`) and 17 wrote exact
  facts. They were LIBRARY, ENGINEERING, HIGHLY_CONNECTED and PHARMA q11.
- r3 reproduces `rootCompleted=true` on timeout for ENGINEERING q11 and PHARMA q11.
- Their facts (520, 955, 267,292) match the planner's raw counts, so they are right by luck: those leaves finished
  before the cut.
- Independently of exact facts, every accepted timed-out publication feeds truncated "complete" observations into
  the LEO model.

**(b) needs this shape.** An exact-fact-eligible node gets an uncorrelated, unbound identity because the planner
priced it as its own region. Typical cases are an OPTIONAL right side, or a bind-join inner side that later
planning turns uncorrelated. The executor then opens that node with outer bindings: a `LeftJoinIterator` or
`BadlyDesignedLeftJoinIterator` around it, a `JoinIterator` inner, or a fallback from the hinted hash.

- In ENGINEERING, HIGHLY_CONNECTED and PHARMA q11, 24 of 31 exact-eligible leaves sit under an OPTIONAL right side
  (6/8, 6/8, 12/15). LIBRARY q11 has at least the 2 `lib:name` leaves; its other leaves were not enumerated.
- q10's plan `9c741570…` runs the same uncorrelated key with `opens=5` (node `7eca57bb`) and `opens=772,684`
  (node `35c6ebb4`).
- Today only `opens == 1` keeps these out of the fact table. So a wrong fact is written whenever the outer side
  delivers exactly one row before completion. That can be a cut misreported as completion (this case).
- It can also be a legitimately one-row outer side: "look up one entity, then OPTIONAL attributes". Examples are
  `<x> :p ?y OPTIONAL { ?y :name ?n }`, a one-row VALUES, or a LIMIT-1 sub-select on the left. That shape is absent
  from the theme set.

**Related, same root cause, not exact facts.** For `opens > 1` the LEO logical OUTPUT_ROWS posterior of the
uncorrelated key is fed `raw × Σactual/Σpredicted`. For q10's `7eca57bb` with 5 opens that is
45,337 × 5 / 226,685 = 1, so LEO is also learning the per-binding count as the context-free one. See
`FrontierLearningModel.logicalCardinalityObservation`.

## 5. Failing tests and proposed fixes (not implemented)

The test file is `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbExactFactExecutionContextTest.java`
in the private copy. The store is tiny: one loan, 40 `ex:name` triples, default `LmdbStoreConfig`, frontier rebuilt.

**`optionalSideOpenedWithOuterBindingsMustNotPublishContextFreeExactFact`**
- Plans `SELECT * { ?loan ex:borrowedBy ?member OPTIONAL { ?member ex:name ?memberName } }` with the real planner.
- Asserts that the planner stamped the standalone `?s ex:name ?o` exact-fact key on the OPTIONAL side.
- Overrides only the LeftJoin's `optimizer.joinAlgorithmHint`, so the executor uses its ordinary OPTIONAL operator
  `LeftJoinIterator`, as around q11's node. Asserts that this operator actually ran.
- Asserts that the fact is absent or 40, and that a fresh later planning of `?who ex:name ?name` estimates 40.
- Red: fact `1.0`, later estimate `1.0` (source `exact-fact`).

**`executionInterruptedInsideThePipelineMustNotPublishExactFact`**
- `SELECT * { ?s ex:name ?o FILTER(<fn>(?o)) }`. The FILTER function interrupts the thread on its third call, which
  is a deterministic stand-in for TimeLimitIteration's step-2 interrupt.
- Red: fact `3.0`, later estimate `3.0`.

Surefire report (`surefire/org.eclipse.rdf4j.sail.lmdb.LmdbExactFactExecutionContextTest.txt`):
```
Tests run: 2, Failures: 2, Errors: 0, Skipped: 0
optionalSideOpenedWithOuterBindingsMustNotPublishContextFreeExactFact: exact fact of ?s ex:name ?o must be absent or the true count 40 but was 1.0 ...; a later planning ... ==> expected: <40.0> but was: <1.0>
executionInterruptedInsideThePipelineMustNotPublishExactFact: exact fact of ?s ex:name ?o must be absent or the true count 40 but was 3.0 ...; a later planning ... ==> expected: <40.0> but was: <3.0>
```

**Fix for (b): record whether each open's input was context-free.**
- In `LmdbEvaluationStatistics.resolveRuntimeFeedbackTarget(QueryModelNode, contract)` the node is in hand. Pass
  the node's variable names (or a precomputed name array) through to `BoundRuntimeFeedbackDestination`.
- In `open(BindingSet input)`, set `boundOpen |= input binds any of those names`.
- `publishInScope` then writes the exact fact only if `opens == 1 && !boundOpen`.
- `FrontierLearningModel.observeResolved` must skip the absolute logical OUTPUT_ROWS observation for an
  unconditioned applicability when `boundOpen`. Otherwise LEO keeps learning 1.
- Cost: a few `hasBinding` checks per open, not per row.
- Facts lost: only those observed under bound inputs, which are always wrong for an unconditioned key.

A planner-side alternative is not to stamp `unconditioned`/`EXACT_FACT_ELIGIBLE` on regions that an enclosing
operator may evaluate with injected bindings. It is weaker: the executor picks bind join versus hash after planning,
because hints are advisory and the adaptive hash falls back to a correlated `LeftJoinIterator`.

**Fix for (d): count a terminal `false` while interrupted as a cancellation.**
- In `RuntimeFeedbackRootIterator.hasNext()` (`DefaultEvaluationStrategy.java:3283`), treat a terminal
  `delegate.hasNext() == false` observed while `Thread.currentThread().isInterrupted()` as not exhausted.
- In `RuntimeFeedbackCountingIterator.hasNext()` (line 2328), and in the ResultSize/Timed counterparts at lines
  3440/3516, classify it as `CANCELLED`.
- Also make `RuntimeFeedbackRootIterator` implement `CooperativeCancellation`. TimeLimitIteration's step-1 request
  then marks the root cancelled even if a lower operator swallows the interrupt.
- Cost: one `isInterrupted()` read per terminal `false`.
- Facts lost: none that are valid. All feedback from timed-out executions becomes rejected, as intended. Today
  19 of 301 timed-out evaluations leak into the learned state.

**Neither fix widens the key.** Widening the key, for example with the executor's algorithm, would not help: the
same planned node can be opened bound or unbound depending on the run-time operator choice.

## What I could not prove

1. **No fully natural small-store reproduction of (b).** On tiny data the planner either chose an independent hash
   OPTIONAL, which publishes the correct count, or put only telemetry contracts on nested-OPTIONAL leaves. The test
   therefore overrides one join hint to get the executor's default `LeftJoinIterator`. On the theme store the
   natural shape is shown: planner contract `9c088465…` independent-hash, executed bound inside
   `LeftJoinIterator`/`BadlyDesignedLeftJoinIterator`.
2. **Why the planner gave q11's nested-OPTIONAL leaf an unbound identity.** Its planning was
   `FRESH/BUDGET_EXHAUSTED`, so a fallback path may be involved. I did not establish it.
3. **No performance harm from the wrong fact.** The fact=1 plan of q10 was faster here. In my state, q11's plan sha
   did not depend on the fact. The recorded q11 plan changes (`ce07e09f`, `7c7de92d`) also involve other LEO
   movement.
4. **Plan-cache replay after a fact change.** In the small store, re-planning the same query text right after the
   fact changed was served from `PIPELINE_CACHE` with the old estimate of 40. Whether the cache should treat an
   exact-fact change as invalidating was not investigated; the test uses a new query text to force a fresh plan.
5. **The test's interrupt is simulated.** It comes from a FILTER function, not a real TimeLimitIteration, to stay
   deterministic.
