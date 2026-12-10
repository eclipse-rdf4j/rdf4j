---
name: rdf4j-release-evidence
description: Verify which RDF4J releases shipped specific behavior, APIs, files, or data formats. Start with the final source tree of a published release tag and check artifacts or deployment records when the answer depends on distribution.
---

# RDF4J release evidence

Start with the final tree of a known upstream tag for a published release. When that tree answers a source-visible question, it is sufficient evidence. Compare the relevant versions and include maintenance lines or previews when they could change the answer.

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

Report the version, channel, tag and source path or artifact and entry, result, and any gaps. Apply the channel's support policy and published contracts separately from whether a version was exposed. If releases shipped formats A and C and B only existed in intermediate commits, verify A-to-C migration. Add B-to-C coverage when a supported distribution or published contract exposed B.
