package org.eclipse.rdf4j.sail.lmdb.evaluation;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.TimeUnit;

import org.eclipse.rdf4j.model.BNode;
import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.Value;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.model.vocabulary.XSD;
import org.eclipse.rdf4j.query.BindingSet;
import org.eclipse.rdf4j.query.QueryLanguage;
import org.eclipse.rdf4j.query.QueryResults;
import org.eclipse.rdf4j.query.algebra.QueryRoot;
import org.eclipse.rdf4j.query.algebra.TupleExpr;
import org.eclipse.rdf4j.query.algebra.evaluation.BindingSetOrigin;
import org.eclipse.rdf4j.query.algebra.evaluation.impl.GraphFrameBindings;
import org.eclipse.rdf4j.query.explanation.Explanation;
import org.eclipse.rdf4j.query.impl.EmptyBindingSet;
import org.eclipse.rdf4j.query.parser.QueryParserUtil;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.repository.sail.SailRepositoryConnection;
import org.eclipse.rdf4j.repository.sail.SailTupleQuery;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbTestUtil;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** TEMPORARY facts probe (copy only). */
class ScratchObBindTest {
	static final String EX = "urn:ob:";
	static final String PRE = "PREFIX : <" + EX + "> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> ";
	static final String FLAG = "rdf4j.lmdb.nativeQueryEngine.enabled";
	@TempDir
	File dir;

	static Map<String, String> traceQueries() {
		Map<String, String> q = new LinkedHashMap<>();
		q.put("Q14 cost query ORDER BY ?x LIMIT 100 BIND(?v*2)", "SELECT ?s ?x { ?s :p ?v BIND(?v * 2 AS ?x) } ORDER BY ?x LIMIT 100");
		q.put("a BIND(?v+1) ORDER BY ?x LIMIT 10", "SELECT ?s ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY ?x LIMIT 10");
		q.put("b BIND(str(?v)) ORDER BY ?x LIMIT 10", "SELECT ?s ?x { ?s :p ?v BIND(str(?v) AS ?x) } ORDER BY ?x LIMIT 10");
		q.put("c BIND(?v AS ?x) alias ORDER BY ?x LIMIT 10", "SELECT ?s ?x { ?s :p ?v BIND(?v AS ?x) } ORDER BY ?x LIMIT 10");
		q.put("d ORDER BY ?v LIMIT 10 (x projected)", "SELECT ?s ?v ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY ?v LIMIT 10");
		q.put("e ORDER BY DESC(?x) LIMIT 10 OFFSET 5", "SELECT ?s ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY DESC(?x) LIMIT 10 OFFSET 5");
		q.put("f ORDER BY ?x (no LIMIT)", "SELECT ?s ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY ?x");
		return q;
	}

	static Map<String, String> diffQueries() {
		Map<String, String> q = new LinkedHashMap<>(traceQueries());
		q.put("g BIND(lang(?v)) ORDER BY ?x LIMIT 10", "SELECT ?s ?x { ?s :p ?v BIND(lang(?v) AS ?x) } ORDER BY ?x LIMIT 10");
		q.put("h BIND(datatype(?v)) ORDER BY ?x", "SELECT ?s ?x { ?s :p ?v BIND(datatype(?v) AS ?x) } ORDER BY ?x");
		q.put("i BIND(IF(isNumeric(?v), ?v, 0)) LIMIT 12", "SELECT ?s ?x { ?s :p ?v BIND(IF(isNumeric(?v), ?v, 0) AS ?x) } ORDER BY ?x LIMIT 12");
		q.put("j BIND(COALESCE(?v+1,-1)) ORDER BY ?x", "SELECT ?s ?x { ?s :p ?v BIND(COALESCE(?v + 1, -1) AS ?x) } ORDER BY ?x");
		q.put("k two BINDs ORDER BY ?y LIMIT 10", "SELECT ?s ?y { ?s :p ?v BIND(?v + 1 AS ?x) BIND(?x * 2 AS ?y) } ORDER BY ?y LIMIT 10");
		q.put("l BIND no ORDER", "SELECT ?s ?x { ?s :p ?v BIND(?v * 2 AS ?x) }");
		q.put("m ORDER BY ?x ?s LIMIT 15", "SELECT ?s ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY ?x ?s LIMIT 15");
		q.put("n DISTINCT ?x ORDER BY ?x", "SELECT DISTINCT ?x { ?s :p ?v BIND(?v + 1 AS ?x) } ORDER BY ?x");
		q.put("o BIND(bound) projected ?v ?x ORDER BY ?x LIMIT 7", "SELECT ?s ?v ?x { ?s :p ?v BIND(abs(?v) AS ?x) } ORDER BY ?x LIMIT 7");
		return q;
	}

