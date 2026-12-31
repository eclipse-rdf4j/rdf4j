package org.eclipse.rdf4j.sail.lmdb.evaluation;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.query.BindingSet;
import org.eclipse.rdf4j.query.QueryResults;
import org.eclipse.rdf4j.query.explanation.Explanation;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.repository.sail.SailRepositoryConnection;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbTestUtil;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** TEMPORARY triage fixture; never merged. Differential: boundary OFF (oracle) vs DEFAULT vs PROBE. */
class TriageOptionalDiffTest {
	@TempDir
	File dir;

	static String render(BindingSet row, List<String> names) {
		StringBuilder b = new StringBuilder();
		for (String n : names) {
			b.append(n).append('=').append(row.hasBinding(n) ? row.getValue(n).toString().replace("http://example.com/f/", ":") : "-").append(';');
		}
		return b.toString();
	}

	@Test
	void diff() throws Exception {
		System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled", "true");
		LmdbStore store = new LmdbStore(dir, new LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true));
		SailRepository repository = new SailRepository(store);
		repository.init();
		String ex = "http://example.com/f/";
		try (SailRepositoryConnection c = repository.getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(ex, "p"), q = vf.createIRI(ex, "q"), r = vf.createIRI(ex, "r"), name = vf.createIRI(ex, "name");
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
			c.add(vf.createIRI(ex, "s1"), p, vf.createLiteral("abc"));
			c.add(vf.createIRI(ex, "s3"), q, vf.createLiteral(1));
			c.add(vf.createIRI(ex, "s3"), q, vf.createLiteral(9));
			c.add(vf.createIRI(ex, "s4"), q, vf.createLiteral("4.0", vf.createIRI("http://www.w3.org/2001/XMLSchema#decimal")));
			c.add(vf.createIRI(ex, "s5"), q, vf.createLiteral("x"));
			c.add(vf.createIRI(ex, "s1"), name, vf.createLiteral("alpha", "en"));
			c.add(vf.createIRI(ex, "s2"), name, vf.createLiteral("beta", "de"));
			c.add(vf.createIRI(ex, "s3"), name, vf.createLiteral("apple"));
			c.add(vf.createIRI(ex, "s3"), name, vf.createLiteral("avocado", "en"));
			c.commit();
		}
		LmdbTestUtil.awaitBackgroundMaintenance(store, 30, TimeUnit.SECONDS);
		String pre = "PREFIX : <" + ex + "> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> ";
		Map<String, String> qs = new LinkedHashMap<>();
		qs.put("D01 ?w > ?v", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		qs.put("D02 ?v = :c", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?v = :c) } }");
		qs.put("D03 ?w > ?nope", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?nope) } }");
		qs.put("D04 isNumeric && math", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(isNumeric(?v) && ?w >= ?v * 2) } }");
		qs.put("D05 !isLiteral || ?w > 4", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(!isLiteral(?v) || ?w > 4) } }");
		qs.put("D06 lang(?n)", "SELECT ?s ?n { ?s :p ?v OPTIONAL { ?s :name ?n FILTER(lang(?n) = \"en\") } }");
		qs.put("D07 regex(str(?n))", "SELECT ?s ?n { ?s :p ?v OPTIONAL { ?s :name ?n FILTER(regex(str(?n), \"^a\")) } }");
		qs.put("D08 sameTerm", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(sameTerm(?w, ?v)) } }");
		qs.put("D09 datatype && !=", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(datatype(?w) = xsd:integer && ?w != ?v) } }");
		qs.put("D10 nested conds", "SELECT ?s ?v ?w ?z { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) OPTIONAL { ?s :r ?z FILTER(?z > ?w) } } }");
		qs.put("D11 project s,w only", "SELECT ?s ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		qs.put("D12 project s,v only", "SELECT ?s ?v { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		qs.put("D13 two chained conds", "SELECT ?s ?v ?w ?z { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } OPTIONAL { ?s :r ?z FILTER(?z > ?v) } }");
		qs.put("D14 shared var in both sides", "SELECT ?s ?v { ?s :p ?v OPTIONAL { ?s :q ?v FILTER(?v > 2) } }");
		qs.put("D15 unrelated right (multiplicity)", "SELECT ?s ?v ?x ?w { ?s :p ?v OPTIONAL { ?x :q ?w FILTER(?w > ?v) } }");
		qs.put("D16 ?w > ?v with mixed types", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w < ?v) } }");
		qs.put("D17 BOUND(?v) && ?w", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(BOUND(?v) && !BOUND(?z)) } }");
		qs.put("D18 plain OPTIONAL control", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w } }");
		int mismatches = 0;
		for (Map.Entry<String, String> e : qs.entrySet()) {
			Map<String, List<String>> out = new LinkedHashMap<>();
			Map<String, Boolean> sealed = new LinkedHashMap<>();
			for (String state : new String[] { "OFF", "DEFAULT", "PROBE" }) {
				System.setProperty("triage.boundaryOff", state.equals("OFF") ? "true" : "false");
				NativeSealedProjection.OPT_PROBE = state.equals("PROBE");
				String text = pre + e.getValue() + " # " + state;
				try (SailRepositoryConnection c = repository.getConnection()) {
					var tq = c.prepareTupleQuery(text);
					List<String> names = new ArrayList<>();
					List<String> rows = new ArrayList<>();
					try (var res = tq.evaluate()) {
						names.addAll(res.getBindingNames());
						for (BindingSet bs : QueryResults.asList(res)) {
							rows.add(render(bs, names));
						}
					}
					rows.sort(String::compareTo);
					out.put(state, rows);
					String ex2 = c.prepareTupleQuery(text + " ").explain(Explanation.Level.Telemetry).toString();
					sealed.put(state, ex2.contains("SealedProjection"));
				} catch (Exception failure) {
					out.put(state, List.of("ERROR:" + failure));
					sealed.put(state, false);
				}
			}
			boolean same = out.get("OFF").equals(out.get("PROBE")) && out.get("OFF").equals(out.get("DEFAULT"));
			if (!same) {
				mismatches++;
			}
			System.err.println("TRIAGE-DIFF " + e.getKey() + " rowsOFF=" + out.get("OFF").size() + " rowsDEFAULT=" + out.get("DEFAULT").size()
					+ " rowsPROBE=" + out.get("PROBE").size() + " sealed(OFF/DEFAULT/PROBE)=" + sealed.get("OFF") + "/" + sealed.get("DEFAULT") + "/" + sealed.get("PROBE")
					+ " bagsEqual=" + same);
			if (!same) {
				System.err.println("TRIAGE-DIFF-DETAIL OFF=" + out.get("OFF"));
				System.err.println("TRIAGE-DIFF-DETAIL DEFAULT=" + out.get("DEFAULT"));
				System.err.println("TRIAGE-DIFF-DETAIL PROBE=" + out.get("PROBE"));
			}
		}
		System.err.println("TRIAGE-DIFF mismatches=" + mismatches);
		repository.shutDown();
	}
}
