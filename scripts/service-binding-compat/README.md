# SPARQLRepository SERVICE binding compatibility

`ServiceBindingProbe.java` calls `prepareTupleQuery`, `setBinding` and `evaluate`
on a real `SPARQLRepository`. A loopback endpoint captures the outgoing query,
returns an empty result, and lets the probe parse the captured text. This records
wire behavior; it does not establish query results or vendor execution.

`6.1.0.tsv` records historical substitution, `main.tsv` records default scoped
transport, and `legacy.tsv` records the opt-in. `sent; INVALID` means a request
was sent but failed parsing; an exception without a request means transport
stopped before HTTP. The original comparison used 6.1.0 tag
`46a2d41ab16fead609884ee655e26e6baa1ce325` and default baseline
`3fc26d841ded2e3fed02885ff85fd4151aedd6ec`.

## Behavior and intentional differences from 6.1.0

Start a fresh client JVM with
`-Drdf4j.sparql.service.legacyBindingSubstitution=true`. The property is read
once at rewriter initialization and supports SELECT, ASK, CONSTRUCT and DESCRIBE.
It inlines IRI/literal reads throughout SERVICE bodies, including nested SERVICE,
OPTIONAL, SILENT, UNION, expressions and path endpoints. Resource positions,
including bound SERVICE selectors, require IRIs.

Service-only variables disappear from SELECT *; explicit projections return
their constants even after an OPTIONAL miss or SILENT failure. Bound selectors
become fixed IRIs, deliberately restoring historical invocation behavior, which
can change request count and blank-node sharing. Path substitution can change
matching behavior. Caller-produced variables retain scoped transport; related
scalar caller reads and CONSTRUCT/DESCRIBE result references receive constants
when their SERVICE-only producers are removed.

Token-aware rewriting preserves comments and quoted/IRI text. Term escaping,
IRI/language validation and blank-node safeguards remain. VALUES columns,
BIND targets and aliases stay declarations; original local VALUES conflicts
still reject. BOUND of a supplied input becomes true, not malformed syntax.
Unrelated caller rewrites stay unchanged. Remaining caller combinations without
an assured producer can still reject, such as a binding also confined to a
caller OPTIONAL. Global textual replacement outside SERVICE remains excluded.

## Automated regression layers

From the repository root, using JDK 25 and Maven:

```sh
mvn -B -ntp -Dmaven.repo.local=.m2_repo -Pquick -DskipTests \
  -pl core/queryparser/sparql,core/repository/sparql,core/sail/memory -am install
mvn -B -ntp -Dmaven.repo.local=.m2_repo \
  -pl core/queryparser/sparql,core/repository/sparql,core/sail/memory \
  '-Dtest=LegacyServiceBinding*Test' \
  -Dsurefire.failIfNoSpecifiedTests=false test
```

The install builds dependencies with tests skipped; the test command runs only
the selected modules and classes. Add `-o` once dependencies are cached.

1. `LegacyServiceBindingSwitchTest` (`core/repository/sparql`) launches separate
   JVMs with the property absent and enabled. Real SPARQLRepository requests
   prove default scoped VALUES versus opted-in literals for the same Stardog-shaped
   query, including nested SERVICE. No boolean is passed directly to the rewriter.
2. `LegacyServiceBindingBehaviorTest` (`core/sail/memory`) runs in an isolated
   enabled JVM against actual MemoryStore-backed HTTP endpoints. It verifies
   requests at depths 1–3, shared bindings, projections and SELECT * columns,
   caller scalar reads, OPTIONAL, SILENT failure, selectors and safe serialization,
   together with actual rows. `LegacyServiceBindingSubstitutionTest` and
   `LegacyServiceBindingCompatibilityTest` (`core/queryparser/sparql`) automate
   the historical wire cases and add syntax, validation and scope checks.

## Regenerate the wire comparison

After the install above, run each mode in a fresh JVM:

```sh
compat_repo="$PWD/.m2_repo"
cd scripts/service-binding-compat
for version in 6.1.0 6.2.0-SNAPSHOT; do
  mvn -B -ntp -Dmaven.repo.local="$compat_repo" -Drdf4j="$version" \
    -Dmdep.outputFile="$version.classpath" \
    org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
  java -cp "$(cat "$version.classpath")" ServiceBindingProbe.java > "$version.actual.tsv"
done
java -Drdf4j.sparql.service.legacyBindingSubstitution=true \
  -cp "$(cat 6.2.0-SNAPSHOT.classpath)" ServiceBindingProbe.java > legacy.actual.tsv
diff -u 6.1.0.tsv 6.1.0.actual.tsv
diff -u main.tsv 6.2.0-SNAPSHOT.actual.tsv
diff -u legacy.tsv legacy.actual.tsv
```

## Andreas' Stardog smoke test

Run the original application query and bindings against the same Stardog data
in three separate JVMs: RDF4J 6.1.0, the candidate with the property unset, and
the candidate with the property enabled. Capture the request, success/failure,
row values, row count and result columns for each run. Confirm that the opt-in
puts the supplied literal directly in the custom operator's triple, including
any nested SERVICE, and that the original query executes with the expected
results. Check projection differences against the rules above. A passing loopback
capture cannot replace this vendor test, and does not imply that Stardog rejects
all variable inputs to its text-search operators.
