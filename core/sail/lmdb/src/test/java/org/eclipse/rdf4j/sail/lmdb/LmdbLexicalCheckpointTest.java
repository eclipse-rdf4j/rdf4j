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
package org.eclipse.rdf4j.sail.lmdb;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.lwjgl.util.lmdb.LMDB.MDB_MAP_FULL;
import static org.lwjgl.util.lmdb.LMDB.MDB_SUCCESS;
import static org.lwjgl.util.lmdb.LMDB.mdb_txn_abort;

import java.io.File;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

import org.eclipse.rdf4j.common.transaction.IsolationLevels;
import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.Statement;
import org.eclipse.rdf4j.model.TripleTerm;
import org.eclipse.rdf4j.model.Value;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.model.impl.SimpleValueFactory;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.sail.base.SailDataset;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.junitpioneer.jupiter.SetSystemProperty;

/** Real capacity pressure, with publication faults at two distinct native boundaries. */
@Timeout(90)
class LmdbLexicalCheckpointTest {

	private static final String PROPERTY = "rdf4j.lmdb.experimental.lexicalCheckpoints";
	private static final ValueFactory VF = SimpleValueFactory.getInstance();
	private static final IRI P = VF.createIRI("urn:checkpoint:p");
	private static final IRI GRAPH = VF.createIRI("urn:checkpoint:graph");
	private static final TripleTerm INNER = VF.createTripleTerm(VF.createIRI("urn:old:inner"), P, VF.createLiteral("old"));
	private static final TripleTerm OUTER = VF.createTripleTerm(VF.createIRI("urn:old:outer"), P, INNER);
	private static final Set<Statement> SEED = Set.of(
			VF.createStatement(VF.createIRI("urn:old:1"), P, VF.createLiteral("one")),
			VF.createStatement(VF.createIRI("urn:old:2"), P, VF.createLiteral("two"), GRAPH),
			VF.createStatement(VF.createIRI("urn:old:3"), P, OUTER, GRAPH));

	// Short sample, then an expensive suffix. Its UTF-8 payload alone exceeds the entire initial dictionary.
	private static final int ROWS = 8192;
	private static final int LATE_TERM_BATCH = 128;
	private static final TripleTerm NEW_TERM = VF.createTripleTerm(VF.createIRI("urn:new:inner"), P,
			VF.createLiteral("not published"));
	private static final int FIRST_LARGE = ROWS - 96;
	private static final String LARGE = "雪".repeat(48 * 1024);

	private enum Cut {
		COMMIT, CHECKPOINT_MAP_FULL, BEFORE_FINAL_DICTIONARY, BEFORE_TRIPLE,
		TERM_BEFORE_FINAL_DICTIONARY, LATE_TERM_BEFORE_FINAL_DICTIONARY, REMOVE_BEFORE_FINAL_DICTIONARY
	}

	@Test
	@SetSystemProperty(key = PROPERTY, value = "false")
	void disabledControlNeedsRealStatementReplay(@TempDir File dir) throws Exception {
		exercise(dir, Cut.COMMIT, false);
	}

	@ParameterizedTest
	@EnumSource(Cut.class)
	@SetSystemProperty(key = PROPERTY, value = "true")
	void valueOnlyGrowthPreservesPublicationAndReaderIsolation(Cut cut, @TempDir File dir) throws Exception {
		exercise(dir, cut, true);
	}

	private static Statement row(int i) {
		return VF.createStatement(VF.createIRI("urn:skew:" + i), P, VF.createLiteral((i < FIRST_LARGE ? "s" : LARGE) + i));
	}

	private static LmdbStoreConfig config() {
		return new LmdbStoreConfig("spoc,posc").setTripleDBSize(64L << 20).setValueDBSize(10L << 20)
				.setAutoGrow(true).setMapGrowthReadDrainTimeoutMillis(0).setForceSync(true);
	}