	LmdbStore open(SailRepository[] holder) {
		LmdbStore store = new LmdbStore(dir, new LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true));
		holder[0] = new SailRepository(store);
		holder[0].init();
		return store;
	}

	void loadMixed(SailRepository repo) {
		try (SailRepositoryConnection c = repo.getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(EX, "p");
			c.begin();
			for (int i = 0; i < 48; i++) {
				IRI s = vf.createIRI(EX, "a" + i);
				Value v;
				switch (i % 8) {
				case 0: v = vf.createLiteral(i % 5); break; // ints with ties
				case 1: v = vf.createLiteral(new java.math.BigDecimal(i + ".5")); break;
				case 2: v = vf.createLiteral(i * 1.5d); break;
				case 3: v = vf.createLiteral("str" + (i % 4)); break;
				case 4: v = vf.createLiteral("lang" + (i % 3), "en"); break;
				case 5: v = vf.createIRI(EX, "iri" + (i % 3)); break;
				case 6: v = vf.createBNode("b" + i); break;
				default: v = vf.createLiteral(-i); break;
				}
				c.add(s, p, v);
			}
			c.commit();
		}
	}

	@Test
	void traces() throws Exception {
		System.setProperty(FLAG, "true");
		SailRepository[] h = new SailRepository[1];
		open(h);
		loadMixed(h[0]);
		for (String state : new String[] { "BOUNDARY_ON", "BOUNDARY_OFF" }) {
			System.setProperty("triage.boundaryOff", state.equals("BOUNDARY_OFF") ? "true" : "false");
			for (Map.Entry<String, String> e : traceQueries().entrySet()) {
				System.err.println("TRIAGE-OB-QUERY [" + state + "] " + e.getKey() + " :: " + e.getValue());
				String text = PRE + e.getValue() + " # " + state;
				try (SailRepositoryConnection c = h[0].getConnection()) {
					List<?> rows = QueryResults.asList(c.prepareTupleQuery(text).evaluate());
					System.err.println("TRIAGE-OB-ROWS " + rows.size());
				}
				try (SailRepositoryConnection c = h[0].getConnection()) {
					String ex = c.prepareTupleQuery(text + " ").explain(Explanation.Level.Executed).toString();
					int a = ex.indexOf("nativeExecutionPath=");
					int b = ex.indexOf("nativePhysicalPlan=");
					System.err.println("TRIAGE-OB-EXPLAIN path=" + (a < 0 ? "?" : ex.substring(a + 20, Math.min(ex.length(), a + 80)).split("[,\\n]")[0])
							+ " plan=" + (b < 0 ? "(none)" : ex.substring(b + 19, Math.min(ex.length(), b + 19 + 500)).replaceAll("\\s+", " ")));
					System.err.println("TRIAGE-OB-TREE-BEGIN\n" + ex.substring(0, Math.min(ex.length(), 2500)) + "\nTRIAGE-OB-TREE-END");
				}
			}
		}
		h[0].shutDown();
	}

	@Test
	void cost() throws Exception {
		System.setProperty(FLAG, "true");
		SailRepository[] h = new SailRepository[1];
		LmdbStore store = open(h);
		int n = 100_000;
		try (SailRepositoryConnection c = h[0].getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(EX + "p"), q = vf.createIRI(EX + "q");
			c.begin();
			for (int i = 0; i < n; i++) {
				IRI s = vf.createIRI(EX + "s" + i);
				c.add(s, p, vf.createLiteral(i % 1000));
				c.add(s, q, vf.createLiteral((int) ((i * 7L) % 997)));
				if (i % 20000 == 19999) {
					c.commit();
					c.begin();
				}
			}
			c.commit();
		}
		LmdbTestUtil.awaitBackgroundMaintenance(store, 60, TimeUnit.SECONDS);
		String query = "SELECT ?s ?x { ?s :p ?v BIND(?v * 2 AS ?x) } ORDER BY ?x LIMIT 100";
		System.err.println("TRIAGE-OB-COST query: " + PRE + query);
		for (int round = 1; round <= 2; round++) {
			for (String state : new String[] { "BOUNDARY_ON", "BOUNDARY_OFF" }) {
				System.setProperty("triage.boundaryOff", state.equals("BOUNDARY_OFF") ? "true" : "false");
				String text = PRE + query + " # " + state + round;
				long[] t = new long[5];
				int rows = -1;
				try (SailRepositoryConnection c = h[0].getConnection()) {
					for (int i = 0; i < 3; i++) {
						SailTupleQuery qq = (SailTupleQuery) c.prepareTupleQuery(text);
						qq.setLmdbResultCacheRequested(false);
						rows = QueryResults.asList(qq.evaluate()).size();
					}
					for (int i = 0; i < 5; i++) {
						SailTupleQuery qq = (SailTupleQuery) c.prepareTupleQuery(text);
						qq.setLmdbResultCacheRequested(false);
						long a = System.nanoTime();
						rows = QueryResults.asList(qq.evaluate()).size();
						t[i] = (System.nanoTime() - a) / 1_000_000;
					}
				}
				java.util.Arrays.sort(t);
				System.err.println("TRIAGE-OB-COST round=" + round + " " + state + " rows=" + rows + " min=" + t[0] + " median=" + t[2] + " max=" + t[4]);
			}
		}
		h[0].shutDown();
	}

	record Row(Map<String, Value> values, boolean tracked, Set<String> requests, Set<String> locals, Map<String, Value> parameters,
			Map<String, Value> graphs) {
	}

	Map<Row, Integer> provenance(SailRepository repo, String query, boolean nativeEngine, List<Map<String, Value>> ordered) {
		System.setProperty(FLAG, Boolean.toString(nativeEngine));
		TupleExpr parsed = QueryParserUtil.parseTupleQuery(QueryLanguage.SPARQL, PRE + query, null).getTupleExpr();
		TupleExpr root = parsed instanceof QueryRoot ? parsed.clone() : new QueryRoot(parsed.clone());
		Map<Row, Integer> result = new HashMap<>();
		try (SailRepositoryConnection c = repo.getConnection();
				var rows = c.getSailConnection().evaluate(root, null, EmptyBindingSet.getInstance(), true)) {
			while (rows.hasNext()) {
				BindingSet row = rows.next();
				Map<String, Value> values = new LinkedHashMap<>();
				for (String name : row.getBindingNames()) {
					values.put(name, row.getValue(name));
				}
				ordered.add(values);
				BindingSetOrigin o = BindingSetOrigin.of(row);
				result.merge(new Row(Collections.unmodifiableMap(values), BindingSetOrigin.isTrackedInput(row), Set.copyOf(o.requestNames()),
						Set.copyOf(o.localNames()), new LinkedHashMap<>(o.retainedParametersForTransport()),
						new LinkedHashMap<>(GraphFrameBindings.from(row).retainedParametersForTransport())), 1, Integer::sum);
			}
		}
		return result;
	}

	@Test
	void differential() throws Exception {
		SailRepository[] h = new SailRepository[1];
		open(h);
		loadMixed(h[0]);
		int mismatches = 0;
		System.setProperty("triage.boundaryOff", "false");
		for (Map.Entry<String, String> e : diffQueries().entrySet()) {
			String query = e.getValue();
			List<Map<String, Value>> orderedOff = new ArrayList<>(), orderedOn = new ArrayList<>();
			String error = "";
			Map<Row, Integer> off = null, on = null;
			try {
				off = provenance(h[0], query, false, orderedOff);
				on = provenance(h[0], query, true, orderedOn);
			} catch (Throwable t) {
				error = t.toString();
			}
			System.setProperty(FLAG, "true");
			boolean sealed;
			try (SailRepositoryConnection c = h[0].getConnection()) {
				sealed = c.prepareTupleQuery(PRE + query + " # x").explain(Explanation.Level.Telemetry).toString().contains("SealedProjection(");
			} catch (Throwable t) {
				sealed = false;
				error += " explainError=" + t;
			}
			if (!error.isEmpty()) {
				System.err.println("TRIAGE-OB-DIFF [" + e.getKey() + "] sealed=" + sealed + " ERROR " + error);
				mismatches++;
				continue;
			}
			// bag (values only)
			Map<Map<String, Value>, Integer> bagOff = new HashMap<>(), bagOn = new HashMap<>();
			orderedOff.forEach(v -> bagOff.merge(v, 1, Integer::sum));
			orderedOn.forEach(v -> bagOn.merge(v, 1, Integer::sum));
			boolean bag = bagOff.equals(bagOn);
			boolean prov = off.equals(on);
			// order among non-tied rows: compare the sequence of the order-key-bearing first column list sizes and the x/v/y columns
			String keyCol = query.contains("ORDER BY ?v") ? "v" : query.contains("?y }") || query.contains("?y)") ? "y" : "x";
			boolean order = true;
			String orderDetail = "";
			if (query.contains("ORDER BY")) {
				List<Value> kOff = new ArrayList<>(), kOn = new ArrayList<>();
				orderedOff.forEach(v -> kOff.add(v.get(keyCol)));
				orderedOn.forEach(v -> kOn.add(v.get(keyCol)));
				order = kOff.equals(kOn);
				if (!order) {
					orderDetail = " keyColumn=" + keyCol + " off=" + kOff + " on=" + kOn;
				}
			}
			if (!bag || !prov || !order) {
				mismatches++;
			}
			System.err.println("TRIAGE-OB-DIFF [" + e.getKey() + "] sealed=" + sealed + " rowsOff=" + orderedOff.size() + " rowsOn=" + orderedOn.size()
					+ " bagEqual=" + bag + " provenanceEqual=" + prov + " orderKeysEqual=" + order + orderDetail);
			if (!prov) {
				Set<Row> a = new TreeSet<>((x, y) -> x.toString().compareTo(y.toString()));
				Set<Row> b = new TreeSet<>((x, y) -> x.toString().compareTo(y.toString()));
				a.addAll(off.keySet());
				b.addAll(on.keySet());
				a.removeAll(on.keySet());
				b.removeAll(off.keySet());
				System.err.println("TRIAGE-OB-DIFF-PROV expected(only off)=" + a);
				System.err.println("TRIAGE-OB-DIFF-PROV actual(only on)=" + b);
			}
		}
		System.err.println("TRIAGE-OB-DIFF mismatchesOrErrors=" + mismatches);
		h[0].shutDown();
	}
}
