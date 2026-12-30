/*******************************************************************************
 * Copyright (c) 2026 Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
package org.eclipse.rdf4j.query.algebra;

import static org.junit.jupiter.api.Assertions.*;

import java.util.*;

import org.eclipse.rdf4j.model.impl.SimpleValueFactory;
import org.eclipse.rdf4j.query.BindingSet;
import org.eclipse.rdf4j.query.impl.MapBindingSet;
import org.junit.jupiter.api.Test;

class BindingSetAssignmentPreparedSubsetTest {
	private static MapBindingSet row(String value) {
		var r = new MapBindingSet();
		r.setBinding("p", SimpleValueFactory.getInstance().createLiteral(value));
		return r;
	}

	@Test
	void orderedOwnedSelectionReusesExactRowsAndRetainsBagAndUndef() {
		var a = new BindingSetAssignment();
		a.setDeclaredBindingNames(Set.of("p", "missing"));
		var original = BindingSetAssignment.snapshotBindingSets(
				List.of(row("a"), row("b"), row("b"), new MapBindingSet()));
		a.setBindingSets(original);
		var selection = new ArrayList<BindingSet>(original.subList(1, 4));
		a.restrictBindingSets(selection);
		selection.clear();
		var it = a.getBindingSets().iterator();
		assertSame(original.get(1), it.next());
		assertSame(original.get(2), it.next());
		assertSame(original.get(3), it.next());
		assertFalse(it.hasNext());
		assertTrue(a.isRestricted());
		assertEquals(Set.of("p", "missing"), a.getDeclaredBindingNames());
		assertThrows(UnsupportedOperationException.class, () -> original.get(1).getBindingNames().clear());
	}

	@Test
	void foreignMutableButEqualReorderedAndRepeatedRowsDoNotLeakThroughTheFastPath() {
		var a = new BindingSetAssignment();
		var original = BindingSetAssignment.snapshotBindingSets(List.of(row("a"), row("b")));
		a.setBindingSets(original);
		var foreign = row("a");
		var selection = new ArrayList<BindingSet>(List.of(original.get(1), foreign, original.get(0), original.get(0)));
		a.restrictBindingSets(selection);
		selection.clear();
		foreign.setBinding("p", SimpleValueFactory.getInstance().createLiteral("changed"));
		var labels = new ArrayList<String>();
		a.getBindingSets().forEach(r -> labels.add(r.getValue("p").stringValue()));
		assertEquals(List.of("b", "a", "a", "a"), labels);
	}

	@Test
	void externallyOwnedRepeatableRowsAreStillDetached() {
		var a = new BindingSetAssignment();
		var foreign = row("same");
		a.setBindingSets(List.of(foreign, row("other")));
		a.restrictBindingSets(List.of(foreign));
		foreign.setBinding("p", SimpleValueFactory.getInstance().createLiteral("changed"));
		assertEquals("same", a.getBindingSets().iterator().next().getValue("p").stringValue());
	}

	@Test
	void filteredImmutableColumnFactsMatchSparseDenseAndUndefBags() {
		var names = List.of("x", "y", "z");
		var header = Set.copyOf(names);
		var value = SimpleValueFactory.getInstance().createLiteral("v");
		for (int shape = 0; shape < 512; shape++) {
			for (boolean explicitNull : List.of(false, true)) {
				var source = new ArrayList<BindingSet>();
				for (int row = 0; row < 3; row++) {
					int mask = (shape >>> (3 * row)) & 7;
					var map = new MapBindingSet();
					var cells = new ArrayList<org.eclipse.rdf4j.model.Value>();
					for (int c = 0; c < 3; c++) {
						boolean bound = (mask & (1 << c)) != 0;
						if (bound) {
							map.setBinding(names.get(c), value);
						}
						cells.add(bound ? value : null);
					}
					source.add(explicitNull ? new org.eclipse.rdf4j.query.impl.ListBindingSet(names, cells) : map);
				}
				var original = BindingSetAssignment.snapshotBindingSets(source);
				for (int selected = 0; selected < 8; selected++) {
					var node = new BindingSetAssignment();
					node.setDeclaredBindingNames(header);
					node.setBindingSets(original);
					node.getAssuredBindingNames();
					node.getPossibleBindingNames();
					var kept = new ArrayList<BindingSet>();
					var possible = new HashSet<String>();
					var assured = new HashSet<>(header);
					for (int row = 0; row < 3; row++) {
						if ((selected & (1 << row)) == 0) {
							continue;
						}
						kept.add(original.get(row));
						for (String name : names) {
							if (original.get(row).getValue(name) == null) {
								assured.remove(name);
							} else {
								possible.add(name);
							}
						}
					}
					node.restrictBindingSets(kept);
					assertEquals(header, node.getDeclaredBindingNames());
					assertEquals(assured, node.getAssuredBindingNames());
					assertEquals(possible, node.getPossibleBindingNames());
				}
			}
		}
	}
}
