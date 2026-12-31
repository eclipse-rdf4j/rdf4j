# Sealed projection: rule table (2026-11-19)

Status: working tree, uncommitted. Code: `core/sail/lmdb/.../evaluation/NativeSealedProjection.java`.
Oracle: `NativeSealedShapeMatrixTest` (178 shapes on 2026-11-20: 130 sealed, 22 native, 26 refused; the fixture `sealed-shape-matrix.tsv` is the census) and its fixture `lmdb-native/sealed-shape-matrix.tsv`.

## What a sealed projection is

A root `Projection` whose body is not a plain pattern join goes through the semantic projection boundary
(`NativeRootPipeline.projectionBoundary`): the ordinary evaluator runs the body over native leaves so that every row
carries exact origin facts. A *sealed* projection replaces that with one native plan for the whole body, plus a final
step (`RowProjection`) that publishes the same facts the ordinary evaluator would have produced. It is used only for
an invocation with an empty, untracked frame; any other invocation takes the ordinary route (`Choice`).

## The facts a sealed row publishes

- tracked, no request names, no retained parameters, no graph parameters;
- local names = the projected names that are bound, plus the projected names that a *local rule* marks.

Measured on the ordinary evaluator (probe in `native-exact-origin/agents/probe.sh`): for every shape in the matrix a
name is local exactly where it is bound, with two exceptions. A computed BIND target and a VALUES column are local on
every row their node produced, bound or not (a failed expression, an UNDEF cell).

## Local rules

Per node, for each such target: a list of witness masks. The target is local on a row where it is bound, or where
every slot of one mask is bound. Mask 0 means every row of the node.

| Node | Rule |
|---|---|
| Extension (computed element), VALUES | target / every column: mask 0 |
| Filter, MINUS, GRAPH | the argument's (left operand's) rules unchanged |
| Join | both operands' rules |
| OPTIONAL | left rules unchanged; right rules guarded by a witness: a slot the right operand always binds and the left operand never binds. No such slot: refused (`NO_BRANCH_WITNESS`) |
| UNION | a target with mask 0 in both arms keeps mask 0; otherwise each arm's rules are guarded by a slot that arm always binds and the other arm never binds; none: refused |
| Sub-select unit | a projected target with mask 0 inside keeps mask 0; a conditional rule inside: refused |

Witness names are added to the plan's demand projection so their slots are real source columns of every row.

## Logical rules (what the body may contain)

"Real dictionary" below means the source's id space is a `ValueStore` with canonical IRI encoding and canonical
language tags. Then every term has one id, and the ordinary evaluator compares two stored values of one revision by
that id (`LmdbLiteral.equalsNative`), so native id equality is the ordinary evaluator's equality.

| Construct | Admitted when |
|---|---|
| Statement pattern | exact `Var` fields; IRI constants; with a real dictionary also literal constants, planner-resolved constant `Var` subclasses, an inherited context binding (lowered GRAPH) and a group-scope flag on the pattern |
| Join / OPTIONAL / UNION | as before; an OPTIONAL condition keeps its class whitelist; a join key that no operand proves to be a resource needs a real dictionary; a computed target is never a key |
| FILTER | any value expression with a complete read set whose names its own argument can bind (a relocated filter keeps the ordinary route); EXISTS / NOT EXISTS patterns inside are proved as their own closed bodies, correlated with the row, without an assignment |
| BIND | any repeatable value expression (no EXISTS, no extension function); the physical proof admits the planner's computed-copy forms and a constant copy. A constant cannot fail, so its target needs no local rule |
| VALUES | plain repeatable rows |
| MINUS | right operand proved as its own closed body, not correlated, without an assignment |
| Sub-select | DISTINCT / ORDER / slice over an exact `Projection`: proved as a unit with its own variables; gives the enclosing body its projected names. An aggregate sub-select (`Group` below the Projection) gives its projected names with no local rule: a group key or an aggregate result is local exactly where it is bound; an expression computed above the GROUP is refused |
| Property paths | the earlier single-direction closure; with a real dictionary also closures of sequences and of mixed directions whose steps are plain default-graph patterns (`generalPathDomain`); a step may itself be such a closure (nested closures), proved by the same rule. A zero-or-more closure with two variable endpoints is admitted for the single-direction closure of plain default-graph arms, and the parser's zero-or-one wrapper (`Distinct(Projection(Union(ZeroLengthPath, step)))`) as a sub-select unit whose step arm is plain default-graph patterns (plan leaf `ZeroLengthPathPlan` without a context set). A step with its own graph scope stays refused: the native operator's node domain then differs from the enclosing selector's (`LmdbNativeContextSelectionContractTest`); so do a zero-length general closure with two variable endpoints and a zero-or-one path from a constant |
| GRAPH | constant graph (pattern with a constant context); variable graph (`Graph` node, or its physical lowering) with a real dictionary; the name must not be a variable of its own group |
| SERVICE | with a real dictionary, anywhere in the body except inside MINUS, EXISTS or a path step: an island (`GenericEvalPlan` of the Service node), not entered and not proved. It gives the names of the remote pattern: each possible, none assured, none a resource, no local rule. See "SERVICE" below |
| Proved-empty pattern | `EmptySet` |

Still refused, with the reason the explanation shows (`nativeSealedProjectionRefusal`):

- A body with query-scope state or an extension function (`EVALUATION_SCOPED`): `NOW()`, blank-node allocation, a
  custom function. The semantic route prepares such a body again in every evaluation; a sealed plan is compiled once
  and may fold or memoise a result. The plain-pattern proof (`NativeBGPOrigin.valueOnlyCondition`) has no such
  condition: there the native filter compiler evaluates the condition per row in every evaluation, as on main
  (`LmdbNativeFilterOutcomeCompositionTest`, `LmdbNativeScalarFilterTelemetryTest`). Both proofs classify a pinned
  copy of the expression and never rewrite the caller's tree.