	private static void exercise(File dir, Cut cut, boolean enabled) throws Exception {
		boolean lateTerm = cut == Cut.LATE_TERM_BEFORE_FINAL_DICTIONARY;
		Probe store = new Probe(dir, lateTerm ? config().setBulkOperationSize(LATE_TERM_BATCH) : config());
		SailRepository repository = new SailRepository(store);
		repository.init();
		Set<Statement> committed = new HashSet<>(SEED);
		boolean publish = cut == Cut.COMMIT || cut == Cut.CHECKPOINT_MAP_FULL;
		try {
			try (var writer = repository.getConnection()) {
				writer.begin(IsolationLevels.SERIALIZABLE);
				writer.add(SEED);
				writer.commit();
			}
			LmdbSailStore backing = store.getBackingStore();
			ValueStore values = backing.valueStore();
			TripleStore triples = backing.getTripleStore();
			long tripleBefore = triples.getNativeCommitGeneration();
			long replaysBefore = backing.growthMetricsSnapshot().statementReplays();
			long originalValues = values.mapSizeBytes();
			long originalTriples = triples.mapSizeBytes();
			boolean term = cut == Cut.TERM_BEFORE_FINAL_DICTIONARY;
			boolean remove = cut == Cut.REMOVE_BEFORE_FINAL_DICTIONARY;
			try (SailDataset pinned = backing.getExplicitSailSource().dataset(IsolationLevels.SNAPSHOT);
					var rows = pinned.getStatements(null, P, null);
					var writer = repository.getConnection()) {
				assertTrue(rows.hasNext());
				Statement escaped = rows.next();
				writer.begin(IsolationLevels.SERIALIZABLE);
				if (remove) {
					writer.remove(VF.createIRI("urn:old:1"), P, VF.createLiteral("one"));
				}
				if (term) {
					writer.add(VF.createIRI("urn:new:owner"), P, NEW_TERM, GRAPH);
				}
				for (int i = 0; i < ROWS; i++) {
					writer.add(row(i));
				}
				if (lateTerm) {
					// The term is in its own cheap batch. The next batch must require a new reservation
					// after that term has already been written to the native dictionary transaction.
					writer.add(VF.createIRI("urn:new:owner"), P, NEW_TERM, GRAPH);
					for (int i = 1; i < LATE_TERM_BATCH; i++) {
						writer.add(VF.createIRI("urn:gap:" + i), P, VF.createLiteral("gap" + i));
					}
					String larger = LARGE.repeat(2);
					for (int i = 0; i < LATE_TERM_BATCH; i++) {
						writer.add(VF.createIRI("urn:pressure:" + i), P, VF.createLiteral(larger + i));
					}
				}
				writer.prepare();
				store.failCheckpoint = cut == Cut.CHECKPOINT_MAP_FULL;
				IllegalStateException injected = new IllegalStateException("injected " + cut);
				store.beforeFinalDictionary = () -> {
					store.reachedFinal = true;
					if (term || lateTerm || remove || cut == Cut.BEFORE_FINAL_DICTIONARY) {
						throw injected;
					}
				};
				if (cut == Cut.BEFORE_TRIPLE) {
					triples.beforePhysicalCommitForTest = () -> {
						throw injected;
					};
				}
				try {
					if (publish) {
						writer.commit();
					} else {
						Throwable failure = assertThrows(RuntimeException.class, writer::commit);
						while (failure != injected && failure.getCause() != null) {
							failure = failure.getCause();
						}
						assertSame(injected, failure);
					}
				} finally {
					triples.beforePhysicalCommitForTest = null;
					store.beforeFinalDictionary = null;
					if (writer.isActive()) {
						writer.rollback();
					}
				}

				assertTrue(values.mapSizeBytes() > originalValues);
				assertEquals(originalTriples, triples.mapSizeBytes());
				assertEquals(publish ? 1 : 0, triples.getNativeCommitGeneration() - tripleBefore);
				long replays = backing.growthMetricsSnapshot().statementReplays() - replaysBefore;
				if (cut == Cut.CHECKPOINT_MAP_FULL) {
					assertTrue(store.failedCheckpoint, "the native checkpoint must consume the injected failure");
					assertTrue(replays > 0, "a failed native commit must fall back to certified statement replay");
				} else if (lateTerm) {
					assertTrue(store.checkpointsBeforeTerm > 0, "lexical prefix must checkpoint first");
					assertTrue(replays > 0 && store.termAttempts >= 2, "must replay after writing the term");
					assertEquals(store.checkpointsBeforeTerm, store.earlyCommits, "term must not be checkpointed");
				} else if (enabled && !term && !remove) {
					assertTrue(store.earlyCommits > 0, "must exercise a real dictionary checkpoint");
					assertEquals(0, replays, "dictionary-only growth must not rewind the statement stream");
				} else {
					assertEquals(0, store.earlyCommits, "unsafe or disabled writer must not checkpoint");
					if (!remove) {
						assertTrue(replays > 0, "fallback must exercise actual statement replay");
					}
				}
				Set<Statement> remaining = new HashSet<>(SEED);
				assertTrue(remaining.remove(escaped));
				while (rows.hasNext()) {
					assertTrue(remaining.remove(rows.next()), "old reader saw a changed or repeated quad");
				}
				assertTrue(remaining.isEmpty());
				assertEquals(SEED.size(), pinned.getStatementCount(null, P, null));
				var conflict = assertThrows(LmdbSailStore.MapResizeConflictException.class,
						() -> pinned.getTriples(null, null, null));
				assertEquals(LmdbSailStore.MapResizeKind.VALUE_STORE, conflict.kind());
			}
			if (publish) {
				for (int i = 0; i < ROWS; i++) {
					committed.add(row(i));
				}
			}
			verify(repository, committed);
		} finally {
			repository.shutDown();
		}

		SailRepository reopened = new SailRepository(new LmdbStore(dir, config()));
		reopened.init();
		try {
			verify(reopened, committed);
			if (!publish) {
				// Reuse values on both sides of the checkpoint and allocate new IDs after abort.
				Set<Statement> retry = Set.of(row(0), row(FIRST_LARGE), row(ROWS - 1),
						VF.createStatement(VF.createIRI("urn:new:recovery"), P, VF.createLiteral("recovery"), GRAPH));
				try (var writer = reopened.getConnection()) {
					writer.begin(IsolationLevels.SERIALIZABLE);
					writer.add(retry);
					writer.commit();
				}
				committed.addAll(retry);
				verify(reopened, committed);
			}
		} finally {
			reopened.shutDown();
		}
	}

