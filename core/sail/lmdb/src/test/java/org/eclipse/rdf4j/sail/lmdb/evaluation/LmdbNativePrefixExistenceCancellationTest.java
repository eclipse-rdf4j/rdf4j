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
package org.eclipse.rdf4j.sail.lmdb.evaluation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.NativeQuerySourceAccess;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.eclipse.rdf4j.sail.lmdb.evaluation.codegen.KernelQueryCancelledException;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class LmdbNativePrefixExistenceCancellationTest {

	@ParameterizedTest
	@ValueSource(booleans = { true, false })
	@Timeout(30)
	void prefixExistenceChecksCancellationPublishedWhileWaitingForGeneration(boolean matching,
			@TempDir Path dataDir) throws Exception {
		LmdbStore store = new LmdbStore(dataDir.toFile(), new LmdbStoreConfig("spoc").setAutoGrow(false)
				.setDirectAdjacencyEnabled(false));
		SailRepository repository = new SailRepository(store);
		repository.init();
		try {
			var vf = repository.getValueFactory();
			var subject = vf.createIRI("urn:test:subject");
			var other = vf.createIRI("urn:test:other");
			var predicate = vf.createIRI("urn:test:predicate");
			var otherPredicate = vf.createIRI("urn:test:other-predicate");
			try (var connection = repository.getConnection()) {
				connection.add(subject, predicate, subject);
				connection.add(other, otherPredicate, subject);
			}
			try (var dataset = NativeQuerySourceAccess.openExplicitDataset(store)) {
				var target = matching ? subject : other;
				assertEquals(matching, dataset.hasStatements(target, predicate, null));
				Field field = dataset.getClass().getDeclaredField("txn");
				field.setAccessible(true);
				Object txn = field.get(dataset);
				NativeCancellationToken owner = new NativeCancellationToken();
				CountDownLatch started = new CountDownLatch(1);
				FutureTask<Boolean> result = new FutureTask<>(() -> {
					try (var scope = owner.enter()) {
						started.countDown();
						return dataset.hasStatements(target, predicate, null);
					}
				});
				Thread worker = new Thread(result, "prefix-existence-cancellation");
				try {
					synchronized (txn) {
						worker.start();
						assertTrue(started.await(5, TimeUnit.SECONDS));
						// Stop only after hasTriples has passed its initial checkpoint and reached generation
						// admission.
						long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
						while (!blockedSelectingGeneration(worker) && System.nanoTime() < deadline) {
							Thread.sleep(1);
						}
						assertTrue(blockedSelectingGeneration(worker), "prefix lookup must wait for the transaction");
						owner.requestCancellation();
					}
					ExecutionException failure = assertThrows(ExecutionException.class,
							() -> result.get(5, TimeUnit.SECONDS));
					KernelQueryCancelledException cancelled = assertInstanceOf(KernelQueryCancelledException.class,
							failure.getCause());
					assertSame(owner, cancelled.origin());
				} finally {
					worker.join(TimeUnit.SECONDS.toMillis(5));
					assertTrue(!worker.isAlive(), "lookup worker must finish before closing its dataset");
				}
				// The terminal stop belongs to that owner, not the reader's next probe.
				assertEquals(matching, dataset.hasStatements(target, predicate, null));
			}
		} finally {
			repository.shutDown();
		}
	}

	private static boolean blockedSelectingGeneration(Thread worker) {
		return worker.getState() == Thread.State.BLOCKED && Arrays.stream(worker.getStackTrace())
				.anyMatch(frame -> frame.getClassName().equals("org.eclipse.rdf4j.sail.lmdb.TripleStore")
						&& frame.getMethodName().equals("withGeneration"));
	}
}
