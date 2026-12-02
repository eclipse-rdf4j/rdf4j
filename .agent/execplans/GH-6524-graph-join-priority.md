# GH-6524. Let binding suppliers precede a probeable GRAPH

A query that supplies graph names and item identifiers should be able to use both to look up statements in the selected graphs. On the reported LMDB fixture, the current plan produces 84,612 graph rows to return three distinct solutions. The intended plan produces four graph rows, including a required duplicate, and returns the same three solutions. This specification covers priority selection for an ordinary inner join and the obligations of the physical plan that executes it.

RDF4J reference revision is `66b81cdb8c87db3c83562e62c18e92cd854ba70e`. The proof reference is `hmottestad/sparql-lean` at `5525a1ac337d3d872dc4fad2f6388f357e5578cc`, Lean 4.36.0. Maintain this living specification under the repository’s [ExecPlan conventions](../PLANS.md).

## Progress

- [x] (2026-12-02) Reproduce the reported graph enumeration.
- [x] (2026-12-02) Exercise the priority hint in isolation.
- [x] (2026-12-02) Type-check the query-specific proof obligations.
- [x] (2026-12-02) Capture production regression tests and controls.
- [x] (2026-12-02) Implement classification and join-group admission.
- [x] (2026-12-02) Verify physical work and query semantics.

## Context and orientation

`GRAPH ?g { P }` evaluates `P` with a named **active graph**, the graph from which its ordinary triple patterns read. It then compatibly joins the public `?g` binding with the body output. A solution mapping is a partial assignment of variables to RDF terms. Two mappings are compatible when every variable they both bind has the same RDF term. A bag counts repeated mappings separately. In particular, `UNDEF` omits a binding, and two equal rows in a supplier count twice.

In the standard pipeline, graph scope processing precedes magic-property rewriting, normalization and removal of identity projections. Join ordering then flattens ordinary joins and puts operands containing a graph boundary into its priority list. Priority operands are planned in their own scope and placed ahead of ordinary arguments. The existing prepared evaluator can already probe a graph appearing on the right, using a **restriction frame** to carry candidate key values separately from public body input. The change is to let join ordering consider that orientation. [Pipeline](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/StandardQueryOptimizerPipeline.java) · [Join ordering](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/QueryJoinOptimizer.java) · [Physical join selection](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/evaluationsteps/JoinQueryEvaluationStep.java) · [Graph evaluator](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/evaluationsteps/GraphQueryEvaluationStep.java)

