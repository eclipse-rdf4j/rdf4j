---
title: "RDF4J Server and Workbench"
toc: true
weight: 2
autonumbering: true
---

In this chapter, we explain how you can install RDF4J Server (the actual database server and SPARQL endpoint service) and RDF4J Workbench (a web-based client UI for managing databases and executing queries).
<!--more-->

## Required software

RDF4J Server and RDF4J Workbench require a Java runtime and a compatible Java Servlet Container. The required versions depend on the RDF4J version you are deploying:

| RDF4J Version | Java Version | Jakarta EE / Javax   | Apache Tomcat | Jetty       |
|---------------|--------------|----------------------|---------------|-------------|
| 6.x           | Java 25      | Jakarta EE (> EE 10) | Tomcat 11+    | Jetty 12.1+ |
| 5.x           | Java 11      | Javax (Java EE)      | Tomcat 9      | Jetty 9     |

We recommend using a recent, stable version of [Apache Tomcat](https://tomcat.apache.org/) (version 11.0) or [Jetty](https://jetty.org) (version 12.1)

## Running with Docker

The quickest way to get RDF4J Server and Workbench running locally is to use the Docker environment included in the `docker/` directory of the source distribution. It builds the project, packages it into a Docker image, and starts it via Docker Compose.

All commands below are run from that directory:

```sh
cd docker
```

### Quick start

```sh
./run.sh
```

This script builds the Maven project, assembles the SDK, builds the Docker image, and starts the container. Once ready it prints:

```
Workbench is available at http://localhost:8080/rdf4j-workbench
```

### Choosing the application server

By default Apache Tomcat is used. To use Jetty instead, set `APP_SERVER` before running:

```sh
APP_SERVER=jetty ./run.sh
```

### Access

| Application     | URL                                   |
|-----------------|---------------------------------------|
| RDF4J Server    | http://localhost:8080/rdf4j-server    |
| RDF4J Workbench | http://localhost:8080/rdf4j-workbench |

### Useful Docker Compose commands

Follow logs in real time:

```sh
docker compose logs -f
```

Stop the container (data volumes are preserved):

```sh
docker compose stop
```

### Stopping and cleaning up

To stop the container and remove the image and all volumes:

```sh
./shutdown.sh
```

## Deploying Server and Workbench

RDF4J Server is a database management application: it provides HTTP access to RDF4J repositories, exposing them as SPARQL endpoints. RDF4J Server is meant to be accessed by other applications. Apart from some functionality to view the server’s log messages, it doesn’t provide any user oriented functionality. Instead, the user oriented functionality is part of RDF4J Workbench. The Workbench provides a web interface for querying, updating and exploring the repositories of an RDF4J Server.

If you have not done so already, you will first need to [download the RDF4J SDK](/download). Both RDF4J Server and RDF4J Workbench can be found in the `war` directory of the SDK. The war-files in this directory need to be deployed in a Java Servlet Container. The deployment process is container-specific, please consult the documentation for your container on how to deploy a web application. For Apache Tomcat, we recommend using the [Tomcat Manager](https://tomcat.apache.org/tomcat-9.0-doc/manager-howto.html) to make deployment easier.
For Jetty, it's just a matter of copying the war-files to `$JETTY_BASE\webapps`

After you have deployed the RDF4J Workbench webapp, you should be able to access it, by default, at path `http://localhost:8080/rdf4j-workbench`. You can point your browser at this location to verify that the deployment succeeded.

### Compressed RDF input

RDF4J Server RDF upload endpoints and Workbench's **Add** upload accept RDF input compressed with gzip, zlib/deflate, BZip2, XZ, LZMA, framed LZ4, framed Snappy (`.sz` or `.snappy`), Unix compress (`.Z`), Brotli, or Zstandard. Compression is detected from a reliable stream signature when one exists and otherwise from the file-name suffix. The supplied Server and Workbench applications include the optional archive decoder libraries; using `RDFLoader` in an embedded application does not add those libraries as transitive runtime dependencies.

ZIP and TAR archives are traversed recursively. This includes conventional compressed TAR names such as `.tar.gz`, `.tar.bz2`, `.tar.xz`, `.tar.lz4`, and `.tar.zst`. Directories and special TAR entries are ignored. Regular members whose names identify an RDF format are parsed independently; unknown terminal members are skipped during automatic format detection, and an archive with no recognized RDF member is rejected. When an explicit RDF format is supplied, it is also used as the fallback for unnamed or otherwise unknown regular members.

These formats are automatic RDF input decoding, not additional HTTP content codings. The accepted `Content-Encoding` values and response compression negotiation are unchanged.

Decoder allocation is limited to 64 MiB by default. Set the Java system property `org.eclipse.rdf4j.rio.compression.maxDecoderMemoryKiB` to a positive KiB value to change that limit. The aggregate ZIP-and-TAR entry limit is 50,000 and can be configured with `org.eclipse.rdf4j.rio.loader.max_archive_entries`; the existing ZIP-specific limit remains in force as well.

### Configuring RDF4J Workbench for UTF-8 Support

#### UTF-8 in the Request URI (GET)

There is a [known issue](https://github.com/eclipse/rdf4j/issues/391) affecting the proper exploring of resources that use an extended character set. Workbench client-side code generates URI’s assuming an ISO-8859-1 character encoding, and often Tomcat comes pre-configured to expect UTF-8 encoded URI’s. It will be necessary to change the HTTP Connector configuration, or to add a separate HTTP Connector that uses ISO-8859-1. For details, see the [Tomcat 8.5](https://tomcat.apache.org/tomcat-8.5-doc/config/http.html) or [Tomcat 9](https://tomcat.apache.org/tomcat-9.0-doc/config/http.html) documentation.

#### UTF-8 in the Request Body (POST)

To resolve issues where the request body is not getting properly interpreted as UTF-8, it is necessary to configure Tomcat to use its built-in SetCharacterEncodingFilter. More details are available at the [Tomcat wiki](https://cwiki.apache.org/confluence/display/TOMCAT/Character+Encoding#CharacterEncoding-Q3). Un-commenting the <filter> and <filter-mapping> elements for setCharacterEncodingFilter in `$CATALINA_BASE/conf/web.xml`, and restarting the server, should be the only necessary steps.

### Application directory configuration

The RDF4J Server and Workbench store configuration files and repository data in a single directory (with subdirectories). On Windows machines, this directory is `%APPDATA%\RDF4J\` by default, where `%APPDATA%` is the application data directory of the user that runs the application. For example, in case the application runs under the ‘LocalService’ user account on Windows XP, the directory is `C:\Documents and Settings\LocalService\Application Data\RDF4J\`. On Linux/UNIX, the default location is `$HOME/.RDF4J/`, for example `/home/tomcat/.rdf4j/`. We will refer to this data directory as `[RDF4J_DATA]` in the rest of this manual.

The location of this data directory can be reconfigured using the Java system property `org.eclipse.rdf4j.appdata.basedir`. When you are using Tomcat as the servlet container then you can set this property using the `JAVA_OPTS` parameter, for example:

    set JAVA_OPTS=-Dorg.eclipse.rdf4j.appdata.basedir=\path\to\other\dir\ (on Windows)
    export JAVA_OPTS='-Dorg.eclipse.rdf4j.appdata.basedir=/path/to/other/dir/' (on Linux/UNIX)


One easy way to find out what the directory is in a running instance of the RDF4J Server, is to go to http://localhost:8080/rdf4j-server/home/overview.view in your browser and click on ‘System’ in the navigation menu on the left. The data directory will be listed as one of the configuration settings of the current server.

#### Tomcat as a Windows service

If you are using Apache Tomcat as a Windows Service you should use the Windows Services configuration tool to set this property. Other users can either edit the Tomcat startup script or set the property some other way.

#### Tomcat as a systemd service

On Linux systems, systemd may impose additional restrictions on the location of the data directory. If the server seems to have started successfully, but the `[RDF4J-DATA]` directory remains empty - i.e. no `server` nor `workbench` subdirectories are being created - the tomcat service configuration needs to be adapted.

For example: Tomcat 9 on Debian with `/var/rdf4j/` as the data directory requires an additional `ReadWritePaths` in the `/etc/systemd/system/tomcat9.service` file, 
followed by a `systemctl daemon-reload` and `systemctl restart tomcat9.service` to apply this change.

```ini
 [Service]

ReadWritePaths=/var/rdf4j/
```

### Workbench policy configuration

Workbench reads its flat `workbench.properties` policy once when the web application starts. Values are merged in this order, with later values taking precedence:

1. Packaged defaults at `org/eclipse/rdf4j/common/app/config/defaults/workbench.properties`.
2. An optional classpath override at `org/eclipse/rdf4j/common/app/config/workbench.properties`.
3. The external file `[RDF4J_DATA]/Workbench/conf/workbench.properties` on Windows and macOS, or
   `[RDF4J_DATA]/workbench/conf/workbench.properties` on Linux and other UNIX systems, where the application
   directories are lower case (like the `server` and `workbench` directories mentioned above).

The external file can hide Workbench pages and capabilities without changing the deployed WAR. It is read as UTF-8, so
labels can use any characters; a file that is not valid UTF-8 is read as ISO-8859-1, and `\uXXXX` escapes work in
both. Every key is validated when the Workbench starts: both the WAR and the Spring Boot runner load the Workbench at
application startup. An unknown key, undeclared ID, malformed boolean or order, unsafe href, or invalid theme is a
configuration error. It is logged as an error at startup, with the problem and the location of the external file. The
application keeps running, in Tomcat, Jetty and the Spring Boot runner alike (so an RDF4J Server deployed next to it is
not affected), but every Workbench page, including the Workbench root, answers `503 Service Unavailable` with a
plain-text message that states the problem. The policy is read once, when the Workbench starts: after fixing the file,
restart the Workbench (or redeploy the WAR), as for any other change to `workbench.properties`. For example:

```properties
# Show only the repository list and Query, and explicitly disable Summary. Keep a Workbench landing page
# (repositories or server) visible: without one, the Workbench root answers 503 Service Unavailable.
menu.items=repositories,query
menu.groups=repositories,explore
menu.group.repositories.visible=true
menu.group.explore.visible=true
menu.item.query.order=10
page.summary.enabled=false

# Hide the Information page. Its route answers 404, like any other disabled page.
page.information.enabled=false

# Hide a whole navigation group or one item.
menu.group.modify.visible=false
menu.item.namespaces.visible=false

# Fix the query-result download default; zero means all rows.
query.feature.result-download-limit.enabled=false
query.download.default-limit=0

# Initial theme before the user has selected a preference.
theme.deployment-default=system
```

An embedding application can override the packaged settings without modifying RDF4J resources by adding
`src/main/resources/org/eclipse/rdf4j/common/app/config/workbench.properties` to its own classpath. For example, a
Spring Boot consumer can package this file in its application JAR:

```properties
menu.item.query.label=SPARQL workspace
menu.item.query.order=5
query.feature.result-wrap.enabled=false
theme.deployment-default=dark
```

That resource overrides the packaged defaults in both the Workbench WAR and Spring Boot integration. The external
`workbench.properties` file in the data directory has the final say when the same key appears in both overrides.

The built-in menu IDs are `server`, `repositories`, `create`, `delete`, `summary`, `namespaces`, `contexts`, `types`, `explore`, `graph`, `query`, `saved-queries`, `export`, `update`, `add`, `remove`, `clear`, and `information`. `menu.items` is a comma- or whitespace-separated list; an omitted built-in item is hidden. `menu.groups` lists groups in display order. Built-in group IDs are `server`, `repositories`, `explore`, `modify`, and `system`; the packaged defaults list and enable all five. A group must be listed and have `menu.group.<id>.visible=true` for its children to appear. The Workbench root and `/repositories/` land on the `repositories` page, or on `server` when the repository list is hidden; when both are hidden they answer `503 Service Unavailable`. Each item must also be listed and visible, and `page.<id>.enabled` can further disable its canonical page. A `true` page setting cannot restore an item or group hidden by another setting. Thus, adding a second menu link to `/query` does not make the Query page available when the built-in `query` item is omitted or hidden. The policy gates the canonical servlet behind every configured alias before proxy cache handling, redirects, or command dispatch. The raw `/info` endpoint remains available. Query and Update use the read-only `/_internal/namespaces` metadata route when the Namespaces page is hidden.

The optional item keys are `menu.item.<id>.visible` (`true` or `false`), `.label`, `.order` (integer, default `0`), `.group`, `.icon`, `.href`, and `.route`. Group keys are `menu.group.<id>.visible`, `.label`, `.icon`, and `.order` (integer, default `0`). Item order sorts numerically, then by position in `menu.items`, then by ID; group order follows the same rule using position in `menu.groups`. Hrefs may be HTTP(S) URLs or application-relative paths. Opaque schemes such as `javascript:` and protocol-relative URLs are rejected at startup. To add an embedded application's page, list its ID in `menu.consumer-ids`, add it to `menu.items`, declare its group in `menu.groups`, enable the group, and provide the item's `.href`; set `.route` when the endpoint path differs from the item ID. The page is then controlled by `page.<id>.enabled` in addition to its menu visibility.

Query capabilities use `query.feature.<id>.enabled` (`true` or `false`). These 47 built-in IDs are stable policy keys and map to the existing Workbench controls and operations:

| Feature ID | Controls or operation |
|---|---|
| `query-execution` | Run a query and query-backed result downloads. |
| `query-language` | Query language selector. |
| `query-save` | Save-query controls and save operation. |
| `query-private-save` | Save query privately. |
| `query-options` | Named Query options disclosure. |
| `query-timeout` | Query timeout. |
| `query-inferred-statements` | Include-inferred option. |
| `query-explain` | Explain action and server operation. |
| `explain-level-unoptimized` | Unoptimized Explain level. |
| `explain-level-optimized` | Optimized Explain level. |
| `explain-level-executed` | Executed Explain level. |
| `explain-level-telemetry` | Telemetry Explain level. |
| `explain-level-timed` | Timed Explain level. |
| `explain-format-text` | Text Explain format. |
| `explain-format-dot` | DOT Explain format. |
| `explain-format-json` | JSON Explain format. The Query page also uses JSON to transport Text explanations, so JSON requests stay allowed while `explain-format-text` is enabled. |
| `explain-highlight-syntax` | Syntax highlighting for explanations. |
| `explain-highlight-hotspot` | Hotspot highlighting for explanations. |
| `explain-property-selection` | Explanation property selection controls. |
| `explain-view-text` | Text explanation view. |
| `explain-view-dot` | DOT graph explanation view. |
| `explain-view-json` | JSON explanation view. |
| `explain-download` | Download explanation. |
| `explain-copy` | Copy explanation, including the compare-pane copy action. |
| `explain-cancel` | Cancel control for a pending explanation. Disabling it hides the control only: the page still cancels explanations it abandons. |
| `query-compare` | Open the comparison editor pane. |
| `query-diff` | Show the explanation difference. |
| `query-swap` | Swap the primary and comparison queries. |
| `result-layout` | Tuple/graph result layout selection. |
| `result-wrap` | Wrap long result values. |
| `result-totals` | Display result totals. |
| `result-paging` | Change result-page offset. |
| `result-page-size` | Results-per-page selector. |
| `result-page-previous` | Previous result page. |
| `result-page-next` | Next result page. |
| `result-download` | Download query results. |
| `result-download-format` | Result download format selector. |
| `result-download-format-tuple` | Tuple/boolean result download formats. |
| `result-download-format-graph` | RDF graph result download formats. |
| `result-download-limit` | Query-result download limit; `0` means all results. |
| `result-show-datatypes` | Show datatype details in tuple results. |
| `result-fullscreen` | Fullscreen for the result frame. |
| `query-rerun` | Rerun an existing explanation. |
| `query-cancel` | Cancel control for a running query. Disabling it hides the control only: the page still cancels queries it abandons, for example when you leave the page. |
| `editor-namespaces` | Clear/reload editor namespaces. |
| `editor-sidebar` | Toggle the query sidebar. |
| `editor-fullscreen` | YASQE editor fullscreen button and F11 shortcut. |

Plan copying is controlled by `explain-copy`; `query-copy` and `editor-reset` are not built-in IDs because no matching actions are exposed. The built-in `result-download-limit` capability controls the query-results download-limit selector. Embedded applications declare additional stable feature IDs in `query.consumer-feature-ids`; unknown feature keys are rejected. `query.download.default-limit` is the fixed fallback value and defaults to `0`, meaning all results. The deployment theme default accepts `system`, `light`, or `dark`.

Feature flags for server operations and accepted values are checked on Workbench requests as well as reflected in the controls. A request that sets a disabled option to a value other than its default is rejected with `403 Forbidden`; the default itself is accepted. The defaults are the `default-queryLn`, `default-query-timeout` and `default-infer` init parameters of the Workbench servlet (see below) for `query-language`, `query-timeout` and `query-inferred-statements`, and `query.download.default-limit` for `result-download-limit`. Some flags describe only user-interface actions that share an enabled operation: `query-rerun` hides and disables the Explain again entry point while `query-explain` is still allowed, and `editor-fullscreen` controls the YASQE fullscreen toggle and F11 shortcut. These are presentation controls, not authorization boundaries; use RDF4J's security configuration to restrict access to server operations or data.

#### Default query timeout

Workbench queries have a default timeout of 60 seconds, set by the `default-query-timeout` init parameter of the
Workbench servlet (in `WEB-INF/web.xml` of the WAR, and in the registration of the Spring Boot runner). Earlier releases
defaulted to `0`, which means no limit. Users can change the timeout for their queries in the Query settings; when the
`query-timeout` feature is disabled, the default applies to every query. To restore unlimited queries by default, set
`default-query-timeout` to `0` in `WEB-INF/web.xml`.

The timeout can also be set in `workbench.properties` with `query.default-timeout`, a non-negative number of seconds
(`0` means no limit). The key is not part of the packaged defaults: when it is absent the `default-query-timeout` init
parameter keeps applying, and when it is present it takes precedence over that init parameter, for every page that uses
the default. A negative or non-numeric value is a configuration error.

```properties
query.default-timeout=120
```

A query that runs longer than its timeout is reported as timed out (“Query timed out after 1 second”), also when the
Workbench stopped waiting for the RDF4J Server's answer just before the server reported the timeout itself; rows that
were already received are kept.

#### Repository types offered when creating a repository

By default the “New repository” page offers every built-in repository type and Federation. A distribution can restrict
and reorder that list, and add its own types, with `create.templates` in `workbench.properties`: a list of repository
template types separated by commas and/or whitespace. The key is not part of the packaged defaults; when it is absent or
blank nothing changes.

```properties
create.templates=native, memory, federate, acme-graph
```

When the key is set, the page offers exactly the listed types, in the order listed (they are not sorted), labelled with
the label of each template. `federate` is a pseudo-type that stands for the Federation option; leave it out to remove
Federation. The list may also name built-in templates that are normally hidden, such as `memory-rdfs-legacy`, and your
own templates: a template is a Turtle file with the Workbench template annotations of the built-in ones, placed in
`WEB-INF/classes/org/eclipse/rdf4j/repository/config/<type>.ttl` (or on the class path under the same package), and
named in the list by its file name without `.ttl`.

Types outside the list are refused: requesting the form of an unlisted type answers `404 Not Found`, and posting one
answers `400 Bad Request` without creating a repository. The list is checked when the policy is loaded: an entry that
contains characters other than letters, digits, `.`, `_` and `-`, a type listed twice, or a type whose template cannot be
loaded makes the whole policy invalid, so every Workbench page answers `503 Service Unavailable` as described above.

#### Namespaces and the prefixes the query editor knows

The Workbench always adds `rdf`, `rdfs`, `xsd` and `owl` to the namespaces of every repository, unless the repository
or `namespaces` already uses that prefix or that namespace. The Query and Update editors know these namespaces. They
complete a prefix after `PREFIX`, and typing a prefixed name such as `skos:Concept` adds the missing
`PREFIX skos: <…>` line at the top of the query.
**Insert prefixes** (under Query settings) adds a line for every namespace the query does not declare yet: the
repository namespaces, the namespaces of `namespaces`, and those four.

For a prefix that the repository does not define, the editors fall back on a second list of prefixes. Typing a prefixed
name from this list adds its `PREFIX` line, as for a repository namespace. **Insert prefixes** never adds the fallback
list. The Workbench ships with a fallback list of well-known vocabularies (such as `skos`, `foaf` and `dcterms`) and
RDF4J namespaces; a deployment replaces it with `namespaces.fallback`.

Two keys of `workbench.properties` change this. Neither is part of the packaged defaults. Each takes `prefix:namespace`
entries separated by commas and/or whitespace. A namespace may be written in angle brackets, which it needs when it
contains a comma. A prefix may be empty (`:http://example.org/`, the default namespace).

```properties
# Namespaces that every repository has, as far as the Workbench is concerned (besides rdf, rdfs, xsd and owl).
namespaces=dcat:http://www.w3.org/ns/dcat# acme:<https://acme.example/vocab#>
# The prefixes the editors fall back on; an empty value turns the fallback off.
namespaces.fallback=schema:https://schema.org/ foaf:http://xmlns.com/foaf/0.1/
```

- `namespaces`: pages treat these namespaces as if every repository had stored them. This covers the editors and
  **Insert prefixes**, and the prefixed names in the result tables, Explore, the Remove preview and the other pages
  that show the repository's prefixes. A prefix that a repository stores keeps the repository's namespace. The
  Namespaces page lists, and changes, only the namespaces the repository stores.
- `namespaces.fallback`: the fallback list. It replaces the whole bundled list rather than adding to it. An empty
  value turns the fallback off.

An entry without a colon, an invalid prefix, a namespace that is not an absolute IRI, or a prefix listed twice makes
the whole policy invalid. Every Workbench page then answers `503 Service Unavailable`, as described above. The editors
load the fallback list once per page from `<workbench>/fallback-namespaces`. Browsers check it again on every page
load, so a changed list reaches the editors as soon as the Workbench has restarted.

#### Label profiles for the Graph page

The Graph page names a resource by one label, such as its `rdfs:label`. A *label profile* is a named set of rules for
resources that have no such label. A rule is for one class, or for every resource when it names no class, and is one
of two kinds:

- a `format` composes the label from several predicates. `{predicate}` stands for the resource's value for the
  predicate, in the user's preferred language. A predicate without a value is left out. A part in square brackets is
  shown only when every predicate in it has a value, so `{foaf:givenName} {foaf:familyName}[ ({ex:born})]` gives
  `Ada Lovelace (1815)`, `Ada Lovelace` or `Lovelace`. A backslash writes a brace, a bracket or a backslash.
- a `query` is a SPARQL graph pattern that binds `?label` for `?resource`. The page asks it only about the resources
  it shows, by putting `VALUES ?resource { … }` in front of the pattern.

```properties
graph.label-profiles=people
graph.label-profile.people.title=People by name
graph.label-profile.people.description=Names people by their given and family names.
# The repositories the profile is on for: repository IDs or patterns such as REPO000*; * alone is every repository.
graph.label-profile.people.repositories=*
graph.label-profile.people.prefix.foaf=http://xmlns.com/foaf/0.1/
graph.label-profile.people.rule.1.type=foaf:Person
graph.label-profile.people.rule.1.format={foaf:givenName} {foaf:familyName}
graph.label-profile.people.rule.2.type=foaf:OnlineAccount
graph.label-profile.people.rule.2.query=?resource foaf:accountName ?name . BIND(CONCAT("@", STR(?name)) AS ?label)
```

- `graph.label-profiles`: the IDs of the profiles, in the order they are offered and tried.
- `graph.label-profile.<id>.repositories`: where the profile is on until a user switches it: repository IDs or
  patterns, separated by commas or spaces. In a pattern `*` stands for any characters, so `REPO000*` is every
  repository whose ID starts with `REPO000`, and `*` alone is every repository. IDs are matched with their case.
  Without this key the profile is offered and off. Users switch a profile on or off for the repository they are looking at, under
  **Labels, languages and graphs** on the Graph page; the choice is kept in their browser.
- `graph.label-profile.<id>.prefix.<prefix>`: a prefix the profile's rules use. A class (`type`) may also use the
  prefixes of `namespaces` and of the fallback list, `rdf`, `rdfs`, `xsd` and `owl`, and the ones the Graph page
  shortens IRIs with by itself (`schema`, `wd`, `wdt`, `p`); formats and queries may use the repository's prefixes too.
- `graph.label-profile.<id>.rule.<number>.type`, `.format`, `.query`: the rules, tried in the order of their numbers.
  A rule has a `format` or a `query`, not both. The first rule that gives a label wins, a user's own rules come before
  every profile, and a resource that no rule names keeps its usual label.

A profile without rules, a rule with both or neither of `format` and `query`, a format whose braces or brackets do not
pair up, a query that does not use `?resource` and `?label`, an undefined prefix in a `type`, or a key of a profile
that `graph.label-profiles` does not name makes the whole policy invalid. A query is SPARQL the administrator writes:
if the repository refuses it, the Graph page says so beside the profile and names those resources as usual. The page
loads the profiles from `<workbench>/label-profiles`, and browsers check them again on every page load.

#### Statements the repository does not have, on the Graph page

“Add to graph” on the Graph page reads pasted or dropped RDF and adds the statements the repository has. Two switches
decide what may become of the statements it does not have. In the packaged defaults they may be shown, and they are
not uploaded:

```properties
# Show them on the graph, drawn dashed. On unless set to false.
graph.feature.show-missing-statements.enabled=true
# Offer to upload them to the repository from the Graph page. Off unless set to true.
graph.feature.upload-missing-statements.enabled=false
```

- `graph.feature.show-missing-statements.enabled`: with `false` the dialog no longer offers to show such statements
  (they would be drawn dashed). Where they can be uploaded, that is the one way onto the graph; otherwise they are
  left out, and the page says how many. A graph that a user saved earlier keeps the dashed statements it has.
- `graph.feature.upload-missing-statements.enabled`: with `true` the dialog offers to upload such statements to the
  repository, and asks a second time before it writes. An upload also needs a writable repository and the “Add RDF”
  page, whose servlet does the writing. A deployment that does not set the key has no upload on the Graph page. That
  concerns the Graph page only: to stop uploads through the Workbench altogether, hide the “Add RDF” page as well
  (`menu.item.add.visible=false`).

With showing off and uploading left off, pasted or dropped RDF adds exactly the statements the repository has,
without a question.

##### Before you switch the upload on

The upload is off by default because it writes to the repository from a page that otherwise only reads, and because
it decides what to write by comparing the text with the repository. That comparison has limits which the “Add RDF”
page, which writes a file as it is, does not have:

- **Blank nodes are written as new nodes, every time.** A blank node in the text names nothing in the repository, so
  a statement with one always counts as missing, also when the same text was uploaded before. Uploading a text twice
  writes its blank-node statements twice, each time about new blank nodes.
- **A text with statements about a matched blank node is not uploaded.** Where the dialog asked which blank nodes
  of the text are the repository's, some were ticked, and the repository lacks statements about those nodes, the
  statements can be shown but the upload is not offered for that text: it would write them about new nodes, not about
  the ones they are shown on. The switch says so.
- **After an upload the graph still shows the text's blank nodes.** They are drawn as the text names them, not as the
  nodes the repository made of them. Such a node cannot be expanded, and loading the same data from the repository
  later draws it a second time, next to the first.
- **A statement the repository has in one graph is not written to another.** Where the page explores every graph,
  a statement counts as present if any graph has it. A text that puts it in a second graph does not get it written
  there. Where the page explores one named graph, each statement is looked up in the graph it would be written to.
- **The graph the page explores decides where statements without a graph go.** With one named graph chosen under
  **Labels, languages and graphs**, they are written to that graph; otherwise to the default graph. Check the choice
  before uploading.
- **Language tags are compared in three spellings only.** A value is looked up with its tag as the text writes it,
  in lower case, and in BCP 47 case (`en-US`). A repository that holds the tag in yet another spelling is not seen to
  have the statement, which is then offered for upload.
- **An upload cannot be taken back from the Graph page.** “Remove them” takes dashed statements off the graph; it
  does not remove anything from the repository. Uploaded statements stay until they are removed with the “Remove”
  page or a SPARQL update. They also stay when drawing them fails or the dialog is closed while it uploads.
- **Long texts are not uploaded here.** A text that the Workbench read only in part (`graph-max-document-length`) can
  be shown but not uploaded; the dialog links to the “Add RDF” page, which takes it whole.

### OpenTelemetry Tracing

RDF4J Server can optionally be instrumented with [OpenTelemetry](https://opentelemetry.io/) tracing, recording one span per SPARQL query/update evaluated against a repository. This is entirely opt-in: with no configuration, RDF4J Server behaves exactly as before, with zero overhead. For general background on RDF4J's OpenTelemetry support (the underlying module, its configuration options, and programmatic use outside of Server/Workbench), see [Observability using OpenTelemetry](/documentation/programming/observability/).

Server-side, tracing every repository served by RDF4J Server's repository manager is gated by a single system property:

```
org.eclipse.rdf4j.opentelemetry.enabled=true
```

Disabled by default. This can be set like any other RDF4J system property, e.g. via `JAVA_OPTS`/`CATALINA_OPTS` (see "Application directory configuration" above), or, in the Docker images, via `RDF4J_OPTS` as shown below. The remaining tracing behaviour (whether query text is captured, truncation length, `db.system.name`, ...) is configured via the system properties listed in [Observability using OpenTelemetry](/documentation/programming/observability/#configuration).

#### Enabling tracing in the Docker images

The `docker/` Dockerfiles for both Tomcat and Jetty bundle the [OpenTelemetry Java agent](https://github.com/open-telemetry/opentelemetry-java-instrumentation) and can activate it purely through environment variables - no image rebuild required.

| Variable                       | Effect                                                                                                                   |
|---------------------------------|---------------------------------------------------------------------------------------------------------------------------|
| `OTEL_EXPORTER_OTLP_ENDPOINT`   | Presence of this variable is what switches tracing on. Set it to the OTLP endpoint of your collector/backend (e.g. `http://otel-collector:4318`). If unset, the agent is never attached and there is no overhead. |
| `OTEL_SERVICE_NAME`             | The `service.name` reported for spans. Defaults to `rdf4j`.                                                              |
| `RDF4J_OPTS`                    | Extra JVM options (typically further `-D` system properties, see above) appended on top of the image's own defaults, without having to repeat them. |

Example `docker-compose.yml` snippet:

```yaml
services:
  rdf4j:
    environment:
      - OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
      - OTEL_SERVICE_NAME=rdf4j
      - RDF4J_OPTS=-Dorg.eclipse.rdf4j.opentelemetry.enabled=true -Dorg.eclipse.rdf4j.opentelemetry.captureQueryText=true
```

Any other OpenTelemetry Java agent behaviour (individual instrumentation modules, sampling, exporters, ...) is configured the standard OpenTelemetry way, via further `OTEL_*` environment variables that the agent reads directly. None of them is required: RDF4J Server and Workbench work with the agent's defaults.

The agent has to support the Java version it runs on. The images run Java 25 and bundle an agent that supports it (the OpenTelemetry Java agent does from version 2.21.0). An agent that is older than the Java it runs on attaches without complaint and then breaks RDF4J Server and Workbench: requests fail with a `NoSuchFieldError` that names an `__opentelemetryVirtualField...` field, first seen while logging, and RDF4J Server returns binary query results with an empty body (e.g. on `GET /repositories`). Keep this in mind when you attach an agent of your own or change the Java version of the image.

Earlier versions of this page listed `OTEL_INSTRUMENTATION_SERVLET_ENABLED=false`, `OTEL_INSTRUMENTATION_LOGBACK_APPENDER_ENABLED=false`, `OTEL_INSTRUMENTATION_LOGBACK_MDC_ENABLED=false` and `OTEL_LOGS_EXPORTER=none` as required. They worked around these failures with the agent the images bundled then (2.14.0, which predates Java 25) and are no longer needed. They remain valid tuning: RDF4J emits no OpenTelemetry log records, and repository/query spans come from RDF4J's own instrumentation, not from the agent's Servlet instrumentation.

### Repository Configuration

Each repository in RDF4J Server stores both its configuration and the actual persisted data in the application dir. The location is `[RDF4J_DATA]/server/repositories/[REPOSITORY_ID]`. The configuration is stored as a file `config.ttl` in that directory. The other files in this directory represent stored data, indexes and other files that the database needs to persist its data (in other words: best don't touch).

The easiest way to create and manage repositories on an RDF4J Server to use the [RDF4J Console](/documentation/tools/console) or RDF4J Workbench. Both offer commands to quickly create a new repository and guide you through the various configuration options.

However, you can also directly edit the `config.ttl` of your repository to change its configuration. For example, you can use this to change the repository name as it is shown in the Workbench, or perhaps to change configuration parameters, or change the repository type. However, proceed with caution: if you make a mistake, your repository may become unreadable until after you've rectified the mistake. Also note that if you change the actual store type (e.g. switching from a memory store to a native store), it _won't_ migrate your existing data to the new store configuration!

The different types of repository are: 
- SPARQLRepository
- HTTPRepository
- SailRepository
- DatasetRepository
- ContextAwareRepository

More information can be found in the [Repository configuration and templates](/documentation/tools/repository-configuration/) section of the documentation.

### Parallel SPARQL JSON responses

The server streams compact SPARQL JSON results in order. Automatic mode uses four encoding workers when the JVM has at least eight available processors and a recent system CPU sample indicates at least four processors' worth of idle capacity. The response must have more than 65,536 rows, with the first 65,536 rows producing at least 4 MiB of JSON. At least half of the sampled rows must contain a literal. The server samples one row per 1,024 rows. It starts sending rows before deciding whether to use workers and continues serially when CPU load is unavailable or encoder workers are occupied.

Set the JVM property `org.eclipse.rdf4j.server.json.workers` to `0` to disable parallel JSON encoding. Set it to `2` or `4` to request that many workers for eligible compact JSON responses and bypass automatic admission based on response size and CPU capacity. Set it to `auto` or leave it unset to use automatic selection.

### Logging Configuration

Both RDF4J Server and RDF4J Workbench use the Logback logging framework. In its default configuration, all RDF4J Server log messages are sent to the log file `[RDF4J_DATA]/Server/logs/main.log` (and log messages for the Workbench to the same file in `[RDF4J_DATA]/Workbench` ).

The default log level is INFO, indicating that only important status messages, warnings and errors are logged. The log level and -behaviour can be adjusted by modifying the `[RDF4J_DATA]/Server/conf/logback.xml` file. This file will be generated when the server is first run. Please consult the logback manual for configuration instructions.

The built-in `/system/logging/overview.view` page is disabled by default and returns `403 Forbidden`. Server logs can include request URLs, query parameters, error details, and stack traces. To enable the page, start the Server JVM with `-Dorg.eclipse.rdf4j.server.logging.ui.enabled=true`. For the packaged Spring Boot distribution, add this option through `RDF4J_JAVA_OPTS`; for a standalone WAR, add it to the servlet container's JVM options. This setting only makes the page available. Protect `/system/logging/*` with servlet-container authentication and authorization or an authenticating reverse proxy before enabling it. For the packaged Boot server, protect both `/system/logging/*` and `/rdf4j-server/system/logging/*` when using a reverse proxy. The page must not be exposed anonymously on a publicly reachable listener.

### Extending the RDF4J Server Spring configuration

Downstream distributions can add or replace Spring beans in RDF4J Server without modifying the WAR's own configuration files. At the end of its `rdf4j-http-server-servlet.xml`, the server imports every Spring XML file that it finds on the classpath at `META-INF/rdf4j-server/*.xml`:

- In the standard WAR, put the file at `META-INF/rdf4j-server/<name>.xml` inside a jar in `WEB-INF/lib`, or directly under `WEB-INF/classes/META-INF/rdf4j-server/`.
- In the Spring Boot packaging (`rdf4j-server-boot`), put the jar (or directory) containing the file on the application classpath.

Extension files are loaded after all stock bean definitions. A bean with the same id as a stock bean replaces it, so you can, for example, replace the `rdf4jRepositoryManager` bean that the server's controllers reference by name. The stock URL handler mappings use orders 0 to 3; give your own mappings an order that does not conflict with these. The `commonAppConfig` bean is available to extensions (for instance to look up the data directory). The order in which several extension files are loaded is not specified, so do not make one extension file depend on another. When packaging extensions in a jar, make sure the jar has directory entries (jars built by Maven do), as the classpath lookup relies on them.

The following example replaces the repository manager with a custom `FactoryBean` and adds a URL mapping to a custom controller:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
	xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
	xsi:schemaLocation="http://www.springframework.org/schema/beans http://www.springframework.org/schema/beans/spring-beans.xsd">

	<!-- Replaces the stock repository manager. The class must produce a RepositoryManager. -->
	<bean id="rdf4jRepositoryManager" class="com.example.CustomRepositoryManagerFactoryBean">
		<constructor-arg>
			<bean factory-bean="commonAppConfig" factory-method="getDataDir" />
		</constructor-arg>
	</bean>

	<bean id="exampleController" class="com.example.ExampleController" />

	<!-- Adds a new endpoint; the stock mappings use orders 0-3. -->
	<bean id="exampleHandlerMapping" class="org.springframework.web.servlet.handler.SimpleUrlHandlerMapping">
		<property name="order" value="10" />
		<property name="urlMap">
			<map>
				<entry key="/example" value-ref="exampleController" />
			</map>
		</property>
	</bean>
</beans>
```

## Access Rights and Security

It is possible to set up your RDF4J Server to authenticate named users and restrict their permissions.  RDF4J Server is a servlet-based Web application deployed to any standard servlet container (for the remainder of this section it is assumed that Tomcat is being used).

The RDF4J Server exposes its functionality using a [REST API](/documentation/reference/rest-api) that is an extension of the SPARQL protocol for RDF. This protocol defines exactly what operations can be achieved using specific URL patterns and HTTP methods (`GET`, `POST`, `PUT`, `DELETE`). Each combination of URL pattern and HTTP method can be associated with a set of user roles, thus giving very fine-grained control.

In general, read operations are effected using `GET` and write operations using `PUT`, `POST` and `DELETE`. The exception to this is that POST is allowed for SPARQL queries. This is for practical reasons, because some HTTP servers have limits on the length of the parameter values for GET requests.

### Browser request integrity

RDF4J Server checks `Origin`, `Referer`, and `Sec-Fetch-Site` on state-changing requests to `/repositories` and its descendants. It rejects a browser request from another origin unless the request carries `X-RDF4J-Request: true`. That non-simple header makes the browser ask for CORS permission before sending the request; the deployment must explicitly permit that origin and header. API clients that do not send browser origin metadata continue to work without the header. These request checks do not replace authentication or repository permissions. A reverse proxy must pass the public scheme, host, and port to the servlet container so same-origin requests compare correctly.

RDF4J Workbench requires a session-bound request token on state-changing requests to `/repositories` and its descendants. Its pages add the token automatically to forms and same-origin requests. A custom client posting to Workbench must first load a Workbench page in the same session, then send the `rdf4j-workbench-csrf` cookie value as the `X-RDF4J-CSRF-Token` header or `_csrf` form field. Cross-origin browser requests are rejected even if they include a token. Clients that use the RDF4J protocol should call Server rather than Workbench directly.

### Security constraints and roles

The association between operations and security roles is specified using security constraints in RDF4J Server’s _deployment descriptor_ - a file called `web.xml` that can be found in the `.../webapps/rdf4j-server/WEB-INF` directory. `web.xml` becomes available immediately after the installation without any security roles defined.

*Warning*: When redeployed, the `web.xml` file gets overwritten with the default version. Therefore, if you change it, make sure you create a backup. In particular, do not edit `web.xml` while Tomcat is running.

The deployment descriptor defines:

- authentication mechanism/configuration;
- security constraints in terms of operations (URL pattern plus HTTP method);
- security roles associated with security constraints.

To enable authentication, add the following XML element to `web.xml` inside the `<web-app>` element:

```xml
    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>rdf4j</realm-name>
    </login-config>
```

Security constraints associate operations (URL pattern plus HTTP method) with security roles. Both security constraints and security roles are nested in the `<web-app>` element.

A security constraint minimally consists of a collection of web resources (defined in terms of URL patterns and HTTP methods) and an authorisation constraint (the role name that has access to the resource collection). Some example security constraints are shown below:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>SPARQL query access to the 'test' repository</web-resource-name>
        <url-pattern>/repositories/test</url-pattern>
        <http-method>GET</http-method>
        <http-method>POST</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>viewer</role-name>
        <role-name>editor</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>
        Read access to 'test' repository's namespaces, size, contexts, etc
        </web-resource-name>
        <url-pattern>/repositories/test/*</url-pattern>
        <http-method>GET</http-method>
</web-resource-collection>
    <auth-constraint>
        <role-name>viewer</role-name>
        <role-name>editor</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Write access</web-resource-name>
        <url-pattern>/repositories/test/*</url-pattern>
        <http-method>POST</http-method>
        <http-method>PUT</http-method>
        <http-method>DELETE</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>editor</role-name>
    </auth-constraint>
</security-constraint>
```

The ability to create and delete repositories requires access to the SYSTEM repository. An administrator security constraint for this looks like the following:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Administrator access to SYSTEM</web-resource-name>
        <url-pattern>/repositories/SYSTEM/</url-pattern>
        <url-pattern>/repositories/SYSTEM/*/</url-pattern>
        <http-method>GET</http-method>
        <http-method>POST</http-method>
        <http-method>PUT</http-method>
        <http-method>DELETE</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>administrator</role-name>
    </auth-constraint>
</security-constraint>
```

Also nested inside the `<web-app>` element are definitions of security roles. The format is shown by the example:

```xml
<security-role>
    <description>
        Read only access to repository data
    </description>
    <role-name>viewer</role-name>
</security-role>

<security-role>
    <description>
        Read/write access to repository data
    </description>
    <role-name>editor</role-name>
</security-role>

<security-role>
    <description>
        Full control over the repository, as well as creating/deleting repositories
    </description>
    <role-name>administrator</role-name>
</security-role>
```

### LMDB execution strategy selection

Server and Workbench do not expose JVM system-property administration. Configure LMDB properties through the JVM
startup configuration and use repository configuration to enable the native query engine.

`GET /repositories/{id}/lmdb/strategies` lists native execution strategies for the selected repository, using its normal
repository routing and access rules. It returns an empty list when native execution is unavailable or disabled.
Workbench shows the per-query strategy selector only after the selected repository advertises available strategies.
The empty choice leaves strategy selection to the engine. A forced strategy must still be eligible for the query.

### User accounts

Tomcat has a number of ways to manage user accounts. The different techniques are called 'realms' and the default one is called 'UserDatabaseRealm'. This is the simplest one to manage, but also the least secure, because usernames and passwords are stored in plain text.

For the default security realm, usernames and passwords are stored in the file `tomcat-users.xml` in the Tomcat configuration directory, usually `/etc/tomcat/tomcat-users.xml` on Linux systems. To add user accounts, add `<user>` elements inside the `<tomcat-users>` element, for example:

```xml
<user username="adam" password="secret" roles="viewer" />
<user username="eve" password="password" roles="viewer,editor,administrator" />
```

### Programmatic authentication

To use a remote repository where authentication has been enabled, it is necessary to provide the username and password to the RDF4J API. Remote repositories are usually accessed via the {{< javadoc "RemoteRepositoryManager" "repository/manager/RemoteRepositoryManager.html" >}} class. Tell the repository manager what the security credentials are using the following method:

```java
void setUsernameAndPassword(String username, String password)
```

Alternatively, they can be passed in the factory method:

```java
static RemoteRepositoryManager getInstance(String serverURL, String username, String password)
```

## RDF4J Workbench

This chapter describes the RDF4J Workbench, a web application for interacting with RDF4J and/or other SPARQL endpoints.

This chapter will refer to URLs on a local server served from port 8080, which is possibly the most common “out-of-the-box” configuration. That is, Workbench URLs will start with `http://localhost:8080/`.

## Getting Started

To start using Workbench for the first time, point your browser to `http://localhost:8080/rdf4j-workbench`. Your browser will be automatically redirected to `http://localhost:8080/rdf4j-workbench/repositories/NONE/repositories`. This page will display all repositories in the default server, as indicated by the “default-server” property in `WEB-INF/web.xml`. Normally this is set to `/rdf4j-server`. That is, the default server for Workbench is usually the RDF4J Server instance at the path `/rdf4j-server` on the same web server. To view information about the RDF4J Server instance, click on “RDF4J Server” at the top of the side menu.

A relative `default-server` path is resolved against the address, port, and TLS state of the local servlet connector. The browser's `Host` and forwarded headers do not choose the backend. Keep the RDF4J Server reachable at that connector address and include the relative path in `accepted-server-prefixes`. If a reverse proxy routes `/rdf4j-server` to another host or port, configure an absolute `default-server` URL and an explicit accepted prefix for that URL instead.

### Setting the Server, Repository and User Credentials

A “current selection” section sits at the top right in the Workbench, informing you of the URL of the server you are using, the repository you are currently using, and the user name used when accessing the server. Each of these items can be changed by clicking the “change” link immediately to the right of them. Since the Workbench is generally used for prototyping and exploration, “user” is commonly set to “none”. In this case, the Workbench is connecting to the RDF4J Server without authenticating, and below we refer to the user in this mode as the anonymous user.

### Setting the Server and User Credentials

There are two ways to reach the “Change Server” page, which allows you to enter a URL for the server and, optionally, user credentials:

1. Clicking on “change” for either the server or the user.
2. Clicking on “RDF4J Server” on the sidebar menu.

A full URL is expected in the “Change Server” field. You may enter a `file:///` URL to access a local repository on the Workbench server, but need to be sure that the Workbench server process has permission to access the given folder.

User names and passwords may contain any characters: the Workbench stores the credentials UTF-8 encoded (base64 of the UTF-8 bytes of `user:password` in the `server-user-password` cookie) and sends them to the RDF4J Server UTF-8 encoded.

### Configuring Accepted Server Prefixes

For security, Workbench does not allow users to switch to arbitrary servers by default. A server URL entered on the "Change Server" page must start with one of the accepted server prefixes before Workbench will connect to it. The default accepted prefix is `/rdf4j-server`, which allows the RDF4J Server deployed next to Workbench and rejects remote `http://...`, `https://...`, and `file:///...` targets unless an administrator explicitly allows them. An absolute URL can use a relative prefix only when its origin matches the local servlet connector. Relative defaults must also match an accepted prefix, even when server switching is disabled.

Administrators can configure the allow-list as a whitespace-separated list of concrete prefixes. The JVM system property `org.eclipse.rdf4j.workbench.accepted-server-prefixes` has highest precedence and overrides the Workbench servlet init-param `accepted-server-prefixes` in `WEB-INF/web.xml`. If neither value is set to a non-blank value, Workbench uses `/rdf4j-server`.

For example, when starting `rdf4j-server-boot` or a servlet container, allow the local server and two remote RDF4J Server deployments like this:

```sh
-Dorg.eclipse.rdf4j.workbench.accepted-server-prefixes="/rdf4j-server https://rdf4j.example.org/rdf4j-server https://staging.example.net/rdf4j-server"
```

For WAR deployments, you can instead edit the Workbench servlet init-param:

```xml
<init-param>
  <param-name>accepted-server-prefixes</param-name>
  <param-value>/rdf4j-server https://rdf4j.example.org/rdf4j-server</param-value>
</init-param>
```

Use concrete host/path prefixes. Prefixes are plain prefix matches with a path, query, or fragment boundary; they are not regular expressions. Scheme-only `http:`, `https:`, and `file:` entries are ignored. Broad `http://` or `https://` prefixes are technically possible but not recommended because they allow Workbench users to make server-side connections to arbitrary HTTP(S) hosts. To allow a local file repository, configure a specific `file:///...` directory prefix and make sure the Workbench process can read that directory.

### Important Security Consideration

Workbench stores user name and password credentials in plain-text cookies in the browser. You will need to configure your Workbench server for HTTPS to properly
 protect these credentials. See the [Tomcat 8.5](https://tomcat.apache.org/tomcat-8.5-doc/ssl-howto.html) or [Tomcat 9](https://tomcat.apache.org/tomcat-9.0-doc/ssl-howto.html) SSL/TLS documentation for more information.

### Setting the Repository

There are two ways to change the current repsository:

1. Clicking on “change” for the current repository in the “current selection” section.
2. Clicking on “Repositories” in the sidebar menu.

You will be presented with a table listing of all the repositories available on the current server, with the following columns:

- Readable
- Writable
- Id
- Description
- Location

“Location” is the URL of the repository, useful for accessing it via the RDF4J REST API. “Id” is presented as a clickable hyperlink that will open that repository in the Workbench, bringing the user to a summary page for the repository.

### Bringing your Workbench state to another repository

The Workbench keeps, in your browser, what you had open for each repository: the query tabs, the graph on the Graph page and its saved graphs, the page each repository was left on, the label profiles switched on or off, and the SPARQL Update draft. A repository opens as you left it.

When a repository is replaced by a new one (under the same name or another), that state can be copied to the new repository:

- The state of a repository that is deleted, or that is no longer in the repository list, is kept for 30 days. Saved query results are not kept.
- When you open a repository for the first time and such state is kept, a bar above the page offers “Copy query tabs, graph and pages from”, with the deleted repositories first in the list and then the other repositories your browser has state for. “Copy” copies the state and opens the page again; “×” dismisses the offer for that repository.
- “Copy state from…” in the repository switcher (the repository name at the top) shows the same bar for the repository you are looking at, at any time. If that repository has query tabs or a graph of its own, the Workbench asks before it replaces them.

The copy holds the text of the queries, not their results, and the source keeps its own state. Saved queries are stored on the server for each repository and are not copied.

###  Creating a Repository

Click on “New repository” in the sidebar menu. This brings up the “New Repository” page. You are presented with a simple form that provides a “Type:” selector with several repository types:

- 1-4 In Memory Stores: Simple, RDF Schema, RDF Schema and Direct Type Inferencing, or Custom Graph Query Inference
- 5-8 Native Stores: Simple, RDF Schema, RDF Schema and Direct Type Inferencing, or Custom Graph Query Inference
- 11 Remote RDF Store:	References a RDF4J repository external to the present server.
- 12 SPARQL Endpoint Proxy: References a SPARQL Endpoint (See SPARQL 1.1 Protocol).
- 1| Federation Store: Presents other stores referenced on the present server as a single federation store for querying purposes.

Deployments can restrict this list, reorder it and add their own types with the `create.templates` policy key (see [Repository types offered when creating a repository](#repository-types-offered-when-creating-a-repository)).

The “ID:” and “Title:” fields are optional in this form. Clicking “Next” brings up a form with more fields specific to the repository type selected. On that form, it will be necessary to enter something in the “ID:” field before the “Create” button may be clicked. If creation is successful, the new repository is also opened and its “Summary” page is presented.

A repository ID is part of the repository's URLs (and, on a local server, the name of its data directory), so the Workbench only creates repositories whose ID consists of the letters a–z and A–Z, digits, `-`, `_`, `.` and `@`, and is not made of dots only (`.` and `..` are not valid IDs). Other IDs are refused with a message saying so.

### Modifying the Data Contents of a Repository

Data may be added to or removed from current repository using any of the sidebar menu items under “Modify”. After all successful operations, the user is presented with the repository “Summary” page.

### Add

The “Add” page allows you to specify a URL with RDF data, a local file on your client system, or to enter serialized RDF data into its text area for loading into the present repository. It is also possible to specify the Base URI and a Context for the triples. Think of the Context as a 4th element of each RDF statement, specifying a graph within the repository. You may specify one of eight serialization formats, or select “auto-detect” to let the server do a best guess at the format.

When the data is to be read from a URL that cannot be read (for example because it answers `404 Not Found` or its server cannot be reached), the Add page says so (“Could not read <url>: 404 Not Found”) and nothing is added.

Local files (and URLs that serve compressed bytes) may be gzip-compressed for faster transfer, for example `data.ttl.gz` or `data.rdf.gzip`. Workbench decompresses the stream automatically before parsing. With auto-detect, the RDF format is taken from the name after the compression suffix (`ttl` in `data.ttl.gz`). Gzip is always available; deflate, zstd, and brotli are used when the matching library is on the classpath. Zip archives (`.zip` with multiple entries) are not unpacked here.

#### Remove

The “Remove Statements” page presents you with a form where you may enter values for subject, predicate, object or context. Clicking on “Remove” then removes all statements from the repository which match the given values. Leaving an item blank means that any value will match. If all values are left blank, clicking “Remove” will not do anything except present a warning message.

#### Clear

The “Clear Repository” page is powerful. Leaving the lone “Context:” field blank and clicking “Clear Context(s)” will remove all statements from all graphs in the repository. It is also possible to enter a resource value corresponding to a context that exists in the repository, and the statements for that graph only will be removed.

#### SPARQL Update

The “Execute SPARQL Update on Repository” page gives a text area where you enter a SPARQL 1.1 Update command. SPARQL Update is an extension to the SPARQL query language that provides full CRUD (Create Read Update Delete) capabilities. For more information see the W3C Recommendation for SPARQL 1.1 Update. Clicking “Execute” executes the specified SPARQL Update operation. The browser keeps what you type as a draft for each repository (and server), so an update written for one repository is never waiting, ready to run, on another repository's page.

When a repository with SHACL validation rejects a change made with Add, Remove, Clear or SPARQL Update, the Workbench lists the violations, one per line, with the focus node, the path, the offending value and what the constraint expected (or the shape's `sh:message`), for example `- ex:alice, ex:age: value "abc": expected datatype xsd:integer`. Long reports list their first 20 violations.

### Exploring a Repository

#### Summary Page

Click on “Summary” on the sidebar menu. A simple summary is displayed with the repository’s id, description, URL for remote access and the associated server’s URL for remote access. Many operations when repositories are created and updated display this page afterwards.

#### Namespaces Page

Namespace-prefix pairings can be defined within a repository, so that URIs can be displayed in shorthand form as a qualified name. To edit them, click on “Namespaces” on the sidebar menu. A page is displayed with a table of all presently defined pairs. Existing namespaces may be edited by selecting them in the drop-down list, which populates the text fields. The text fields may then be edited, and the “Update” button will make the change on the repository. The “Delete” button will remove whichever pair has been selected.

A change never silently replaces another binding: renaming a prefix onto one that is already defined is refused, and adding a prefix that is already bound to a different namespace replaces that namespace only once you confirm it.

#### Contexts Page

“Context” is the RDF4J construct for implementing RDF Named Graphs, which allow a repository to group data into separately addressable graphs. The Explore page always displays the context (always a URI or blank node) with each triple, the combination of which is often referred to as a quad.

To view all the contexts for the present repository, click on “Contexts” on the sidebar menu. Each context is clickable, bringing you to the “Explore” page for that context value.

#### Types Page

Click on “Types” on the sidebar menu. A list of types is displayed. These types are the resulting output from this SPARQL query:

   SELECT DISTINCT ?type WHERE { ?subj a ?type }

#### Copying the Types and Contexts lists

A list of up to 10,000 rows is an ordinary table: select the rows you want and copy them, and the browser's own search finds any of them. A longer list draws only the rows in view. To copy it, press “Copy” on its card, or select all and copy: either way every row is copied, as the table shows it, with a tab between the columns. A list of more than 100,000 rows has “Download” in place of “Copy”, which saves the list as a tab-separated file.

#### Explore Page

Click on “Explore” in the sidebar menu. You are presented with an “Explore” page. Type a resource value into the empty “Resource” field, and hit Enter. You will be presented with a table listing all triples where your given resource is a part of the statement, or is the context (graph) name. Currently allowable resource values are:

- URI’s enclosed in angle brackets, e.g., `<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>`
- Qualified Names (qnames), e.g. rdf:type, where the prefix “rdf” is associated with the namespace “http://www.w3.org/1999/02/22-rdf-syntax-ns#” in the repository.
- Literal values with an explicit datatype or language tag, e.g., `“dog”@en` or `“hund”@de` or `“1”^^xsd:integer` or `“9.99”^^<http://www.w3.org/2001/XMLSchema#decimal>`

Data types expressed with qnames also need to have their namespace defined in the repository.

By using the “Results per page” setting and the “Previous …” and “Next …” buttons, you may page through a long set of results, or display all of the results at once. There is also a “Show data types & language tags” checkbox which, when un-checked, allows a less verbose table view. Explore remembers what you explored in each repository, with its page and “Results per page”, until you close the browser tab: open it again from the sidebar menu (or from another repository and back) and it shows that resource again. Explore an empty “Resource” field to start afresh.

Each section shows 100 statements at a time. Where a section has more, a button beside “Previous” and “Next” says how many statements the section has loaded (“Copy 250 rows”) and copies them all, under the names of its columns; past 100,000 statements it is “Download … rows”, which saves them as a tab-separated file with every term in full. See [Copying results](#copying-results) for what a copy holds.

#### Graph Page

Click on “Graph” in the sidebar menu to explore the repository as an interactive graph. The graph starts empty: load the first 100 statements, find a resource with the search field in the top-left corner of the canvas (it lists the loaded nodes as you type, and its last choice adds the repository's resources that have exactly that text as a label; capitals count), or run a query in the query editor. “Add” in the toolbar (or the `A` key, or simply pasting on the page, or dropping a file on it) adds anything you type or paste to the graph: an IRI, a prefixed name such as `foaf:Person`, a list of them, statements in Turtle, N-Triples, N-Quads, TriG, JSON-LD, RDF/XML or any other RDF syntax (a snippet may use the repository's prefixes without declaring them), a SPARQL query, or a label (the resources that have exactly that label are added; capitals count, and the label is looked for as plain text and in your label languages); a line under the text says what will be added before you add it. The field starts as a single line, which is all one resource needs: type it and click “Add”, or press Ctrl+Enter (⌘+Enter on a Mac). Enter starts a new line, as in any text field; the field grows when you write, paste or drop more than one line and keeps that size until the dialog is closed. While you type one name or label, suggestions complete it from the defined prefixes and what you added before (pick with the arrow keys and Enter; ↑ in an empty field brings back earlier additions), and a line says what the repository has for it before you add it: the label, types and number of statements of a resource, or the resources that have the label. Statements that you paste or drop are first looked up in the repository, and the ones it has are added. A blank node in such a text (`_:b1`) is the text's own node, unless the repository has a blank node with the same ID, as it does when the text was exported from it. The dialog then asks first, in a table with a pair to a row: “In this text” the text's node, “In” the repository its node with that ID, and “In both” how many of the text's statements about the node the repository has. Point at a row to see both nodes statement by statement, with the statements both have ticked; click it to keep it there. Every pair starts ticked as the “Same node”: untick the ones that only share an ID by chance, then “Apply” reads the ticked nodes as the repository's nodes (as if the text had written `<_:b1>`) and goes on, and “Skip” goes on with every blank node as the text's own. The table shows fifty pairs at a time, and “Show the other …” brings the blank nodes without a namesake into it. Where no blank node of the text has a namesake, nothing is asked. If some are missing, the dialog says what it added and shows the rest (up to ten statements, more are counted by property). A switch says what happens to them: “Show them on the graph too”; left unticked, they are left out. Statements that are shown are drawn dashed, and so are the nodes that only they hold; the line under the graph offers “Remove them”, as does their entry in the load history, and a saved graph keeps the dashes. This writes nothing to the repository. A deployment can let the dialog upload such statements as well. That is off unless the deployment switches it on; “Statements the repository does not have, on the Graph page” has the switch and what to know before using it. With it there is a second switch under the first, “and upload them to” the repository, which is only possible together with showing them. Uploading changes the repository, so the dialog asks once more before it does; it is offered when the repository is writable and the Workbench shows its “Add RDF” page. Only the statements the repository does not have are uploaded, each to the graph the text puts it in; where **Labels, languages and graphs** has the page explore one named graph, statements the text puts in no graph are uploaded to that graph. A deployment can also switch off showing such statements; the dialog then offers what is left, and with neither it adds what the repository has and says how many statements it left out. A label nothing has offers the same words in other capitals to try. The pin in the corner keeps the dialog open after adding, for adding several things one by one. Resources are added with their links, statements are drawn as they are stated. Queries may be `CONSTRUCT` or `DESCRIBE` queries, or `SELECT` queries whose result columns name a `?source`, a `?predicate` and a `?target` (or `?s`, `?p`, `?o`). The other Workbench pages offer “Add to graph” as well: on a resource in Explore (the resource and its neighbours), on any IRI in a result table, on the results of a query on the Query page, and on the rows of the Types (instances of the type) and Graphs (statements of the named graph) pages; each confirms the addition in a notice with a “Go to graph” link, and what is added appears on the Graph page of the same repository the next time it opens, or straight away in a Graph page open in another tab. The graph, its layout, groups and selection are kept in the browser (per repository) and come back when the page is opened again; “Clear graph” empties it, and Undo brings it back.

Nodes are named by their labels. **Labels, languages and graphs** (in the query editor's panel) orders the languages and label predicates to prefer. Its **Label rules** name resources that have no single label: give a class (or leave it empty for every resource) and either a format that joins several predicates, such as `{foaf:givenName} {foaf:familyName}[ ({ex:born})]` (a predicate without a value is left out; a part in square brackets shows only when all of its predicates have values), or a SPARQL pattern that binds `?label` for `?resource`. The pattern is asked for one resource at a time, with `?resource` bound to it, so it can hold a subquery that aggregates, such as `{ SELECT ?resource (GROUP_CONCAT(?alias; separator=", ") AS ?label) WHERE { ?resource ex:alias ?alias } GROUP BY ?resource }`. While a rule is typed, the class field suggests classes (found by prefixed name, IRI or label): the ones among the first 100,000 `rdf:type` statements of the repository, and the ones of the resources on the graph; any other class can be typed. The format suggests the predicates the instances of that class have: at once in an empty format, and inside a `{` as its name is typed. The pencil next to a rule opens it in the same form to change it; **Save rule** puts the changed rule in its place. The rules are kept in the browser for the server and the user they were written for, and apply to every repository of that server; another user of the same browser has their own. A deployment can provide sets of such rules as label profiles (see “Label profiles for the Graph page”), which the same panel switches on or off for the repository.

Resources are drawn as nodes, coloured by RDF type, and the links between them as edges. Click a node to see its details (types, literal values and links, each link leading to the linked node); double-click it, or use “Expand” in the details, to load its neighbours. A number such as “+12” on a node says how many of its links are not loaded yet; click it, or expand the node again, to load the next ones. Literal values and `rdf:type` links are shown in the details rather than as nodes; “Values” draws them as nodes too. Click a link (or next to it) to see its statement: what the predicate means (its description, domain and range, how many statements use it), and a card for every resource that says something about the statement: RDF 1.2 reifiers (`<< s p o >>` and `{| … |}` annotations), classic `rdf:Statement` reifications, and statements that refer to the triple term `<<( s p o )>>`; each card can be added to the graph. “Add property to graph as a node” in the statement's card adds the predicate itself, as the resource it is, with what the repository says about it. The details of a node offer the same statement card for each of its values and links (“Statement: …”), which also works from the keyboard. A reifier, or a resource that refers to a triple term, is connected to the statement it is about by a dashed line to the middle of the statement's edge. Right-click or long-press a node for more actions, such as expanding a single relation or selecting neighbours; the type names under the graph select the nodes of a type. “Filters” narrows the selection by type and by the values of the nodes' properties, including values the repository has that are not loaded (they load in the background, are kept in the browser for an hour and load again after any change made through the Workbench): the counts always say how many nodes a choice would select, choices that would select nothing are left out, numbers and dates are filtered by a from–to range, and the active filters are listed as chips at the top of the panel. Open the query editor (“Query editor”) to change the query, or to hand it over to the Query page (“Open on the Query page”). The view menu beside “Query editor” (it shows the name of the current view, “Graph” at first) shows the same data as a triple table, cards, an adjacency matrix, a timeline, a map (of WKT points, and of `geo:lat`/`geo:long` or `schema:latitude`/`schema:longitude` values, also on a `schema:geo` node) or value charts (one numeric property at a time); while nodes are selected, these views show only the statements of the selection, and the triple table shows 500 rows at a time. “Tools” downloads the loaded statements as Turtle and the drawn graph as an SVG or PNG image; on a narrow screen it also holds undo, redo, “Values”, “Labels” and full screen, so that the toolbar stays one row. The “?” button near the end of the toolbar lists every mouse, touch and keyboard control.

The page is built for large graphs: 50,000 nodes and 200,000 links load in a few seconds and move smoothly. The zoom chooses how nodes are drawn: as cards when you are close enough to read them, and below 5% zoom as dots with labels, drawn by a WebGL renderer (cards return from 6.5%); a graph of more than 900 drawn nodes becomes dots below 20% already (cards return from 25%), so that not all of its cards are in view at once. A graph of 500 to 2,000 drawn nodes shows cards for the part in view, with straight links, list cards without rows and no “+N” counts; above 2,000 drawn nodes it stays dots at every zoom. Layout → Show communities, off to begin with, tints a region for each community (nodes with many links among themselves, found by the Leiden algorithm) that the drawing sets apart and names it after its node with the most links, behind cards and among dots alike in a graph of up to 5,000 nodes. Among the dots, links between communities are drawn fainter, and pointing at a region shows its links to the others. In a graph of up to 2,000 links, a link between two communities that has a short way round over other links is drawn along that way, so the long links gather on a few routes and none suggests a connection that is not there. The layout is computed in the background (“Arranging…” is shown meanwhile), and the stored copy takes about 12 MB of browser storage.

All queries are sent through the Workbench to the repository (`/repositories/<id>/graph`), so the credentials of the Workbench session apply and the browser never contacts the RDF4J Server directly. The page honours the `query-execution` feature of the Workbench policy (it answers HTTP 403 when disabled) and the `graph-max-query-length` init parameter of the Workbench servlet (default 150000 characters, HTTP 413 beyond it). Text added as RDF is read by the Workbench, not stored: `graph-max-document-length` caps it (default 1000000 characters). It is hidden like any other built-in page with `menu.item.graph.visible=false` or by leaving `graph` out of `menu.items`.

### Querying a Repository

Clicking on “Query” on the sidebar menu brings you to Workbench’s querying interface. Here, you may enter queries in the SPARQL language, save them for future access, and execute them against your repository.

If you have executed queries previously, the query text area will show the most recently executed query. If not, it will be pre-populated with a prefix header containing all the defined namespaces for the repository. The “Clear” button below the text area gives you the option to restore this pre-populated state for the currently selected query language.

The two other action buttons are “Save Query” and “Execute”:

- “Save Query” is only enabled when a name has been entered into the adjacent text field. Once clicked, your query is saved under the given name. An option to back out or overwrite is given if the name already exists. Saved queries are associated with the current repository and with the user you signed in as on the Connection page (the user name of the server credentials entered there). If the “Private” option is checked, then the saved query is visible only to that user. Private saving requires signing in: a query saved without a user is visible to, and can be changed by, everyone.
- “Execute” runs the query and streams its results into the result area below the editor, on the same page. Large results arrive in batches: the first batch is shown while the query is still counting, and “Load more” fetches the next batch. Values are clickable, and clicking on a value brings you to its “Explore” page. Similar display options are presented as the “Explore” page, as well.

#### Copying results

Query results, the sections of the Explore page and the previews of Export and Remove are the same table, and copy alike. Select rows and copy them: each row is a line with a tab between its values, written as the table shows them (`ex:Thing`, `Hello@en`, `2026-12-16^^xsd:date`; a datatype is copied where the table shows its tag). The Records layout copies a record as its title and a line for each name and each value, and the N-Quads layout copies the statements as N-Quads.

A result of up to 1,000 rows (fewer when it has more than four columns, and half as many in the Records layout) is an ordinary table, which the browser's own search finds in as well. A longer result draws only the rows in view. Select all and copy, and every row is copied all the same, up to 100,000 rows at once; for more than that, use “Download”. A notice at the bottom of the page says how many rows were copied. On a Workbench served over plain HTTP the browser can ask for the copy keys a second time, when the rows of a long result were not read yet; the notice says so.

#### Cancelling long-running queries

For an ordinary, non-transactional query, the Query page shows a Cancel action while the query runs; Cancel stops the query on the server and keeps the results that have already arrived. Running the query again, editing a query that is being explained, or leaving the page also cancels the running query or explanation. The streamed result ends with a completion or failure record, so the page knows when the query has finished; a result download cannot signal its completion to the page.

Cancellation identifiers are scoped to a repository. Clients do not need to supply an identifier for automatic cancellation; Server generates and registers one for the request. In a deployment with multiple RDF4J Server instances, a cancellation request that reaches an instance that does not own the query can return `404`, while cancellation of an active query on the owning instance returns `204`. Workbench retries failed cancellation requests a bounded number of times. When an HTTP-backed repository forwards cancellation to another RDF4J Server, a downstream failure is reported as `502` so the request can be retried instead of being acknowledged as successful.

For supported result formats, RDF4J Server and Workbench can flush one ASCII space approximately every second while evaluation is waiting for the first result. The probe uses the negotiated writer's response stream and stops before the first byte written by the serializer. XML declarations are omitted before probing when the selected XML writer supports that setting. The supported formats are SPARQL Results JSON and XML, JSON-LD, NDJSON-LD, RDF/JSON, Turtle, N3, TriG, N-Triples, N-Quads, RDF/XML, and TriX; RDF/XML and TriX require the actual XML writer to support omitting its processing instruction. See the [SPARQL Results JSON](https://www.w3.org/TR/sparql11-results-json/), [SPARQL Results XML](https://www.w3.org/TR/sparql11-results-xml/), [JSON-LD 1.1](https://www.w3.org/TR/json-ld11/), and [RDF 1.1 Turtle](https://www.w3.org/TR/turtle/) specifications for the relevant grammars.

Heartbeats are excluded for binary formats, CSV, TSV, XLSX, plain boolean responses, unknown formats, invalid requests, and `HEAD` responses. Proxy and TCP buffering can delay when a disconnected client is detected. The first heartbeat flush commits the response status and headers even when the serializer buffers ordinary bytes. Before that commitment, an evaluation or validation failure can use the normal HTTP error response. A failed response write triggers cancellation. After commitment, a query or evaluation failure terminates or invalidates the response body but does not necessarily invoke cancellation; the status may remain `200`, and the client must not treat an incomplete body as a successful empty result.

This cancellation and disconnect handling does not apply to transaction-bound queries. A transaction connection may own pending updates and other work, so closing it to stop one result could invalidate the entire transaction.

### Working with Saved Queries

Clicking “Saved queries” on the sidebar menu brings you to the Workbench’s interface for working with previously saved queries. All saved queries accessible to the current user are listed in alphabetical order by

- the user that saved them, then
- the query name

The query name is displayed as a clickable link that will execute the query, followed by 3 buttons:

- `Show`:	Toggles the display of the query metadata and query text. When the “Save Queries” page loads, this information is not showing to conserve screen real estate.
- `Edit`: 	Brings you to the query entry page, pre-populated with the query text.
- `Delete...`: Deletes the saved query, with a confirmation dialog provided for safety. Users may only delete their own queries or queries that were saved anonymously.

The query metadata fields, aside from query name and user, are:

- Query Language: SPARQL
- Include Inferred Statements: whether to use any inferencing defined on the repository to expand the result set
- Rows per page: How many results to display per page at first
- Shared: whether this query is visible to users other than the one that saved it, restricted to always be true for the “anonymous” user

Note that it is only possible to save queries as the present user. If you edit another user’s query and save it with the same query name, a new saved query will be created associated with your user name.

### Viewing all Triples and Exporting the Data

The “Export” link on the sidebar menu is convenient for bringing up a paged view of all quads in your triple store. As with other result views, resources are displayed as clickable links that bring you to that resource’s “Explore” page. In addition, it is possible to select from a number of serialization formats to download the entire contents of the triple store in:

- TriG
- BinaryRDF
- TriX
- N-Triples
- N-Quads
- N3
- RDF/XML
- RDF/JSON
- Turtle

## SHACL

NOTE: new in RDF4J 3.0

Workbench supports two SHACL wrapped stores.

 * memory-shacl
 * native-shacl

### Loading shapes

Shapes need to be loaded into the following context:

    <http://rdf4j.org/schema/rdf4j#SHACLShapeGraph>

<img src="../images/loadShapes.png" alt="Loading shapes" class="img-responsive"/>

This context is a hidden context that is only available through the following commands:

 * Add
 * Remove
 * Clear

To update your shapes you should first clear the shapes context and then add your shapes again.

### Retrieving shapes

There is no functionality in the user interface to retrieve the loaded shapes. Instead the loaded
shapes can be retrieved through the REST interface.

Assuming you are running the server and workbench locally, and the repository ID you
want to use is `1`, you can use the following URL to download your shapes as RDF-XML:
`http://localhost:8080/rdf4j-server/repositories/1/statements?context=%3Chttp%3A%2F%2Frdf4j.org%2Fschema%2Frdf4j%23SHACLShapeGraph%3E`

### Validation

All transactions are validated before being committed. A validation error when uploading data in
the workbench looks like this:

<img src="../images/shaclValidationError.png" alt="Validation error" class="img-responsive"/>

Your data will only be committed if it passes validation.

### Supported features and more info

For a list of supported features and more info on how to use SHACL - see [Programming with SHACL](/documentation/programming/shacl/).


## Federation

NOTE: since RDF4J 3.1

RDF4J integrates federation support using the [FedX engine](/documentation/programming/federation/).

A federation can be configured from the RDF4J Workbench UI by picking the federation members. Once configured it can be used to explore or query the data of the federation members as a virtually integrated graph.

![Create Federation](../images/createFederation.png)

See [Federation with FedX](/documentation/programming/federation/) for more information.