- ORDER BY below the projection (`NODE_CLASS:Order`): admitting the row step's own sort produced different rows; reverted.
- A SERVICE inside MINUS or EXISTS (`NODE_CLASS:Service`) or inside a path step (`PATH_SHAPE`), and a body that is
  only a SERVICE (`PLAN_NOT_ROWS`: the planner has no native row plan for it).
- A computed BIND or VALUES in a branch without a witness (`NO_BRANCH_WITNESS`).
- A join operand that can give a row binding nothing while a name is local on it without a value: an all-UNDEF VALUES
  row, a BIND that fails over the empty group (`EMPTY_ROW_RULE`). The ordinary evaluator builds the rows of a pattern
  that reads such an empty row afresh and drops the flag (`NativeBGPGuardOriginTest`), and keeps it when the operand is
  read second, so the fact follows the join order.
- A GRAPH name used as a variable inside its own group (`NODE_CLASS:Graph`).
- Shapes the planner itself hosts generically or with a lexical-scope protocol (`PLAN_NODE_CLASS:GenericEvalPlan`
  for anything but a SERVICE, `PLAN_OPTIONAL`), an OPTIONAL condition the planner relocated (`PLAN_RECIPE`).
- Any invocation with request bindings or a tracked frame (run-time `Choice`): the ordinary evaluator keeps or drops
  retained parameters per branch (measured: an OPTIONAL that matches a bound variable drops its parameter, a mandatory
  pattern keeps it). Not modelled; such invocations keep the exact ordinary route.

## SERVICE (owner decision B, 2026-11-19)

The ordinary evaluator's rule (core, `BindingSetOrigin.externalRow`): a row a SERVICE returns keeps the facts of the
input row it was computed for, and every SERVICE name the row binds is local. It holds on the per-row route and on the
batched route (`ServiceJoinIterator` sends the left rows in runs of rows with equal facts, one invocation per run), so
the facts do not depend on where the SERVICE sits in the join order. For a sealed row this is the default: a name is
local where it is bound, and a failed BIND or an UNDEF cell before the SERVICE keeps its local rule.

- The body's share-safety gate (`EVALUATION_SCOPED`) is checked on the body without its SERVICE nodes: the island
  prepares its SERVICE again in every evaluation (`NativeExecutionContext.genericStep`).
- A BIND in a body with a SERVICE: `NativePrimitiveInputSemantics` treated every such assignment as semantic, because a
  SERVICE backend may read invocation bindings its pattern does not mention. An invocation without any binding has
  none, so the assignment is now semantic for every invocation except the empty one (`emptyInvocationOnly`). The same
  flag lets a root aggregate over such a body dispatch natively.
- A custom `FederatedService` that returns names outside its pattern is outside this rule: the island keeps the
  pattern's names only (as on main).

A query constant the store does not hold (a VALUES term, a variable SERVICE endpoint, a path endpoint) has an id of the
plan's own catalog. The sealed step used to refuse any plan with such a constant (`PLAN_OUTPUT`); it now admits it and
requires the evaluation source to carry the same catalog (`RowProjection.supportsSource`).

## Physical rules (what the plan may contain)

Pattern, single-direction path, Extension, MultiJoin, Join, LeftJoin, Union as before. Added: `FilterPlan` anywhere,
`MultiJoinPlan.filters` and a pattern key range (body has a logical filter); `MinusPlan`; `ValuesPlan`;
`RowDistinctPlan`, `NativeKeyedSubqueryJoinPlan` and the closed leaf `NativeSubqueryPlan` (body has a sub-select);
closed leaves `NativeGraphPlan` (body has a GRAPH node), `GeneralPathPlan` (body has a general path) and the
`GenericEvalPlan` of a Service node (body has a SERVICE). The multiset of alias
and computed assignments and the number of OPTIONAL conditions must still equal the logical ones.

## Scope flags and telemetry

A group-scope flag on a pattern, FILTER, UNION, Join, OPTIONAL, MINUS, Extension or VALUES node is not a refusal with a real
dictionary: every FILTER, BIND and OPTIONAL condition is checked against the names of its own operands only, so the
flag cannot change what it reads. The detached body copy the planner compiles is linked node by node to the original
(`NativeGraphFusion.linkLogicalOrigins`), so executed paths, decisions and runtime metrics of inner operators are
reported on the nodes the explanation shows.

## Modifiers above the projection

An ORDER BY over projected variables directly above a sealed projection, and the slice directly above it, are run
by the sealed row step itself (`rdf4j.lmdb.nativeSealedOrder.enabled`, on by default). Its comparator is the ordinary
value comparator on every key and then the ordinary sort's tie order: rows that tie on every key are ordered by their
visible bindings (more bindings first, then the bound names in name order, then the values in name order; two
different terms of equal value by string form). The sequence and the rows a LIMIT keeps are therefore the ordinary
evaluator's (`NativeSealedOrderInRowStepTest`). The row step does not take the order when two rows with the same
visible bindings could carry different facts (a witness slot of a computed target that is not projected), and the
ordered specialists stay off for a sealed projection. Every other modifier (DISTINCT, an ORDER BY with an expression
key or a key the projection drops, modifiers above those) runs in the generic pipeline over the sealed rows.

## How a rule is added

1. Add shapes to `NativeSealedShapeMatrixTest` and flip their fixture rows to `sealed` (red).
2. Add the rule; run the matrix. The differential (bag, origin facts, key order against the engine switched off) must
   stay green for every shape, whichever route it takes.
3. Run the `NativeSealed*` and origin contract classes, then a batched whole-module run on a frozen snapshot.
