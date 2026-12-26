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
package org.eclipse.rdf4j.repository.http;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.eclipse.rdf4j.http.client.QueryRequestContext;
import org.eclipse.rdf4j.query.AbstractTupleQueryResultHandler;
import org.eclipse.rdf4j.query.TupleQueryResult;
import org.eclipse.rdf4j.repository.RepositoryConnection;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

/**
 * An incoming query can open several concurrent requests to the same remote repository (for example one per SERVICE
 * clause). The remote rejects a query request id that is already active, so each outgoing request needs its own id,
 * while cancelling the incoming query must still reach all of them.
 */
public class HTTPRepositoryQueryRequestIdTest {

	private static final String RESULT = "<?xml version='1.0'?><sparql xmlns='http://www.w3.org/2005/sparql-results#'>"
			+ "<head><variable name='s'/></head><results><result><binding name='s'><uri>urn:s</uri></binding>"
			+ "</result></results></sparql>";

	private HttpServer server;
	private HTTPRepository repository;
	private final List<String> queryIds = new CopyOnWriteArrayList<>();
	private final List<String> cancelledIds = new CopyOnWriteArrayList<>();
	private final Set<String> activeIds = ConcurrentHashMap.newKeySet();

	@BeforeEach
	public void setUp() throws IOException {
		server = HttpServer.create(new InetSocketAddress("localhost", 0), 0);
		server.createContext("/", this::handle);
		server.start();
		repository = new HTTPRepository("http://localhost:" + server.getAddress().getPort() + "/repositories/repo");
		repository.init();
	}

	@AfterEach
	public void tearDown() {
		repository.shutDown();
		server.stop(0);
	}

	@Test
	public void concurrentQueriesOfOneIncomingQueryUseDistinctRequestIds() {
		try (QueryRequestContext.Activation ignored = QueryRequestContext.activate("incoming");
				RepositoryConnection first = repository.getConnection();
				RepositoryConnection second = repository.getConnection();
				TupleQueryResult r1 = first.prepareTupleQuery("select * { ?s ?p ?o }").evaluate();
				TupleQueryResult r2 = second.prepareTupleQuery("select * { ?s ?p ?o }").evaluate()) {
			assertThat(r1.hasNext()).isTrue();
			assertThat(r2.hasNext()).isTrue();
		}

		assertThat(queryIds).hasSize(2).doesNotHaveDuplicates().allMatch(id -> id.startsWith("incoming"));
	}

	@Test
	public void cancellingTheIncomingQueryCancelsItsOutgoingRequests() throws Exception {
		CountDownLatch sent = new CountDownLatch(1);
		CountDownLatch release = new CountDownLatch(1);
		Thread evaluation = new Thread(() -> {
			try (QueryRequestContext.Activation ignored = QueryRequestContext.activate("incoming");
					RepositoryConnection connection = repository.getConnection()) {
				connection.prepareTupleQuery("select * { ?s ?p ?o }").evaluate(new AbstractTupleQueryResultHandler() {
					@Override
					public void handleSolution(org.eclipse.rdf4j.query.BindingSet bindingSet) {
						sent.countDown();
						try {
							release.await(10, TimeUnit.SECONDS);
						} catch (InterruptedException e) {
							Thread.currentThread().interrupt();
						}
					}
				});
			}
		});
		evaluation.start();
		try {
			assertThat(sent.await(10, TimeUnit.SECONDS)).isTrue();

			repository.cancelQuery("incoming");

			assertThat(cancelledIds).hasSize(1);
			assertThat(cancelledIds.getFirst()).isEqualTo(queryIds.getFirst()).isNotEqualTo("incoming");
		} finally {
			release.countDown();
			evaluation.join(10_000);
		}
	}

	private void handle(HttpExchange exchange) throws IOException {
		try {
			String path = exchange.getRequestURI().getPath();
			String query = exchange.getRequestURI().getRawQuery() == null ? "" : exchange.getRequestURI().getRawQuery();
			if (path.endsWith("/protocol")) {
				send(exchange, 200, "text/plain", "12");
				return;
			}
			String id = null;
			for (String param : (query + "&" + new String(exchange.getRequestBody().readAllBytes(),
					StandardCharsets.UTF_8)).split("&")) {
				if (param.startsWith("query-request-id=")) {
					id = param.substring("query-request-id=".length());
				}
			}
			if (query.contains("cancel-query=true")) {
				cancelledIds.add(id);
				exchange.sendResponseHeaders(204, -1);
				return;
			}
			if (id != null) {
				if (!activeIds.add(id)) {
					send(exchange, 400, "text/plain", "Query request already active: " + id);
					return;
				}
				queryIds.add(id);
			}
			send(exchange, 200, "application/sparql-results+xml", RESULT);
		} finally {
			exchange.close();
		}
	}

	private void send(HttpExchange exchange, int status, String type, String body) throws IOException {
		byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
		exchange.getResponseHeaders().add("Content-Type", type + "; charset=UTF-8");
		exchange.sendResponseHeaders(status, bytes.length);
		exchange.getResponseBody().write(bytes);
	}
}
