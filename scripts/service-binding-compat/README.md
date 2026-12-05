# SPARQLRepository SERVICE binding wire comparison

This probe calls `prepareTupleQuery`, `setBinding` and `evaluate` on a real
SPARQLRepository. A loopback HTTP server captures the actual SPARQL sent by
the client and returns an empty tuple result. The probe independently parses
each captured query using the RDF4J version under test. It does not execute
the query at a federated endpoint or infer server-side results.

The fixtures cover a Stardog-style opaque SERVICE, hidden and explicit
projections, shared variables, BIND, FILTER and BOUND, local VALUES, OPTIONAL,
UNION, subselects, nested and SILENT SERVICE, a variable selector, a zero-or-more
path, non-variable text, and typed and language-tagged literal transport.

From the repository root, with JDK 25 and Maven:

```sh
mvn -pl core/repository/sparql -am -DskipTests install
cd scripts/service-binding-compat
for version in 6.1.0 6.2.0-SNAPSHOT; do
  cpfile=$(mktemp)
  mvn -q -Drdf4j="$version" -Dmdep.outputFile="$cpfile" \
    org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
  java -cp "$(cat "$cpfile")" ServiceBindingProbe.java >"$version.actual.tsv"
  rm -f "$cpfile"
done
diff -u 6.1.0.tsv 6.1.0.actual.tsv
diff -u main.tsv 6.2.0-SNAPSHOT.actual.tsv
```

The recorded main baseline was `3fc26d841ded2e3fed02885ff85fd4151aedd6ec`;
the 6.1.0 release tag was `46a2d41ab16fead609884ee655e26e6baa1ce325`.
The baseline outputs are deliberately distinct. `sent; INVALID` means the
client issued the request but RDF4J's parser rejected the captured text;
an exception with no query means serialization stopped before HTTP.

## What the comparison establishes

- The Stardog-shaped bound input is a literal at the call site in 6.1.0 and a
  variable plus a singleton in-service VALUES on main. The inline-literal
  control is unchanged. Neither control establishes live Stardog behavior.
- 6.1.0 sends malformed text in the BOUND, VALUES-column and quoted-text
  cases. Main sends parseable text in all three and leaves the quoted text
  and comment intact.
- Main rejects the tested nested SELECT before sending, while the tested
  nested SERVICE gets its mapping at the inner boundary. Main places the
  OPTIONAL mapping inside the optional arm rather than supplying the
  projected variable as an unconditional constant.
- A narrow compatibility option should address positional SERVICE inputs
  without restoring 6.1.0's global replacement, especially for path endpoints,
  SILENT, local declarations, or scope boundaries.

## Legacy opt-in on the candidate

After building the candidate, run a separate JVM with the property set:

```sh
cpfile=$(mktemp)
mvn -q -Drdf4j=6.2.0-SNAPSHOT -Dmdep.outputFile="$cpfile" \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath
java -Drdf4j.sparql.service.legacyBindingSubstitution=true \
  -cp "$(cat "$cpfile")" ServiceBindingProbe.java > legacy.actual.tsv
rm -f "$cpfile"
diff -u legacy.tsv legacy.actual.tsv
```

The Stardog request should match 6.1.0 exactly. For the BOUND, optional,
nested, path, selector and explicitly projected cases, the option should
retain the main baseline rather than restore historical text replacement.
