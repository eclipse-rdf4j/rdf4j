package org.eclipse.rdf4j.sail.lmdb.evaluation;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.query.QueryResults;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.repository.sail.SailRepositoryConnection;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbTestUtil;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** TEMPORARY triage fixture; never merged. */
class TriageOptionalShapeTest {
	@TempDir
	File dir;

	@Test
	void shapes() throws Exception {
		System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled", "true");
		LmdbStore store = new LmdbStore(dir, new LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true));
		SailRepository repository = new SailRepository(store);
		repository.init();
		String ex = "http://example.com/f/";
		String NS = "urn:lexical-optional-condition:";
		try (SailRepositoryConnection c = repository.getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(ex, "p"), q = vf.createIRI(ex, "q"), r = vf.createIRI(ex, "r");
			c.begin();
			for (int i = 1; i <= 6; i++) {
				IRI s = vf.createIRI(ex, "s" + i);
				c.add(s, p, vf.createLiteral(i));
				if (i % 2 == 0) {
					c.add(s, q, vf.createLiteral(i * 2));
				}
				if (i % 3 == 0) {
					c.add(s, r, vf.createLiteral(i * 3));
				}
			}
			c.add(vf.createIRI(ex, "s1"), p, vf.createIRI(ex, "c"));
			for (String name : List.of("a", "b", "c")) {
				c.add(vf.createIRI(NS, "request-" + name), vf.createIRI(NS, "seed"), vf.createIRI(NS, name));
			}
			for (String name : List.of("a", "b")) {
				c.add(vf.createIRI(NS, name), vf.createIRI(NS, "available"), vf.createLiteral(true));
			}
			c.commit();
		}
		LmdbTestUtil.awaitBackgroundMaintenance(store, 30, java.util.concurrent.TimeUnit.SECONDS);
		String pre = "PREFIX : <" + ex + "> ";
		Map<String, String> qs = new LinkedHashMap<>();
		qs.put("Q1 left+right names (query 04)", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		qs.put("Q2 right-only names", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > 5) } }");
		qs.put("Q3 left-only FILTER(?v = :c)", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?v = :c) } }");
		qs.put("Q4 BOUND(?w)", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(BOUND(?w)) } }");
		qs.put("Q5 var of neither side", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?nope) } }");
		qs.put("Q6 EXISTS in condition", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER EXISTS { ?s :r ?z } } }");
		qs.put("Q7 nested OPTIONAL with conditions",
				"SELECT ?s ?v ?w ?z { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) OPTIONAL { ?s :r ?z FILTER(?z > ?w) } } }");
		qs.put("Q8 plain OPTIONAL control", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w } }");
		String lp = "PREFIX : <" + NS + "> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> ";
		String RIGHT = "{ SELECT ?candidate WHERE { VALUES ?candidate { :a :b } ?candidate :available true } }";
		String LEFT = "VALUES ?seed { :a :b } ?request :seed ?seed .";
		qs.put("L1 [LexicalOptionalConditionTest#projectedRightConditionSeesMergedLeftBindings]",
				lp + "SELECT ?seed ?candidate WHERE { " + LEFT + " OPTIONAL { " + RIGHT + " FILTER (?candidate = ?seed) } }");
		qs.put("L2 [LexicalOptionalConditionTest#lexicalConditionRejectionAndCompositionPreserveExactBags 'unbound condition is rejection']",
				lp + "SELECT ?seed ?candidate WHERE { " + LEFT + " OPTIONAL { " + RIGHT
						+ " FILTER (?candidate = ?seed && ?missing = ?seed) } }");
		qs.put("L3 [LexicalOptionalConditionTest#nestedExistsOptionalUsesBothMergedSidesAndRejectsFalseOrErrorWitnesses]",
				lp + "SELECT ?seed ?candidate WHERE { VALUES ?seed { :a :b :c } ?request :seed ?seed . OPTIONAL { " + RIGHT
						+ " FILTER (EXISTS { ?request :seed ?observed . VALUES (?allowed ?raw) { (:a \"1\") (:b \"bad\") } FILTER (?allowed = ?observed && ?observed = ?seed) OPTIONAL { VALUES (?rightKey ?nested) { (:a 1) } FILTER (?rightKey = ?candidate) } FILTER (xsd:integer(?raw) > 0 && BOUND(?nested)) }) } }");
		// the same three, but with a plain pattern right side (no subselect), to separate the lexical arm from the condition
		qs.put("M1 pattern-right analogue of L1",
				lp + "SELECT ?seed ?candidate WHERE { ?request :seed ?seed . OPTIONAL { ?candidate :available true FILTER (?candidate = ?seed) } }");
		for (Map.Entry<String, String> e : qs.entrySet()) {
			System.err.println("TRIAGE-QUERY " + e.getKey());
			String query = (e.getKey().startsWith("L") || e.getKey().startsWith("M") ? "" : pre) + e.getValue();
			System.err.println("TRIAGE-TEXT " + e.getValue());
			try (SailRepositoryConnection c = repository.getConnection()) {
				List<?> rows = QueryResults.asList(c.prepareTupleQuery(query).evaluate());
				System.err.println("TRIAGE-ROWS " + rows.size());
				String ex2 = c.prepareTupleQuery(query).explain(org.eclipse.rdf4j.query.explanation.Explanation.Level.Telemetry).toString();
				int k = ex2.indexOf("nativePhysicalPlan=");
				int kk = ex2.indexOf("nativeExecutionPath=");
				System.err.println("TRIAGE-PLAN path=" + (kk < 0 ? "?" : ex2.substring(kk, Math.min(ex2.length(), kk + 90)).replaceAll("\\s+", " ")) + " plan="
						+ (k < 0 ? "(none)" : ex2.substring(k + 19, Math.min(ex2.length(), k + 19 + 400)).replaceAll("\\s+", " ")));
			}
		}
		repository.shutDown();
	}
}
