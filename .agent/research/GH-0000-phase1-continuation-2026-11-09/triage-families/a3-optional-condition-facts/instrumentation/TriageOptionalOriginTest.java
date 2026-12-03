package org.eclipse.rdf4j.sail.lmdb.evaluation;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

import org.eclipse.rdf4j.common.transaction.IsolationLevels;
import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.query.BindingSet;
import org.eclipse.rdf4j.query.QueryLanguage;
import org.eclipse.rdf4j.query.algebra.evaluation.BindingSetOrigin;
import org.eclipse.rdf4j.query.impl.EmptyBindingSet;
import org.eclipse.rdf4j.query.parser.QueryParserUtil;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.repository.sail.SailRepositoryConnection;
import org.eclipse.rdf4j.sail.SailConnection;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbTestUtil;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** TEMPORARY triage fixture; never merged. */
class TriageOptionalOriginTest {
	@TempDir
	File dir;

	@Test
	void origins() throws Exception {
		System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled", "true");
		LmdbStore store = new LmdbStore(dir, new LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true));
		SailRepository repository = new SailRepository(store);
		repository.init();
		String ex = "http://example.com/f/";
		try (SailRepositoryConnection c = repository.getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(ex, "p"), q = vf.createIRI(ex, "q");
			c.begin();
			for (int i = 1; i <= 4; i++) {
				IRI s = vf.createIRI(ex, "s" + i);
				c.add(s, p, vf.createLiteral(i));
				if (i % 2 == 0) {
					c.add(s, q, vf.createLiteral(i * 2)); // 4, 8
				}
			}
			c.add(vf.createIRI(ex, "s3"), q, vf.createLiteral(1)); // q=1 < p=3: right matches, condition false
			c.commit();
		}
		LmdbTestUtil.awaitBackgroundMaintenance(store, 30, java.util.concurrent.TimeUnit.SECONDS);
		String pre = "PREFIX : <" + ex + "> ";
		Map<String, String> qs = new LinkedHashMap<>();
		qs.put("Q1 cond ?w > ?v", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		qs.put("Q5 cond error (?nope unbound)", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?nope) } }");
		qs.put("Q8 no condition", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w } }");
		for (Map.Entry<String, String> e : qs.entrySet()) {
			System.err.println("TRIAGE-QUERY " + e.getKey() + " :: " + e.getValue());
			var parsed = QueryParserUtil.parseQuery(QueryLanguage.SPARQL, pre + e.getValue(), null);
			try (SailConnection conn = store.getConnection()) {
				conn.begin(IsolationLevels.NONE);
				try (var it = conn.evaluate(parsed.getTupleExpr(), null, EmptyBindingSet.getInstance(), false)) {
					List<String> lines = new ArrayList<>();
					while (it.hasNext()) {
						BindingSet row = it.next();
						BindingSetOrigin o = BindingSetOrigin.of(row);
						TreeSet<String> names = new TreeSet<>();
						row.forEach(b -> names.add(b.getName() + "=" + b.getValue().stringValue().replace(ex, ":")));
						lines.add("TRIAGE-ROW " + names + " rowClass=" + row.getClass().getSimpleName() + " locals="
								+ new TreeSet<>(o.localNames()) + " requests=" + new TreeSet<>(o.requestNames())
								+ " tracked=" + BindingSetOrigin.isTrackedInput(row) + " retained=" + o.hasRetainedMetadata());
					}
					lines.sort(String::compareTo);
					lines.forEach(System.err::println);
				}
				conn.commit();
			}
		}
		repository.shutDown();
	}
}
