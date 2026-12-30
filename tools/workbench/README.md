# RDF4J Workbench

The Workbench (`rdf4j-http-workbench`) is the browser UI for RDF4J Server. This module holds:

| Path | What it is |
| --- | --- |
| `src/main/java` | Servlets that render pages and proxy requests to RDF4J Server |
| `src/main/webapp/` | `WEB-INF` (deployment descriptors), images and favicons |
| `src/main/frontend/classic/*.ts` | TypeScript sources of the classic (lit-html) pages |
| `src/main/frontend/graph-explorer/` | The React graph explorer island (TypeScript/TSX), bundled by Vite |
| `src/main/frontend/static/scripts/` | Hand-written or vendored JavaScript only (see below), served as is |
| `src/main/frontend/static/styles/` | Plain CSS, served as is |
| `src/test/frontend/` | All Node front-end tests (`npm test`): `classic/`, `graph-explorer/`, and pure-Node layout `benchmarks/` |
| `package.json`, `tsconfig.classic.json`, `tsconfig.json`, `vite.config.mts` | The npm project that builds and tests both front ends |

All commands below run from the **repository root** unless stated otherwise.

## The one thing to know

**The front end is an npm project that Maven builds for you.** `mvn package` (also with `-Pquick`) runs
`frontend-maven-plugin`, which downloads a private Node into `target/node`, runs `npm ci` (only when `node_modules`
is missing) and `npm run build`, and writes the result to `target/frontend/`. The WAR plugin adds that directory as a
web resource, so the WAR, the Spring Boot runner (which unpacks the WAR) and the Docker images always carry freshly
compiled scripts. Nothing compiled is committed any more. Before that, in the `initialize` phase, Maven copies
`src/main/frontend/static/` and the classic `.ts` sources (to `scripts/ts/`, where the source maps look for them) into
`target/frontend/`, so the URL of every served file is its path below `static/`.

`npm run build` does two things, in this order:

1. `build:classic`: `tsc -p tsconfig.classic.json` compiles `src/main/frontend/classic/*.ts` to
   `target/frontend/scripts/*.js` (+ `.js.map`) with exactly the flags the old `compileTypescript.sh` used
   (`--noImplicitAny --sourcemap --sourceRoot /rdf4j-workbench/scripts/ts`, default target and no module system).
   The files share the global `workbench` namespace, reference each other with `/// <reference path="..." />`, and
   are loaded with plain `<script>` tags. `codemirror.d.ts`, `jquery.d.ts` and `yasqe.d.ts` produce no output.
2. `build:explorer`: `vite build` bundles `src/main/frontend/graph-explorer/main.tsx` to
   `target/frontend/scripts/graph-explorer/graph-explorer.mjs` (an ES module, plus hashed chunks and workers under
   `scripts/graph-explorer/`) and `target/frontend/styles/graph-explorer.css`.

Java-only loops can pass `-DskipFrontend=true`; the WAR then lacks the compiled scripts (it still has the static
scripts and styles), so do not use it for anything that serves the Workbench.

## Prerequisites

| Tool | Version | Needed for |
| --- | --- | --- |
| JDK | 25 or newer | Maven build, running the server |
| Maven | 3.9+ | Maven build |
| Node.js + npm | 22.12+ **only if you run npm yourself**; Maven downloads its own Node 22 | `npm run dev`, front-end tests, Playwright |
| Docker | any recent | Only for the Docker/Tomcat runtime |

TypeScript is pinned to `5.9.3` in both `tools/workbench/package.json` and `e2e/package.json`.

## Regenerate npm lockfiles

When dependency specifications change, regenerate each lockfile from its `package.json` in a fresh temporary
directory with no `node_modules` or existing lockfile. Use the Maven-managed Node `22.23.3` with npm `11.12.1` for
generation; npm `10.9.9` remains the configured clean-install/build runtime. Generating from a clean directory lets
npm record the full registry-declared platform-optional closure and `libc` constraints instead of tailoring the lock
to the host machine. Copy the generated lockfile back, then run `npm ci` in the project with the configured npm
`10.9.9` and confirm the lockfile hash is unchanged.

From the repository root, repeat this for `tools/workbench` and `e2e` as needed:

```bash
repo="$PWD"
project=tools/workbench # or e2e
scratch="$(mktemp -d)"
cp "$repo/$project/package.json" "$scratch/package.json"
(
  cd "$scratch"
  export PATH="$repo/tools/workbench/target/node:$PATH"
  test "$(node --version)" = v22.23.3
  generator_npm="$("$repo/tools/workbench/target/node/node" \
    "$repo/tools/workbench/target/node/node_modules/npm/bin/npx-cli.js" \
    --yes --package=npm@11.12.1 npm --version)"
  test "$generator_npm" = 11.12.1
  printf 'Lock generator npm: %s\n' "$generator_npm"
  "$repo/tools/workbench/target/node/node" \
    "$repo/tools/workbench/target/node/node_modules/npm/bin/npx-cli.js" \
    --yes --package=npm@11.12.1 npm install --package-lock-only --ignore-scripts --no-audit --no-fund \
    --registry=https://registry.npmjs.org
)
cp "$scratch/package-lock.json" "$repo/$project/package-lock.json"
lock_before="$(shasum -a 256 "$repo/$project/package-lock.json" | awk '{print $1}')"
(
  cd "$repo/$project"
  export PATH="$repo/tools/workbench/target/node:$PATH"
  "$repo/tools/workbench/target/node/node" \
    "$repo/tools/workbench/target/node/node_modules/npm/bin/npm-cli.js" ci
)
lock_after="$(shasum -a 256 "$repo/$project/package-lock.json" | awk '{print $1}')"
test "$lock_before" = "$lock_after"
printf 'npm ci left %s/package-lock.json unchanged (%s)\n' "$project" "$lock_after"
```

The lockfile follows the current package metadata: for example, Rolldown `1.0.1` declared a WASI binding, while
`1.2.14` declares an Android ARM EABI binding instead. Fresh generation removes only the old WASI fallback closure
that the upgraded package no longer declares; do not restore those stale entries by hand.

The repository convention is to use a workspace-local Maven repository (`-Dmaven.repo.local=.m2_repo`) and to run
Maven offline (`-o`). The first build on a fresh checkout must download dependencies, so drop `-o` once.

## Public deployment settings

Serve Workbench over HTTPS and configure the servlet container to issue secure, HttpOnly session cookies. Connection
credentials are held in the HTTP session after a POST; they are never stored in a Workbench cookie. Changing the
connection rotates the session ID. Query text is kept in the current browser tab's session storage for editing and
paging, scoped to that session, and is not stored in cookies. On the first request after an upgrade, Workbench expires
legacy query and credential cookies that the browser still sends.

The Add page accepts browser uploads and files placed in Workbench's approved import directory. By default, that is the
private `imports` directory under Workbench's application data directory (for example, below the directory selected by
`org.eclipse.rdf4j.appdata.basedir`). Workbench creates this directory with owner-only permissions on POSIX systems.
Set `-Dorg.eclipse.rdf4j.workbench.add-file-directory=/absolute/existing/directory` to approve a different directory;
it must already exist and be readable by Workbench. The Add page lists its direct, readable regular files, excluding
hidden and dot-prefixed files and symbolic links. A submitted filename cannot select a file outside that directory.
Keep the approved directory writable only by trusted administrators. Local file imports have a 32 MiB limit by default;
`-Dorg.eclipse.rdf4j.workbench.add-file-max-bytes=<bytes>` can set it from 1 byte up to 256 MiB.

URL imports are denied by default. Set `-Dorg.eclipse.rdf4j.workbench.add-url-allowed-origins=https://data.example.org`
to approve exact, comma-separated HTTP(S) origins. A source URL must match one of them; redirects are rejected. An
explicitly empty origins property disables URL imports. Set `-Dorg.eclipse.rdf4j.workbench.add-url-max-bytes=<bytes>`
to adjust the 32 MiB URL source limit (1 byte to 256 MiB). Each Java system property overrides the corresponding
`add-url-allowed-origins`, `add-url-max-bytes`, `add-file-directory`, or `add-file-max-bytes` servlet init parameter.
A blank or malformed entry in the origins list is ignored and logged; the other entries still apply.
Browser uploads may be up to 10 GiB a file: the servlet container spools every part to its temporary directory and the
parser reads it as a stream, so a multi-gigabyte `.nq` or `.nq.gz` upload needs disk space there, not heap. An upload over the limit is answered with HTTP 413 and the limit. Form fields other than the upload are
limited to 1 MiB each.

Under Advanced settings, the Add page can relax the checks on the data: accept invalid IRIs, accept invalid RDF/XML
names and attributes, and skip invalid N-Triples and N-Quads lines. It can also keep the blank node IDs in the data
instead of making new ones; such a blank node is the same node as one with that ID already in the repository. All are
off at first. RDF4J Server parses the data, so it has to support them (protocol version 13, RDF4J 6.2.0); an upload that
uses one is refused before any data is sent to an older server.

Graph requests are capped at 5,000 result rows and 60 seconds by default, including when callers omit or disable
their own limits. The `graph-max-result-rows`, `graph-max-query-timeout`, and `graph-max-query-length` servlet init
parameters configure these ceilings; the query length defaults to 150,000 characters and cannot exceed one million.
Text pasted into "Add to graph" on the Graph page is read as RDF by the same servlet (`POST …/graph?parse=document`);
`graph-max-document-length` caps it (1,000,000 characters by default, at most 16 million), and it answers at most the
row ceiling of statements. Nothing is fetched while reading it except the well-known JSON-LD contexts on Rio's
whitelist (`org.eclipse.rdf4j.rio.jsonld_whitelist`, `org.eclipse.rdf4j.rio.jsonld_secure_mode`).
JSONP is disabled by the default `org.eclipse.rdf4j.workbench.jsonp.enabled=false` application property.
Keep it disabled on public deployments: enabling JSONP lets another origin load Workbench responses as scripts.

