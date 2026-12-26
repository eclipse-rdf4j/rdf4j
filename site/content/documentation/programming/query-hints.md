---
title: "Query hints"
weight: 11
toc: true
autonumbering: true
---
Query hints let the author of a SPARQL query influence how RDF4J plans it, without changing the query's results. They are opt-in: a query without hints is planned and evaluated exactly as before.
<!--more-->

{{< tag " Experimental " >}}

Query hints are an experimental feature. Names, syntax and supported hints may still change.

## Overview

RDF4J's optimizer chooses, among other things, the order in which the patterns of a group are joined. Usually that is what you want. Sometimes, though, you know better than the statistics, for example for a specific data set. A query hint tells RDF4J what you want for one query, or for one part of a query.

Hints only change how a query is evaluated, never its results. An evaluation backend that does not support a hint ignores it.

RDF4J accepts hints in two syntaxes with the same meaning:

- **hint triples** in the namespace `http://rdf4j.org/schema/query-hint#`;
- **`#pragma` comments**, which other SPARQL engines treat as ordinary comments.

## Supported hints

| Hint | Values | Meaning |
|------|--------|---------|
| `joinOrder` | `fixed`, `auto` | `fixed` joins the patterns of a group in the order in which they are written. `auto` (the default) lets the optimizer choose; use it to undo an inherited `fixed`. |

With `joinOrder fixed`, the order of the group's operands (triple patterns, nested groups, OPTIONALs, subqueries and so on) is kept. The inside of each operand is still optimized, according to its own hints.

## Hint triples

Write a triple whose subject is `hint:Group` (for the group it is written in) or `hint:Query` (for the whole query):

```sparql
PREFIX hint: <http://rdf4j.org/schema/query-hint#>
SELECT * WHERE {
  hint:Group hint:joinOrder "fixed" .
  ?person :name "Jane" .
  ?person :likes ?other .
}
```

The parser removes hint triples from the pattern, so they never match data. A hint triple may appear anywhere in its group. A hint triple in a CONSTRUCT or INSERT/DELETE template is ordinary data.

{{< warning >}}
Other SPARQL engines see a hint triple as an ordinary triple pattern. It matches no data there, so the group it is written in returns no results. Use `#pragma` comments for queries that may run on other engines.
{{< / warning >}}

## `#pragma` comments

Write `#pragma rdf4j.<hint> <value>` on a line of its own:

- directly after the opening brace of a group (including `OPTIONAL { … }` and `LATERAL { … }`), before anything else in the group, for that group;
- before the query form keyword (`SELECT`, `CONSTRUCT`, `ASK`, `DESCRIBE`), before or after the `PREFIX` and `BASE` declarations, for the whole query.

```sparql
#pragma rdf4j.joinOrder fixed
PREFIX : <http://example.org/>
SELECT * WHERE {
  ?person :name "Jane" .
  OPTIONAL { #pragma rdf4j.joinOrder auto
    ?person :knows ?friend .
    ?friend :name ?friendName .
  }
}
```

A `#pragma` comment anywhere else is an ordinary comment. Pragmas whose name does not start with `rdf4j.` belong to other engines and are ignored.

## Scope and precedence

A group hint applies to the group it is written in and to all groups nested in it, including OPTIONAL, UNION, MINUS, GRAPH, EXISTS and subqueries, unless a nested group declares its own value. A query hint applies to every group that has no group hint, in itself or in an enclosing group. So the innermost declaration wins: group, then enclosing groups, then query, then the optimizer's default.

`hint:Query` and query-level pragmas are only supported in queries. SPARQL Update requests may use group hints in their WHERE clauses.

## Validation

Hints in RDF4J's own namespace are checked when the query is parsed. The query is rejected with a `MalformedQueryException` if:

- the subject of a hint triple is not `hint:Group` or `hint:Query`;
- the hint name is unknown (for example `hint:joinorder` or `#pragma rdf4j.joinorder`);
- the value is not a supported value, is a variable, or is not a plain string literal;
- one group (or the query) declares two different values for the same hint, in either syntax;
- `hint:Query` is used in an update.

## Backend support

| Backend | `joinOrder` |
|---------|-------------|
| Memory store, Native store, other stores using the standard optimizer pipeline | supported |
| LMDB store | not verified yet: its main join optimizer honours the hint, but LMDB-specific optimizers may still reorder joins |
| SPARQL repository, HTTP repository | passed on in the query text; honoured if the remote server supports it |
| FedX federation | not supported yet: FedX uses its own join optimizer, which ignores the hint |
