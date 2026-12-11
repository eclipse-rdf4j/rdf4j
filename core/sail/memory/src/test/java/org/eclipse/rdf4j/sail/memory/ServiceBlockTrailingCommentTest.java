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
package org.eclipse.rdf4j.sail.memory;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.eclipse.rdf4j.query.TupleQueryResult;
import org.eclipse.rdf4j.repository.RepositoryConnection;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

/**
 * A line comment on the last line of a SERVICE block must not swallow the closing brace of the query that is prepared
 * from the block. The prepared ASK query is parsed locally before every SERVICE call.
 */
public class ServiceBlockTrailingCommentTest {

	private static final String RESULT = "<?xml version='1.0' encoding='UTF-8'?>"
			+ "<sparql xmlns='http://www.w3.org/2005/sparql-results#'>"
			+ "<head><variable name='s'/></head>"
			+ "<results><result><binding name='s'><uri>urn:s</uri></binding></result></results>"
			+ "</sparql>";

	private final List<String> received = new CopyOnWriteArrayList<>();

	private HttpServer server;
	private SailRepository local;

	@BeforeEach
	void setUp() throws IOException {
		server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		server.createContext("/repo", this::respond);
		server.start();
		local = new SailRepository(new MemoryStore());
		local.init();
	}

	@AfterEach
	void tearDown() {
		local.shutDown();
		server.stop(0);
	}

	@Test
	void commentOnLastLineOfServiceBlock() {
		assertThat(count("select * { service <%s> {\n  ?s ?p ?o . # a comment\n} }")).isEqualTo(1);
		assertThat(received).hasSize(1);
	}

	@Test
	void commentOnLastLineOfServiceSubSelect() {
		assertThat(count("select * { service <%s> {\n  select ?s { ?s ?p ?o } limit 10 # a comment\n} }"))
				.isEqualTo(1);
		assertThat(received).hasSize(1);
	}

	@Test
	void commentInTheMiddleOfServiceBlock() {
		assertThat(count("select * { service <%s> {\n  ?s ?p ?o . # a comment\n  filter(true)\n} }")).isEqualTo(1);
		assertThat(received).hasSize(1);
	}

	private long count(String queryTemplate) {
		String endpoint = "http://127.0.0.1:" + server.getAddress().getPort() + "/repo";
		try (RepositoryConnection connection = local.getConnection();
				TupleQueryResult result = connection.prepareTupleQuery(String.format(queryTemplate, endpoint))
						.evaluate()) {
			return result.stream().count();
		}
	}

	private void respond(HttpExchange exchange) throws IOException {
		try (exchange) {
			received.add(exchange.getRequestURI().toString());
			byte[] body = RESULT.getBytes(StandardCharsets.UTF_8);
			exchange.getResponseHeaders().set("Content-Type", "application/sparql-results+xml");
			exchange.sendResponseHeaders(200, body.length);
			exchange.getResponseBody().write(body);
		}
	}
}