Private saved queries created before session-backed ownership used a browser-claimed username. Workbench cannot verify
which password owned them, so they stay with that plain user name: anyone who connects with that user name, whatever
the password, can read, change and delete them. An operator should review and re-save any legacy private queries under
the intended account before public release.

## Build everything from a clean checkout

### 1. Build the front end (optional: Maven does it in step 3)

```bash
cd tools/workbench && npm ci && npm run build && cd ../..
```

`npm ci` installs the pinned dependencies into `tools/workbench/node_modules` (ignored by git). Other scripts:

- `npm run dev`: Vite dev server on `http://localhost:5173/dev/index.html?repository=<id>` that mounts the graph
  explorer standalone and proxies `/rdf4j-workbench` and `/rdf4j-server` to a server-boot running on port 8080.
- `npm run typecheck`: type-checks the explorer sources without emitting.
- `npm test`: all Node unit tests under `src/test/frontend/` (`npm run test:classic` and `npm run test:explorer` run
  one half each; see [Front-end unit tests](#front-end-unit-tests-node-no-server)).

Files in `src/main/frontend/static/scripts/` are hand-written or vendored, so edit them directly (or not at all, for
vendored code):

- `workbench-theme.js`, `workbench-lit-html.mjs`, `cookies.html` (hand-written)
- `yasqe*`, `diff.min.js`, `svg-pan-zoom.min.js`, and the versioned `vendor/` directories
  (vendored third-party libraries; exact releases and compatibility holds are listed in
  [FRONTEND_DEPENDENCIES.md](FRONTEND_DEPENDENCIES.md))

### 2. Build and install with Maven

Build the whole repository without tests (about 30 seconds on a warm machine; the first run on a fresh checkout must
be online so Maven can fetch `frontend-maven-plugin` and the Node tarball, which are then cached in `.m2_repo`):

```bash
mvn -B -ntp -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install
```

Or only the Workbench and the modules it depends on:

```bash
mvn -B -ntp -T 1C -o -Dmaven.repo.local=.m2_repo -pl tools/workbench -am -Pquick install
```

The `quick` profile skips tests, formatting, import sorting, japicmp and the enforcer. Outputs in
`tools/workbench/target/`:

- `frontend/`: the compiled front end (`scripts/*.js`, `scripts/graph-explorer/`, `styles/graph-explorer.css`).
- `rdf4j-workbench.war`: the deployable web application, including `target/frontend`.
- `rdf4j-workbench-classes.jar`: the servlet classes, installed as the
  `rdf4j-http-workbench-<version>-classes.jar` artifact. The Spring Boot runner depends on it and on the WAR.
- `node/`: the Node runtime Maven downloaded (tarball cached in `.m2_repo/com/github/eirslett/`), npm's cache is
  `.m2_repo/npm-cache`.

Always install before running tests in this or any downstream module. Test runs resolve sibling modules from
`.m2_repo`, so they only see changes that have been installed there.

### 3. Format before committing

```bash
mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources
```

The `formatting` profile (active on JDK 25+) runs Spotless on Java and XML files during `process-resources`.
It does not touch TypeScript, JavaScript or CSS. Also check copyright headers on new files:

```bash
cd scripts && ./checkCopyrightPresent.sh && cd ..
```

## The graph explorer (React island)

The Graph page (`/repositories/<id>/graph`) is a React application under `src/main/frontend/graph-explorer/`,
mounted into the lit-html outlet by `main.tsx` (`window.workbench.graphExplorer.mount(outlet, ctx)`, registered in
`classic/workbenchRoutes.ts`). It talks only to the Workbench: `transport.ts` posts one SPARQL query per request
to `GraphServlet` (`/repositories/<id>/graph`) and receives SPARQL Results JSON (`CONSTRUCT` and `DESCRIBE` results
arrive as `?source ?predicate ?target` rows), so the Workbench session carries the server credentials and the
deployment policy (`query-execution`, `menu.item.graph.visible`) applies. If evaluation times out before the response
is committed, this graph endpoint returns HTTP 504 with `X-Workbench-Error: query-timeout`, not HTTP 408 (which
browsers may retry as an incomplete request). A 504 without the marker can come from a gateway.

- `npm run dev` in `tools/workbench` serves `src/main/frontend/dev/index.html?repository=<id>` against a server-boot on
  port 8080 (`/rdf4j-workbench` and `/rdf4j-server` are proxied), with hot reload of the island.
- `npm run test:explorer` runs the explorer's unit tests (`src/test/frontend/graph-explorer/`), including
  `css-inventory.test.mjs` (every rule scoped under `.graph-explorer`, tokens aliased to the Workbench's) and
  `query-fixtures-current.test.mjs` (the generated SPARQL under `src/test/resources/graph-explorer-queries` is what the
  generators produce; refresh it with `npm run fixtures:queries`). `GraphExplorerQueryTest` runs those queries on a
  MemoryStore from Maven.
- Find searches loaded nodes while typing. The separate **Search entire repository** action looks the text up as a
  label: `entitySearchQuery` asks for the label as a term (as typed, plain and in each label language), so the
  repository answers from its index and only an exact label matches, capitals included. It never filters labels.
  Enter starts the same lookup when no loaded node matches, whatever the repository's size: the lookup reads only the
  statements that have the label, so Find neither asks for a statement count nor warns about large repositories.
  Exact absolute IRIs (and repository blank-node references) are loaded as that resource instead.
- `graph-canvas-scope.ts` decides what the Graph view draws: resources and the links between them, while literal
  values and `rdf:type` links stay in the data (details card, tables, cards, timeline, map) unless “Values” is pressed.
  The 300- and 50,000-node stress tests in the Tools menu exist only under `npm run dev`.
- What the browser keeps per repository (query tabs, the page left, the stored graph, label profile choices, the
  SPARQL Update draft) is managed by `classic/workbenchWorkspace.ts`. A repository that is deleted or gone from the
  repository list is not erased but set aside under an archive id (`retireRepository`, kept 30 days), and
  `copyRepositoryState` with `copyStoredGraphs` copies state from a repository or an archive to another repository.
  The router (`workbenchRouter.ts`, `offerState` and `copyState`) shows the bar that offers the copy when a repository
  is opened for the first time, and for "Copy state from…" in the repository switcher. Before state is replaced it
  dispatches `rdf4j-workbench-state-replacing` on the window, and an open Graph page then stops saving
  (`use-stored-workspace.ts`), so that it does not write its graph over the copy.
- The graph is kept in IndexedDB per repository (`use-stored-workspace.ts`, `workspace-storage.ts`): restored when the
  page mounts, saved at most every 800 ms while it changes (not while it moves; less often for large graphs), on hide
  and on unmount. The page starts empty. `workspace-format.ts` is the compact stored form (format 2: tables for nodes,
  predicates, types and batches, an edge as four numbers; 11.5 MB for 50,000 nodes and 200,000 edges), which
  `workspace.ts` validates like the plain form; a record that cannot be read is kept aside under
  `<scope>:unreadable`.
- Every "Add to graph" on the other pages adds through `graphAdditions.addAndTell`, which queues the addition and
  shows a notice (`workbench.toast`) saying what was added, how many additions are waiting, and a "Go to graph" link.
- "Add to graph" on the other pages goes through a `localStorage` queue
  (`rdf4j-workbench-graph-additions:<basePath>|<repositoryId>`): `classic/graphAdditions.ts` writes it,
  `graph-additions.ts` takes it when the Graph page mounts and on `storage` events from other tabs.
- "Add to graph" on the Graph page itself (`add-dialog.tsx`; the toolbar's Add button, the `A` key, a paste outside a
  text field, or a dropped file) is one text field for anything. It opens as one line with Add beside it, for one
  resource or label. It opens up (a larger field, the file chooser, Cancel) when the text is more than that
  (`needsRoom` in `add-input.ts`: a second line, several resources, RDF or a query), and stays so until it is closed.
  Enter starts a new line, which is how the keyboard opens it up, and never adds (`enterKeyAction`): Add does, and
  Ctrl/⌘+Enter (what is typed is read once the page has its prefixes, `prefixesReady`, so a name added at once is not
  taken for a label). A click beside the dialog closes it and keeps the text. While one name or label is in the field the
  dialog helps with it: `add-suggestions.ts` completes it from the defined prefixes and earlier additions (kept per
  repository in `localStorage`, `rdf4j-workbench-graph-add-history:<scope>`; arrow keys and Enter pick, nothing is
  queried; what is in the graph already is not suggested, Find searches that), and `add-preview.ts` says what the repository has for it once the text has
  rested 300 ms: the first statements about a resource (`resourcePreviewQuery`, LIMIT 51) or the resources with
  exactly the label (`labelMatchQuery`, LIMIT 6). Both are index lookups that `GraphExplorerQueryTest` holds to the
  same plan rule as the label search. A label nothing has offers the same words in other capitals
  (`labelCaseVariants`); each is looked up only when it is picked. The pin in the heading keeps the dialog open
  after adding. Text that cannot be read as RDF selects the line the reader stopped at (`errorLine`, `lineRange`).
  `add-input.ts` says what the text is: resources (an
  IRI, a prefixed name, a list of them in any wrapping) are added with their links, a SELECT, CONSTRUCT or DESCRIBE
  query is run, statements are a document, and anything else is looked up as an exact label (`entitySearchQuery`). A
  document is
  read by `GraphServlet` (`GraphDocumentReader`: Rio tries the syntaxes its first characters allow, with the
  repository's, the configured and the fallback namespaces as undeclared prefixes), so every RDF syntax Rio parses
  works. Before its statements are drawn the repository is asked which of them it has (`add-document.ts`,
  `statementCheckQuery`: a `VALUES` lookup of whole statements, a hundred per query, held to the no-filter plan rule
  by `GraphExplorerQueryTest`; a statement with a blank node of the text cannot be looked up and counts as missing).
  Before that, the text's blank nodes are looked for in the repository by their IDs (`blank-matches.ts`:
  `indexBlankNodes`, then `findNamesakes` with `presenceQuery`, a thousand IDs to a query, each an `EXISTS` on a row
  that names its node; `GraphExplorerQueryTest` checks that plan too). Only where some ID is shared does the dialog
  ask, before anything is added (`blank-node-matches.tsx`): a table with a pair to a row, the text's node and the
  repository's node of that ID, every pair ticked, with Apply and Skip. The rows in view are the only ones asked
  about (`pageDetails`: `glimpseQuery` for what the repository's nodes are, `checkStatements` for how many of the
  text's statements about a node the repository has), fifty at a time, and a row that is pointed at shows both nodes
  statement by statement (`compareNode`). The ticks are kept as "all but these" (`MatchChoice`), so a million pairs
  cost what three do. Apply rewrites the ticked nodes as fixed references (`referTo`), and from there on the text is
  handled as if it had written `<_:id>`; a statement about such a node is never uploaded (`toNQuads` refuses it,
  since the Add RDF servlet gives every blank node a new ID).
  The ones it has are drawn as stated, like a queued statement. Where some are missing the dialog then says what
  it added and asks about the rest (`add-document-choices.tsx`): the statements are in view (up to ten listed, more
  counted by property, `summarizeRest`), and two switches say where they go: shown on the graph, and, only together
  with that, uploaded to the repository. With neither ticked they are left out. The upload asks a second time and
  then posts the statements the repository lacks (`rowsToUpload`; what it has is not written again, into another
  graph than the one it is in), as N-Quads with the graphs the text names, to the Add RDF servlet
  (`uploadRdf` in `transport.ts`); the explorer has no other way to write. Where one graph is explored, a statement
  the text puts in no graph goes to that graph, the one that was asked about. A value's language tag is asked about
  in the ways data writes one (as the text has it, in lower case and in BCP 47's case) and uploaded as the text has
  it. The upload is offered when the Graph servlet's
  page data says `can-add` (a writable repository whose Add RDF page the policy allows) and the text was read
  whole; a read-only repository (`writeable`) and a text that was cut say so beside the switch.
  A deployment switches showing off and uploading on in `workbench.properties`
  (`graph.feature.show-missing-statements.enabled`, on unless `false`;
  `graph.feature.upload-missing-statements.enabled`, off unless `true`, because it writes to the repository and has
  the limits the documentation lists under "Before you switch the upload on"; `WorkbenchPolicy.isGraphFeatureEnabled`).
  The Graph servlet's page data carries both switches to the mount
  (`data-show-missing-statements`, `data-upload-missing-statements`; `missingStatementSwitches` in `add-document.ts`
  reads them, and takes the upload to be off where the page does not say), and `can-add` is false where the upload
  is off.
  Without showing, the question has one switch, which uploads and shows. With neither there is nothing to ask
  (`canAnswer`): what the repository has is added and the line under the graph says what was left out
  (`describeLeftOut`).
  Statements that are shown without being uploaded are a load batch marked `local` (`local-statements.ts`). Both
  renderers draw them dashed in the warning colour, and a node that only they hold likewise; a saved graph keeps the
  mark. The line under the graph offers to remove them again, and so does the load's entry in Load history. A later
  load from the repository that brings such a statement takes it over (`mergeTriples`, `adopt`): it is drawn as the
  repository's from then on.
- Label rules (`label-rules.ts`) name resources that one label predicate does not: a rule is for one class (or every
  resource) and is a format (`{foaf:givenName} {foaf:familyName}[ ({ex:born})]`: parts without a value drop out, a
  bracketed part needs all of its values) or a query (a SPARQL pattern that binds `?label` for `?resource`).
  `RdfExplorer.resolveRules` reads what the rules need for the nodes whose classes are known. The parts of a format
  come from `labelPartsQuery`, which starts from `VALUES ?resource`. A rule's own pattern is asked for each IRI on its
  own with `?resource` bound to it (`boundLabelRuleQuery`; `GraphServlet` evaluates the query once per `$resource`
  value of the request, at most a hundred of them, which share the time one query gets), so that a subquery that
  aggregates starts from the resource as well; blank nodes, which a
  binding cannot carry by their references, are named in the query (`labelRuleQuery`). `GraphExplorerQueryTest` holds
  all three to starting from their resources. The first rule that yields a label wins over the usual label. A rule
  one of whose requests failed says so in the panel; where the failure may pass (a timeout, a dropped connection) its
  nodes are asked about again a few times, and where the repository refused the pattern they are not. The user's rules are kept in
  `localStorage` for the Workbench, server and user they were written for (`userScope` in `repository-identity.ts`),
  and apply to every repository of that server (`label-profiles.ts`, edited in `label-rules-panel.tsx`): a query rule
  is asked with the credentials of whoever is signed in, so one user's rules are not another's. The panel's form adds a
  rule or changes one (`label-rule-form.ts`: a rule is read into the form as it was written and saved in its place),
  and suggests what can be typed (`rule-suggestions.ts`, `suggest-input.tsx`): classes (`classesQuery`, a bounded
  read of the repository's `rdf:type` statements, asked for once and kept, with the classes of the resources on the
  graph) and the predicates of a class's instances (`classPredicatesQuery`, a
  bounded read, once per class). A deployment provides
  rules as label profiles in `workbench.properties` (`graph.label-profiles`, `WorkbenchLabelProfiles.java`, served
  at `/label-profiles`): on for the repositories it names (ids, or patterns such as `sales-*`, matched by
  `profileIsOn`), and switched per repository in the same panel. The Spring
  Boot runner registers that servlet itself (`Rdf4jServerWorkbenchApplication`), as it does every servlet of `web.xml`.
- `link-counts.ts` and `linkCountQuery` give the "+N" badges (links in the repository minus loaded ones); Expand
  passes the loaded statements to `expandQuery`, which leaves them out with `MINUS { VALUES … }`.
- `edge-hit.ts` picks the edge under a click or the mouse from the curves (no invisible hit paths);
  `statement-details.ts` builds the statement card's queries (predicate, RDF 1.2 reifiers, `rdf:Statement`
  reifications, references to the triple term); `statement-links.ts` keeps the RDF 1.2 links from a reifier or
  referrer to a statement (drawn as dashed connectors to the edge's middle). `graph-export.ts` writes Turtle, SVG and
  PNG; `graph-literals.ts` finds places for the Map view and dates for the Timeline; `blank-labels.ts` names blank
  nodes.
- Scale: the page is measured on 50,000 nodes and 200,000 edges (load ~5 s, 60 fps pan and zoom, no interaction
  blocking more than 0.7 s). From 500 drawn nodes `large-graph-canvas.tsx` draws with WebGL (`graph-indexed-gl.ts`);
  above 1,500 nodes the worker uses `graph-layout-multilevel.ts`, which lays out neighbourhoods of at most 256 nodes
  and only their strongest links (`strongestLinks`). The Triples view pages by 500 rows and the Filters panel lists
  12 values at a time. The servlet's optional `row-limit` parameter caps the rows of one query (queued "Add to graph"
  queries use 5,000).
- `graph-facets.ts` is the filter model: AND across filters; within a filter OR, or AND for a type or property filter
  switched to "All values" (`FacetMode`, `facetCombinable`). The counts of an OR filter are taken over the nodes that
  match the other filters (so its choices say what they would select), those of an AND filter over the matches (so
  they narrow as values are picked); ranges for numbers and dates.
- `src/main/frontend/graph-explorer/STYLE-MAP.md` records how the explorer's stylesheet maps onto the Workbench design
  system; `node scripts/css-inventory.mjs --print` lists the current class inventory.
- The Playwright specs `workbench-graph-explorer*.spec.js` in `e2e/tests` cover navigation, mount/unmount, the Query
  page hand-over and the light/dark appearance (`…-visual`), gestures (`…-interaction`), filters (`…-filters`), the
  stored graph, "Add to graph" from other pages, Find and the downloads (`…-store`), "+N" paging (`…-paging`), the Map (`…-map`),
  statement cards (`…-statements`) and features used together (`…-combinations`: reloads, other tabs, undo, RDF 1.2
  data, selection-scoped views, dragging without lag). `workbench-graph-add.spec.js` covers the Graph page's own
  "Add to graph" against a real repository, `workbench-graph-blank-matching.spec.js` the question about blank nodes
  whose IDs the repository has, and `workbench-graph-label-rules.spec.js` label rules and profiles.

## Run the Workbench

All three options serve RDF4J Server at `http://localhost:8080/rdf4j-server/` and the Workbench at
`http://localhost:8080/rdf4j-workbench/`.

### Spring Boot runner (fastest, used by the e2e tests)

`tools/server-boot` embeds Tomcat and runs both the server and the Workbench in one JVM. After step 3:

```bash
mvn -o -Dmaven.repo.local=.m2_repo -pl tools/server-boot spring-boot:run \
  -Dspring-boot.run.jvmArguments="-Dorg.eclipse.rdf4j.appdata.basedir=/tmp/rdf4j-data"
```

Or run the packaged jar directly, which also lets you pick a port:

```bash
java -Dorg.eclipse.rdf4j.appdata.basedir=/tmp/rdf4j-data \
  -jar tools/server-boot/target/rdf4j-server-boot-*.jar --server.port=8080
```

How server-boot picks up front-end changes: its build unpacks `rdf4j-workbench.war` (from `.m2_repo`) into the jar
as classpath resources (`rdf4j/workbench-webapp`). At startup it extracts them to
`${java.io.tmpdir}/rdf4j-server-webapp*/rdf4j-workbench/` and serves them from there. So after changing TypeScript,
TSX or CSS, either:

- rebuild and restart: `mvn -B -ntp -T 1C -o -Dmaven.repo.local=.m2_repo -pl tools/server-boot -am -Pquick install`, or
- for quick iteration, run `npm run build` in `tools/workbench` and copy the changed files from `target/frontend/`
  (or `src/main/frontend/static/`) into that extracted directory of the running server and reload the page. When
  copying whole directories, copy `target/frontend/` first and `src/main/frontend/static/` second: `target/frontend/`
  holds the static files as of the last Maven build, so the other order puts old CSS back. The server sends scripts
  and styles with `Cache-Control: max-age=600`, so reload without the browser cache, or
- for the graph explorer only, use `npm run dev` against the running server-boot.

### Jetty Maven plugin

The Workbench POM configures `jetty-ee11-maven-plugin` to run the Workbench from `src/main/webapp` plus
`target/frontend` together with `tools/server/target/rdf4j-server.war`. Step 2 must have built that WAR first.

```bash
mvn -o -Dmaven.repo.local=.m2_repo -pl tools/workbench jetty:run
```

### Docker (Tomcat 11 or Jetty 12)

`docker/build.sh` runs `mvn install -Pquick`, builds the distribution zip with `-Passembly`, and builds the image
from the WARs inside it:

```bash
cd docker && APP_SERVER=tomcat ./build.sh && APP_SERVER=tomcat docker compose up -d && cd ..
```

Use `APP_SERVER=jetty` for the Jetty image. Stop it with `cd docker && docker compose down -v`.

### Any servlet container

Deploy `tools/workbench/target/rdf4j-workbench.war` and `tools/server/target/rdf4j-server.war` to a Jakarta
Servlet 6.1 container (Tomcat 11, Jetty 12 ee11). The full distribution zip, which contains both WARs, comes from
`mvn -o -Dmaven.repo.local=.m2_repo -Passembly package -DskipTests` and ends up in `assembly/target/`.

## Test

Blank nodes in query results and Explore use `<_:id>` references. You can copy a reference into a SPARQL query or
update, the Explore resource field, or a resource/graph field in Remove, Add and Clear to reuse that exact node in
the same repository. Explore's **Copy resource** keeps the brackets and any Unicode escapes needed for the ID;
**Query this resource** opens a query using the reference. Nested triple terms retain these references too.
An ordinary SPARQL `_:label` still has SPARQL's existential or fresh-allocation meaning. References are scoped to
the repository and its stored blank node IDs. RDF downloads and the N-Quads view continue to use RDF serialization
syntax, which can assign different blank node labels.
Blank node aliases returned by `SERVICE` or federation are not reusable handles into their source repository;
ordinary result transport does not carry the provenance needed to establish that identity.

Focused coverage for this feature is in `ValueDecoderBlankNodeReferenceTest`,
`ExploreServletPageDataTest#fixedBlankNodeResourcesKeepTheirExactIdentityInRowsAndMetadata`,
`src/test/frontend/classic/workbench-blank-node-references.test.js` and
`e2e/tests/workbench-blank-node-references.spec.js`.

### Java unit tests

After step 2, either use the repository's runner:

```bash
python3 .codex/skills/mvnf/scripts/mvnf.py tools/workbench
python3 .codex/skills/mvnf/scripts/mvnf.py QueryServletTest
python3 .codex/skills/mvnf/scripts/mvnf.py QueryServletTest#someMethod
```

or plain Maven:

```bash
mvn -o -Dmaven.repo.local=.m2_repo -pl tools/workbench verify
```

Never combine `-am` with a test run, and do not use `-q` when running tests. Reports land in
`tools/workbench/target/surefire-reports/`. These tests do not need Node.

### Front-end unit tests (Node, no server)

```bash
cd tools/workbench && npm test && cd ../..
```

`npm test` runs both halves; each also has its own script:

- `npm run test:classic` runs `node --test "src/test/frontend/classic/*.test.js"`, the tests of the classic pages.
  Most load the compiled `scripts/*.js` files into a fake browser harness. They read them from
  `tools/workbench/target/frontend/scripts` (override with `WORKBENCH_SCRIPT_DIR`), so run `npm run build` (or a Maven
  build) first, or they fail with a message naming that command; hand-written files such as `workbench-theme.js` come
  from `src/main/frontend/static/scripts`. Tests name a script by its served path (`scripts/template.js`) and
  `workbench-scripts.js` resolves it. A few tests compile individual `.ts` files to a temporary directory with the
  `tsc` from `node_modules/.bin`, which `npm run` puts on `PATH`.
- `npm run test:explorer` runs the graph explorer tests, `src/test/frontend/**/*.test.mjs`.

Coverage of every script compiled from `src/main/frontend/classic` (Node 22+):

```bash
cd tools/workbench && npm run test:classic:coverage && cd ../..
```

It runs the classic unit tests and prints a per-script coverage table. It fails when the total falls below floors set a
little under what the suite reaches today (55 % lines, 70 % branches, 60 % functions; override with
`WORKBENCH_COVERAGE_LINES`, `WORKBENCH_COVERAGE_BRANCHES` and `WORKBENCH_COVERAGE_FUNCTIONS`). It is not a 100 % gate:
only scripts that a test loads under their file path are counted, so scripts that tests evaluate under a relative name
(`workbenchViews.js`, `workbenchApp.js`, `queryStream.js`) show less coverage than the tests give them.

### Playwright end-to-end tests

`e2e/run.sh` builds RDF4J, starts it, waits for both endpoints, installs Playwright browsers and runs the suite:

```bash
cd e2e && ./run.sh spring-boot && cd ..
```

```bash
cd e2e && ./run.sh docker-tomcat && cd ..
```

Useful environment variables:

- `E2E_BROWSER=chromium` (or `firefox`, `webkit`): install and run only one browser. CI runs each in its own job.
- `E2E_SKIP_PLAYWRIGHT_INSTALL=true`: skip `npx playwright install --with-deps`.
- `E2E_DATA_DIR=/path`: app data directory for the Spring Boot runtime (default: a fresh temp directory).

`run.sh` calls plain `mvn install -Pquick`, so it uses your default `~/.m2` repository rather than `.m2_repo`.

To run specs against a server you already started, skip `run.sh`:

```bash
cd e2e && RDF4J_SERVER_BASE_URL=http://127.0.0.1:8080/rdf4j-server RDF4J_WORKBENCH_BASE_URL=http://127.0.0.1:8080/rdf4j-workbench npx playwright test --project=chromium tests/workbench-navigation.spec.js && cd ..
```

Both URLs default to `127.0.0.1:8080`. On Linux, `run.sh` sets `FONTCONFIG_FILE=e2e/fontconfig/fonts.conf` so
layout-sensitive specs see the same font metrics as CI; set it yourself when running Playwright directly.
Start that server with the system properties `run.sh` passes, or `workbench-connection-recovery.spec.js` and the
Add-from-URL tests fail: `-Dorg.eclipse.rdf4j.workbench.accepted-server-prefixes="/rdf4j-server http://127.0.0.1:"`
and `-Dorg.eclipse.rdf4j.workbench.add-url-allowed-origins=http://127.0.0.1:8080,http://127.0.0.1:9`.
Run one Playwright process at a time: every run empties the shared `e2e/test-results` directory.
Use `npx playwright test --ui` for the interactive runner. Reports go to `e2e/playwright-report/`.

## What CI runs

`.github/workflows/pr-verify.yml` covers this module with:

- `formatting-and-quick-compile`: `mvn -Pformatting spotless:check` and a quick compile.
- `build`: `install -Pquick`, then all Java unit tests.
- `frontend-unit-tests`: `npm ci && npm run build` and `npm run test:classic` in `tools/workbench`, then `npm ci` and
  `npm run test:unit` in `e2e/` (a unit test of a Playwright helper), on Node 22.
- `e2e`: `e2e/run.sh` for {Spring Boot, Docker Tomcat} × {chromium, firefox, webkit} on Ubuntu with Node 22.
- `copyright-check`: `scripts/checkCopyrightPresent.sh`.

Every Maven job compiles the front end as part of `install -Pquick`.

## Checklist for a front-end change

1. Edit files under `src/main/frontend/` (classic TypeScript, the explorer, the CSS or the hand-written JS).
2. Run `npm run build` in `tools/workbench` (or a Maven build) and fix any compiler errors.
3. Run `npm test` in `tools/workbench`.
4. Rebuild server-boot (or copy the files into the running server) and check the page in a browser.
5. Run the relevant Playwright specs.
6. Commit the sources only; never commit `target/` or `node_modules/`.
