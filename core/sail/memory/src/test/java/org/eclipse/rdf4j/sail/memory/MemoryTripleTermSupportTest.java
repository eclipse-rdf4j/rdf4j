/*******************************************************************************
 * Copyright (c) 2020 Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
package org.eclipse.rdf4j.sail.memory;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.File;

import org.eclipse.rdf4j.common.transaction.IsolationLevels;
import org.eclipse.rdf4j.repository.Repository;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.testsuite.repository.TripleTermSupportTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * @author jeen
 */
public class MemoryTripleTermSupportTest extends TripleTermSupportTest {

	@TempDir
	File tempDir;

	@Override
	protected Repository createRepository() {
		return new SailRepository(new MemoryStore(tempDir));
	}

	@Test
	void exactTripleTermLookupRespectsSnapshotAndNestedOccurrences() {
		var repository = (SailRepository) testCon.getRepository();
		var store = (MemoryStore) repository.getSail();
		var vf = repository.getValueFactory();
		var claim = vf.createIRI("urn:claim");
		var predicate = vf.createIRI("urn:predicate");
		var term = vf.createTripleTerm(vf.createIRI("urn:subject"), predicate, vf.createLiteral("object"));
		var enclosing = vf.createTripleTerm(claim, predicate, term);
		testCon.add(claim, predicate, term);

		try (var source = store.getSailStore().getExplicitSailSource();
				var old = source.dataset(IsolationLevels.SNAPSHOT_READ)) {
			testCon.remove(claim, predicate, term);
			try (var current = source.dataset(IsolationLevels.SNAPSHOT_READ);
					var matches = current.getTriples(term.getSubject(), term.getPredicate(), term.getObject())) {
				assertThat(matches.hasNext()).isFalse();
			}

			testCon.add(claim, predicate, enclosing);
			try (var current = source.dataset(IsolationLevels.SNAPSHOT_READ);
					var oldMatches = old.getTriples(term.getSubject(), term.getPredicate(), term.getObject());
					var currentMatches = current.getTriples(term.getSubject(), term.getPredicate(), term.getObject())) {
				assertThat(oldMatches.next()).isEqualTo(term);
				assertThat(oldMatches.hasNext()).isFalse();
				assertThat(currentMatches.next()).isEqualTo(term);
				assertThat(currentMatches.hasNext()).isFalse();
			}
		}
	}

}