The fixture has this shape. The lists below stand in for the three item rows and 42 graph-name rows in the full reproduction.

    PREFIX ex: <http://example.com/vocab/>
    PREFIX owl: <http://www.w3.org/2002/07/owl#>
    SELECT DISTINCT ?item ?itemType ?g ?doc ?itemVersion ?docVersion ?origin WHERE {
      VALUES ?item { <urn:i1> <urn:i2> }
      VALUES ?g { <urn:g1> <urn:g1> <urn:g2> }
      GRAPH ?g {
        ?doc a owl:Ontology . ?item a ?itemType .
        OPTIONAL { ?item owl:versionIRI ?itemVersion }
        OPTIONAL { ?doc owl:versionInfo ?docVersion }
      }
      OPTIONAL { GRAPH <http://example.com/graph/registry> { ?g ex:derivedFrom ?origin } }
    }

Two guards explain the existing plan. Both were present at the branch’s merge base with main, `a59575d589`. First, `getSubSelects` gives priority to an operand containing a GRAPH boundary. Second, when the resulting join has GRAPH on the left, `JoinQueryEvaluationStep` can reverse the loop for an ordinary right operand only if its prepared step supplies a restriction plan and binding injection is safe. The inner join of the two VALUES tables supplies no such plan. The subselect workaround gives the right operand an independent evaluation contract. The proposed order lets the physical planner find the existing restriction plan on the graph side directly. The merge base also contains the OPTIONAL reorder safety check, inherited graph-frame checks and ordered-join checks. Each protects a distinct observable property.

## Semantic contract and proof obligations

Fix the original invocation, correlation bindings, effective dataset and read view. Let `N` be the eligible named graph names and `B(n)` the successful, stable bag produced by the unchanged body in active graph `n`. Let `G` denote the public graph relation, `I` the item supplier, and `S` the graph-name supplier. These symbols denote evaluated bags. Establishing that the Java operands can be observed this way is an implementation obligation.

| Planning decision | Lean result and premise | RDF4J obligation |
|---|---|---|
| Move a graph behind ordinary inner-join suppliers | `Bag.join_comm` and `Bag.join_assoc` give `G ⋈ (I ⋈ S) = I ⋈ (S ⋈ G)` on stable bags. | Preserve each operand’s original scope, correlation, and observable demand. Every changed sibling evaluation must be independent or equivalent to the original compatible join. [Commutation](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/AlgebraLaws.lean#L18) · [Association](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLowering.lean#L136) |
| Select a graph from one supplier row | For `μ(g) = n`, `Bag.graph_lower_bound` yields `joinRow μ (B(n))` if `n ∈ N` and the empty bag otherwise. `Bag.join_graph_lowered_correct` retains enumeration for an unbound row. | Read the **actual** frame. Preserve RDF term identity, effective dataset, repeated selector equality and final compatibility. All-bound and uniform-value facts have different meanings. A non-name bound value cannot match an eligible name. [Per-row law](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLowering.lean#L212) · [Mixed bags](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLowering.lean#L260) · [All-bound suppliers](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphBindingFacts.lean#L278) |
| Skip a membership lookup | `Bag.graph_lower_guarded_by_body` requires that the body gives zero rows for an absent context. A nonempty mandatory BGP can witness existence. A left join with no left rows also has no rows. | A match witnesses membership only when its source and selected context establish membership in the effective dataset. A guarded body that can produce rows in an empty graph needs the original membership check. Preserve default-graph aliases and blank-node provenance through the existing selector path. [Membership premise](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLowering.lean#L299) |
| Use a body key through both version optionals | `evalBGP_mustBind` binds each ordinary variable in a successful BGP. `Bag.mustBind_leftJoin` preserves left-side guarantees. `Bag.joinRow_leftJoin_of_mustBind` requires **every variable in the incoming key** to be guaranteed on the left. | In the fixture the body key has domain `{item}`. The mandatory `?item a ?itemType` match absorbs that key. `g` is a context parameter. The two-variable mapping `{g,item}` does not satisfy the same OPTIONAL premise. Delegate all physical key transfer to the existing operator-specific rules. [BGP bindings](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphBindingPatterns.lean#L176) · [OPTIONAL](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLoweringOperators.lean#L327) |
| Compose a UNION supplier or a bag-observing parent | `Bag.joinGraphLowered_union` preserves each occurrence in each arm. Substitution under a function of the result bag follows by congruence. | Execute supplier occurrences exactly once in the logical join. Reuse of a physical probe must replay the correct multiplicities. The fixture’s registry OPTIONAL, projection and DISTINCT consume the same bag. [UNION](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLowering.lean#L283) · [Duplicate counterexamples](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLoweringCounterexamples.lean#L238) |

The full Lean evaluator bridge covers normalized positive BGP/VALUES/JOIN/UNION bodies at sufficient recursion depth. The OPTIONAL argument above composes separately proved **bag** laws. The specification does not claim a full-evaluator theorem for every OPTIONAL expression or a refinement proof for RDF4J’s Java code. A parent that observes occurrence identity, effects, errors or order needs its own preservation argument. Lean gives concrete examples where swapping joins changes an occurrence-sensitive filter, and where an empty left input must still reveal a non-silent SERVICE failure. [Evaluator bridge](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLoweringBridge.lean#L257) · [Counterexamples](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/RewriteTests.lean#L43)

Performance is a separate acceptance condition. Even for Lean’s positive-body scan model, the general no-more-work theorem assumes bound selectors and distinct selected names. A duplicated selector can make repeated probes cost more. The RDF4J fixture deliberately repeats a graph name and has more than one item per graph. Use statistics to choose an orientation and telemetry to verify this fixture. [Scan work and duplicate case](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/ScanPlansGraph.lean#L287)

## Plan of work

### Milestone 1. Establish the observable contract

Run the checked-in LMDB test at default scale with the generic evaluator, which the fixture selects explicitly. Freeze the failing telemetry report before later Maven runs replace it. Add the equivalent supplier formed by two UNION arms of repeatable VALUES, and a bag-level assertion before DISTINCT. For the smaller UNION reproduction, use 96 named graphs, one matching triple in each, and two supplier names, one present and one missing. The unrestricted graph emits 96 rows, while a selective plan emits one and returns the present name. These two reproductions detect accidental dependence on a particular VALUES tree shape. [Reported fixture](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbGraphValuesJoinOrderTest.java)

### Milestone 2. Classify each graph on the normalized tree

Use a prepass at entry to the join planner, immediately before it extracts and orders join groups. Record an immutable set of **candidate seek names** on each eligible direct `Graph` occurrence using existing transient query-model metadata and an evaluation-layer private key. A nonempty set is the flag. A seek name is a public binding the existing restriction compiler could use to narrow candidate work. Reuse `RestrictionCompiler.potentialGraphSeeks` for names and `GraphBodyMembership.of(body, sourceValueFactoryIsTrusted)` for the witnessed/guarded/unsupported classification. Use the actual factory trust decision for the planning source. The classification describes an opportunity before a source view or concrete frames exist. [Candidate analysis](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/restrictions/RestrictionCompiler.java) · [Membership analysis](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/restrictions/GraphBodyMembership.java) · [Metadata API](../../core/queryalgebra/model/src/main/java/org/eclipse/rdf4j/query/algebra/QueryModelNode.java)

For AUTO and REQUIRE_RESTRICTED, admit local, repeatable, discardable bodies supported by that analysis. A WITNESSED body has the absent-context premise above. A GUARDED body is eligible only for a plan retaining the original membership check and observation contract. Keep existing priority for unsupported or unknown semantics and for OFF and FORCE_INDEPENDENT. Stop discovery at SERVICE boundaries. Classify nested local graph occurrences in their own scope. An enclosing subquery, OPTIONAL, MINUS, rank or projection needs its own operator rule before a descendant hint can affect the enclosing operand.

Compute classification for the current optimizer run after rewrites that can change the body, its selector, or its public names. Node cloning copies the metadata map. Clear or replace a prior value when revisiting an occurrence, including when the new decision is ineligible. Bind metadata lifetime to the current planning pass or recompute on a changed subtree. A serialized, cloned, manually constructed or reused tree must be safe with absent or stale metadata. Avoid opening graph catalogs, executing callbacks, or consuming one-shot VALUES to compute the flag. The default LMDB planner uses an order-blind triple-source wrapper. Physical source certification belongs to preparation against the real execution source. [Clone behavior](../../core/queryalgebra/model/src/main/java/org/eclipse/rdf4j/query/algebra/AbstractQueryModelNode.java) · [LMDB pipeline](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStandardQueryOptimizerPipeline.java)

### Milestone 3. Admit a change of priority at an ordinary join

At the current flattened inner-join group, evaluate the following decision once per candidate occurrence. Preserve nested scope boundaries during flattening.

    if a graph candidate has an eligible sibling supplier
       and the changed order preserves evaluation scopes, demand and observable order:
        include that graph in ordinary cost-based ordering
    otherwise:
        use the established priority decision

An eligible sibling exposes a compatible key from the candidate set. Use scoped output facts and the existing potential-seek checks. Distinguish possible, guaranteed, and fixed bindings. A supplier with a possible key can justify a candidate with runtime fallback. An all-`UNDEF` column alone supplies no selective lookup. Apply the same criterion to a VALUES table, its inner join or UNION, and another certified producer of the same key. Shared names hidden by a projection or scoped only to a nested body do not qualify. Require known, repeatable behavior for the portions that change evaluation occurrences. Respect inherited graph frames, LATERAL dependencies, required order, merge joins, scope-changing BIND/subselect behavior, and demand for potentially fatal or observable operations. If any operand whose relative order changes lacks an applicable proof, retain the established ordering for that move.

Check the proposed order against the original join-entry bindings. For each operand that would receive a different input, establish independent evaluation or compatibility-equivalent binding injection for the names it could newly receive or lose. Check observers above the group as well. An occurrence-sensitive FILTER wrapped around a join can distinguish two orders even when every leaf is a repeatable VALUES table. Ordinary projection and DISTINCT of a stable result bag pass the congruence argument in the first Lean example. A parent with unknown observations requires the established order. In particular, `RestrictionCompiler.hasPotentialSeekFrom` intentionally reports a possible seek for a single-use VALUES source with unknown columns. That answer alone cannot certify inspecting, moving or replaying that source.

Implement the decision where `QueryJoinOptimizer.JoinVisitor` collects priority operands. Both `getSubSelects` and `hasUnsafeOptionalReorder` use the priority classification. Keep those consumers consistent with the actual order and preserve the existing subclass hooks. Preserve independent optimization of the graph body when moving its outer occurrence into the ordinary list. Outer supplier names can price a physical lookup. They must never become guaranteed lexical inputs to a filter, BIND or nested subquery. Preserve `TupleExprs.containsGraphBoundary` and `requiresIndependentEvaluation`, which also guard runtime binding visibility. Use a separate priority decision from these scope predicates. Genuine subselects and independently prioritized extensions retain their existing contracts. [Join visitor](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/QueryJoinOptimizer.java) · [Scope predicates](../../core/queryalgebra/model/src/main/java/org/eclipse/rdf4j/query/algebra/helpers/TupleExprs.java)

The cost model may still choose graph-first. No fixed graph count, VALUES size threshold, or unconditional VALUES-first rule follows from the proofs. Keep the logical `Graph` node and run ordinary physical admission for the chosen orientation. The prepared plan validates source view, effective dataset, available seek slots, guarded membership, and frame values. AUTO retains a semantically equivalent independent evaluation when preparation or a runtime probe cannot certify the fast path. REQUIRE_RESTRICTED retains its existing refusal contract. A fallback must preserve results and observable failures **after** the changed order. The hint grants no authority to send a whole sibling row into the body. [Runtime admission](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/evaluationsteps/GraphQueryEvaluationStep.java) · [Physical costs](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/restrictions/RestrictionJoinCost.java)

Use this contract wherever the standard join optimizer runs. LMDB also has a distinct experimental sketch planner and a later native graph-fusion pass. Exercise the normal entry points with both engine settings. Where another planner already selects an equivalent plan, measure its own physical access counters. Where it consumes this hint, compute it after that pipeline’s own rewrites and apply the same scope and eligibility rules. Top-level OPTIONAL/MINUS probe selection and extending the grouped-aggregate rules are independent changes. [LMDB planner selection](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbQueryOptimizerPipeline.java) · [Native graph fusion](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeGraphFusion.java)

## Validation and acceptance

Compare complete multisets of binding names and RDF terms against independent evaluation. Assert physical work separately. Favor a counted graph catalog or statement source when a backend’s logical explain nodes cannot report actual opens. A null telemetry field supplies no evidence of zero work.

| Fixture or control | Required observation |
|---|---|
| Reported query, full data | Exact three expected mappings after DISTINCT. Four pre-DISTINCT occurrences, including the repeated target. Variable-graph output within the existing bound of 126. Both item and graph restrict source work. Use body opens and statement reads alongside output count. |
| Supplier representation and nesting | Same bag for source-order permutations, an equivalent UNION, duplicate rows across arms, a retained projected key, and the occurrence nested inside another ordinary join. A supplier exposing only an unrelated or hidden name gives no reason to change priority. |
| Bound, unbound, conflicting and invalid keys | A bound row selects its eligible graph. An `UNDEF` row enumerates eligible names. Mixed/duplicate rows retain all multiplicities. Missing names and bound literals yield no graph match. A physical graph excluded by FROM NAMED yields none. Exercise a selector occurring inside a triple and local/remote blank-node identity through existing adapters. |
| Scope and membership | `GRAPH ?g { … FILTER(BOUND(?g)) }` with no original body binding for `g` preserves its original result. Include a VALUES-only or empty body with existing empty and missing names on a catalog-capable fixture. Include an OPTIONAL with a conflicting right match and a MINUS with disjoint domains. Check the original fallback and witness. [Executable counterexamples](https://github.com/hmottestad/sparql-lean/blob/5525a1ac337d3d872dc4fad2f6388f357e5578cc/Sparql12/GraphLoweringCounterexamples.lean#L89) |
| Observation barriers | Preserve the winning row of a global ordered LIMIT across graphs, independent subquery locals, inherited active-graph frames, and fatal non-silent SERVICE behavior with an empty supplier. Use a deterministic counting/occurrence callback to verify observable evaluations where recurrence matters. Exercise an unknown/custom algebra or source through the ordinary path. |
| Policy and lifetime | Exercise AUTO, REQUIRE_RESTRICTED, FORCE_INDEPENDENT and OFF. Compare repeated preparation, changed/cloned subtrees, and a source refusing restricted preparation. The hint must neither bypass a refusal nor make two preparations disagree on query results. |

Run from the RDF4J root on Java 25 or newer with the repository-local Maven cache. Use the project’s initial quick install procedure, then retain logs for these selections. Preserve the initial failed report separately before rerunning. The first command should turn the known work-bound failure green without weakening it.

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbGraphValuesJoinOrderTest#graphModeDoesNotEnumerateUnselectedGraphs' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbGraphValuesJoinOrderTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/queryalgebra/evaluation GraphJoinPriorityTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/queryalgebra/evaluation QueryJoinOptimizerValuesPlacementTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/queryalgebra/evaluation GraphRestrictionJoinTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb LmdbNativeGraphRestrictionJoinTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py --it --module compliance/sparql GraphRestrictionRepositoryTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/queryalgebra/evaluation --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs

## Replayable Lean evidence

The following six examples compose the pinned library theorems. The two supplier bags and the family of graph-body bags are arbitrary. The fixture-specific premises are visible in the last three examples. Replay this excerpt from the pinned, built sparql-lean checkout. Set `spec` to the absolute path of this Markdown file. Successful checking exits zero.

    set -eo pipefail
    test "$(git rev-parse HEAD)" = 5525a1ac337d3d872dc4fad2f6388f357e5578cc
    test "$(sed -n '/^<!-- BEGIN LEAN -->$/,/^<!-- END LEAN -->$/p' "$spec" | grep -c '^    example ')" = 6
    sed -n '/^<!-- BEGIN LEAN -->$/,/^<!-- END LEAN -->$/ { /^    /s/^    //p; }' "$spec" | lake env lean --stdin

<!-- BEGIN LEAN -->

    import Sparql12.GraphBindingPatterns
    import Sparql12.GraphLoweringOperators

    open Sparql12

    -- The two associations actually seen in the original and candidate plans.
    example {α : Type} (observe : Bag → α) (items graphs : Bag)
        (g : Var) (body : Term → Bag) (names : Finset Term) :
        observe (Bag.join (Bag.graph g body names) (Bag.join items graphs)) =
          observe (Bag.join items (Bag.join graphs (Bag.graph g body names))) := by
      apply congrArg observe
      rw [Bag.join_comm (Bag.graph g body names) (Bag.join items graphs)]
      exact Bag.join_assoc _ _ _

    -- Per-occurrence selector lowering, including duplicates and UNDEF.
    example (supplier : Bag) (g : Var) (body : Term → Bag) (names : Finset Term) :
        Bag.join (Bag.graph g body names) supplier =
          Bag.joinGraphLowered g supplier body names := by
      rw [Bag.join_comm]
      exact Bag.join_graph_lowered_correct _ _ _ _

    -- A UNION supplier contributes each occurrence from each arm.
    example (a b : Bag) (g : Var) (body : Term → Bag) (names : Finset Term) :
        Bag.join (Bag.graph g body names) (Bag.union a b) =
          Bag.union (Bag.joinGraphLowered g a body names)
            (Bag.joinGraphLowered g b body names) := by
      rw [Bag.join_comm, Bag.join_graph_lowered_correct, Bag.joinGraphLowered_union]

    -- In the fixture every graph VALUES row binds g. The outer operators see a bag.
    example (items graphs registry : Bag) (cols : Finset Var)
        (body : Term → Bag) (names : Finset Term) (h : Bag.MustBind graphs "g") :
        Bag.distinct (Bag.project cols (Bag.leftJoin (fun _ => true)
          (Bag.join (Bag.graph "g" body names) (Bag.join items graphs)) registry)) =
        Bag.distinct (Bag.project cols (Bag.leftJoin (fun _ => true)
          (Bag.joinBoundGraph "g" (Bag.join items graphs) body names) registry)) := by
      rw [Bag.join_comm (Bag.graph "g" body names) (Bag.join items graphs)]
      rw [Bag.lower_graph_of_mustBind _ _ _ _ (Bag.mustBind_join_right _ _ _ h)]

    -- A missing mandatory match stays missing through both version OPTIONALs.
    example (itemVersions docVersions : Bag) :
        Bag.leftJoin (fun _ => true) (Bag.leftJoin (fun _ => true) 0 itemVersions)
          docVersions = 0 := by
      simp [Bag.leftJoin]

    -- The incoming domain here contains only the item key in the fixture.
    example (active : Graph) (bgp : List TriplePattern) (itemVersions docVersions : Bag)
        (key : Mapping) (covered : ∀ v ∈ Mapping.domain key, v ∈ BGP.freeVars bgp) :
        Bag.joinRow key (Bag.leftJoin (fun _ => true)
          (Bag.leftJoin (fun _ => true) (evalBGP active bgp) itemVersions) docVersions) =
        Bag.leftJoin (fun _ => true) (Bag.leftJoin (fun _ => true)
          (Bag.joinRow key (evalBGP active bgp)) (Bag.joinRow key itemVersions))
          (Bag.joinRow key docVersions) := by
      have binds := fun v hv => evalBGP_mustBind active bgp v (covered v hv)
      rw [Bag.joinRow_leftJoin_of_mustBind _ _ _ _
        (fun v hv => Bag.mustBind_leftJoin _ _ _ v (binds v hv))]
      rw [Bag.joinRow_leftJoin_of_mustBind _ _ _ _ binds]

<!-- END LEAN -->

## Surprises & Discoveries

On the full fixture the established plan had `Join(Graph, Join(VALUES item, VALUES g))`. A scratch priority hint produced `Join(VALUES item, Join(VALUES g, Graph))`. The prepared evaluator used two graph-right restriction joins. Variable-graph rows fell from 84,612 to four and item/type source rows scanned fell from 50,767,800 to 588. These numbers document one execution on this dataset. The semantic requirement is exact bag equality, and the checked-in telemetry regression supplies the fixture-specific work bound.

On the 96-graph fixture the UNION supplier reduced graph-body opens from 96 to two. Ten control queries run with generic and native evaluation produced matching result bags in all 20 comparisons. Logical graph telemetry supplied opens for generic execution. Top-level OPTIONAL, MINUS and grouped SUM continued to read all 96 graphs in the generic control.

## Decision log

On 2026-12-02, Codex specified a graph-local set of candidate keys and a join-local decision. A graph can describe its potential inputs before join ordering. Useful suppliers, changed operand order and scope safety depend on the enclosing join.

On 2026-12-02, Codex kept physical certification at execution preparation. The Lean laws distinguish selecting an active graph from changing the domain visible to its body. The planner and physical source have different information about those obligations.

On 2026-12-02, Codex specified conditional eligibility for GUARDED bodies. The scratch planner admitted WITNESSED bodies only. Enabling GUARDED bodies requires the empty-versus-missing graph and fallback controls in the acceptance matrix to pass with the membership check in force.

The production implementation uses pass-owned candidate keys and checks possible outputs at the original join entry. It keeps the established priority for plans with observable callbacks or one-shot suppliers. A group beneath an order-sensitive consumer, or with an inherited graph frame, also keeps its established priority. The executable optimizer controls live in `GraphJoinPriorityTest` and `QueryJoinOptimizerValuesPlacementTest`. The originally listed `QueryJoinOptimizerReorderSafetyTest` has its test methods commented out at the reference revision.

Graph-body statement costs can use earlier supplier keys that the restriction compiler can seek inside the body. Binding analysis still sees the original invocation. A parsed property path with a valid `OriginalPathDescriptor` is one access for this purpose. Its internal join layout must survive ordering so preparation can verify the original endpoint roles. The repository’s optional-path tests check both the solutions and the executed path-probe counter.

## Outcomes & Retrospective

The production implementation passed the default LMDB fixture. The variable graph emitted four occurrences across 126 body opens. Its item/type lookup scanned 588 source rows, and the subsequent ontology-document lookup scanned 2,404. Projection retained four occurrences and DISTINCT returned the three expected mappings. The 96-graph UNION control opened the body twice. All twenty generic and native control result bags matched the branch baseline. The 17 cross-store repository cases passed, including path probes and guarded membership. The six embedded proofs replayed at the pinned Lean revision.

A failed classification is recoverable by retaining the established priority. Keep evidence from a failed acceptance test, isolate the violated proof premise, and correct or narrow admission before enabling that case.

Full Maven verification completed with zero failures and errors. Query algebra evaluation reported 4,724 tests with one skipped. LMDB reported 13,690 unit tests with 42 skipped and 162 integration tests with 107 skipped. The focused LMDB run executed all six join-order tests and all 19 native restriction tests.

Revision of 2026-12-02. Initial specification for pre-join GRAPH priority, grounded in the pinned Lean sources and the executed RDF4J reproductions.
