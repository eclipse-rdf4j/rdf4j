---
name: rdf4j-release-evidence
description: Verify which RDF4J releases shipped specific behavior, APIs, files, or data formats. Use only official releases as compatibility baselines. Public milestones are feedback builds.
---

# RDF4J release evidence

## Compatibility policy

Only official RDF4J releases establish compatibility baselines. RDF4J publishes milestones such as `6.2.0-M1`, `6.2.0-M2` and `6.2.0-M3` to get early user feedback. They are not official releases, even when available on Maven Central. Later milestones and official releases may change or remove features without preserving compatibility with earlier milestones.

When deciding what to preserve or migrate, compare the relevant official releases directly. If an official release wrote format A, a milestone wrote B and the next release writes C, test A to C. Skip B-specific readers, migrations and compatibility tests unless B also shipped in an official release or an independent published specification requires that behavior.

## Verify what shipped

Start with the final tree of a known upstream tag for an official release. When that tree answers a source-visible question, it is sufficient evidence. Check relevant maintenance lines. If investigating a report from a milestone, identify that build separately from the official release baseline.

```sh
git grep -n -F -e 'stringValue()' refs/tags/5.1.3 -- core/model-api/src/main/java/org/eclipse/rdf4j/model/Value.java
git show refs/tags/5.1.3:core/model-api/src/main/java/org/eclipse/rdf4j/model/Value.java
```

A missing path or literal applies to the tree and search scope you checked. If code may have moved, search the tag across modules. For example, `Value.java` is under `core/model/` in 3.1.4 and `core/model-api/` in 5.1.3.

```sh
git ls-tree -r --name-only refs/tags/3.1.4 | rg '/org/eclipse/rdf4j/model/Value.java$'
```

Use `git log -S` and `git tag --contains` to find candidates, then inspect their final trees. A tag can contain both an introducing commit and its revert or replacement. A backport can ship equivalent behavior under a different commit.

Check release announcements, registry publication, or deployment records if the tag's connection to a published release is uncertain. Inspect the actual distribution when the answer depends on generated, excluded, or packaged content, build or deployment configuration, or runtime behavior that the source cannot establish. Follow applicable published contracts.

From the repo root, use the helper when you need Maven Central archive evidence.

```sh
python3 scripts/rdf4j-release-evidence.py --artifact rdf4j-http-server --version 5.1.3 --archive war --entry WEB-INF/web.xml
```

Use `--archive sources` (the default), `jar`, or `war` and the exact archive entry. `--contains` checks a case-sensitive UTF-8 literal. `--source-path` derives sources-JAR coordinates from the current checkout. After a module move, check the release POM and pass the historical artifact and entry explicitly. Use `--list-versions` with an artifact for registry metadata, or repeat `--version` with exact versions or quoted globs to bound downloads. Without a version selector, archive inspection checks all listed versions. A missing entry leaves a literal check incomplete. `--json` provides structured results.

Inspect nested archives separately and use `javap -classpath <released.jar> <class>` for compiled signatures. For SDK and onejar releases, see the [RDF4J download catalog](https://rdf4j.org/download/). For previews, snapshots, and deployed services, use the relevant channel's artifacts or records.

Report the version, channel, tag and source path or artifact and entry, result, and any gaps. Keep any evidence about intermediate commits or milestone builds separate from the compatibility decision.