	private static void verify(SailRepository repository, Set<Statement> expected) throws Exception {
		Set<Statement> missing = new HashSet<>(expected);
		LmdbStore store = (LmdbStore) repository.getSail();
		try (SailDataset fresh = store.getBackingStore().getExplicitSailSource().dataset(IsolationLevels.SNAPSHOT);
				var rows = fresh.getStatements(null, null, null);
				var terms = fresh.getTriples(null, null, null)) {
			while (rows.hasNext()) {
				assertTrue(missing.remove(rows.next()), "unexpected, changed or duplicate quad");
			}
			assertTrue(missing.isEmpty(), "missing committed quad");
			Set<TripleTerm> oldTerms = new HashSet<>(Set.of(INNER, OUTER));
			while (terms.hasNext()) {
				assertTrue(oldTerms.remove(terms.next()), "unexpected or repeated RDF-star term");
			}
			assertTrue(oldTerms.isEmpty(), "nested term lost");
		}
	}

	private static final class Probe extends LmdbStore {
		private volatile Runnable beforeFinalDictionary;
		private volatile long earlyCommits;
		private volatile boolean reachedFinal;
		private volatile boolean failCheckpoint;
		private volatile boolean failedCheckpoint;

		private volatile long checkpointsBeforeTerm;
		private volatile int termAttempts;

		private Probe(File dir, LmdbStoreConfig config) {
			super(dir, config);
		}

		@Override
		LmdbSailStore createBackingStore(File dir, StoreProperties properties, LmdbStoreConfig config,
				boolean sketchEnabled) throws IOException {
			return new LmdbSailStore(dir, properties, config, sketchEnabled,
					(d, props, cfg) -> new ValueStore(d, props, cfg) {
						@Override
						void storeValues(Value[] values, long[] ids, int count) throws IOException {
							super.storeValues(values, ids, count);
							for (int i = 0; i < count; i++) {
								if (NEW_TERM.equals(values[i])) {
									if (termAttempts == 0) {
										checkpointsBeforeTerm = earlyCommits;
									}
									termAttempts++;
									break;
								}
							}
						}

						@Override
						int commitWriteTransaction(long transaction) {
							WriterTransaction owner = WriterTransaction.current();
							if (beforeFinalDictionary == null || reachedFinal || owner == null
									|| owner.replayDecision == null || !owner.replayDecision.frozenReplay) {
								return super.commitWriteTransaction(transaction);
							}
							if (failCheckpoint && !failedCheckpoint) {
								// Like mdb_txn_commit, an unsuccessful native commit consumes its handle.
								mdb_txn_abort(transaction);
								failedCheckpoint = true;
								return MDB_MAP_FULL;
							}
							int result = super.commitWriteTransaction(transaction);
							if (result == MDB_SUCCESS) {
								earlyCommits++;
							}
							return result;
						}

						@Override
						void commitIfChanged() throws IOException {
							Runnable hook = beforeFinalDictionary;
							if (hook != null) {
								hook.run();
							}
							super.commitIfChanged();
						}
					}, TripleStore::new);
		}
	}
}
