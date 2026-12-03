package org.eclipse.rdf4j.sail.lmdb.evaluation;

import java.io.File;
import java.io.FileWriter;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;

import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.ValueFactory;
import org.eclipse.rdf4j.query.QueryResults;
import org.eclipse.rdf4j.query.explanation.Explanation;
import org.eclipse.rdf4j.query.explanation.GenericPlanNode;
import org.eclipse.rdf4j.query.explanation.TelemetryMetricNames;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.repository.sail.SailRepositoryConnection;
import org.eclipse.rdf4j.repository.sail.SailTupleQuery;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbTestUtil;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** TEMPORARY cost measurement fixture (copy only). */
class TriageOptionalCostTest {
	static final String EX = "urn:cc:";
	@TempDir
	File dir;

	static String path(GenericPlanNode node) {
		List<String> paths = new ArrayList<>();
		collect(node, paths);
		return String.join("|", paths);
	}

	static void collect(GenericPlanNode node, List<String> out) {
		String p = node.getStringMetricActual(TelemetryMetricNames.NATIVE_EXECUTION_PATH);
		if (p != null)
			out.add(p);
		if (node.getPlans() != null)
			node.getPlans().forEach(c -> collect(c, out));
	}

	@Test
	void cost() throws Exception {
		System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled", "true");
		String runId = System.getProperty("triage.runId", "1");
		LmdbStore store = new LmdbStore(dir, new LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true));
		SailRepository repo = new SailRepository(store);
		repo.init();
		int n = 100_000;
		try (SailRepositoryConnection c = repo.getConnection()) {
			ValueFactory vf = c.getValueFactory();
			IRI p = vf.createIRI(EX + "p"), q = vf.createIRI(EX + "q"), r = vf.createIRI(EX + "r"),
					type = vf.createIRI(EX + "type"), T = vf.createIRI(EX + "T"), name = vf.createIRI(EX + "name"),
					link = vf.createIRI(EX + "link"), g = vf.createIRI(EX + "g");
			c.begin();
			for (int i = 0; i < n; i++) {
				IRI s = vf.createIRI(EX + "s" + i);
				c.add(s, p, vf.createLiteral(i % 1000));
				c.add(s, q, vf.createLiteral((int) ((i * 7L) % 997)));
				if (i % 3 == 0)
					c.add(s, r, vf.createLiteral(i));
				c.add(s, type, T);
				c.add(s, name, vf.createLiteral("n" + i));
				c.add(s, link, vf.createIRI(EX + "s" + ((i * 13L + 1) % n)));
				if (i < 20_000)
					c.add(s, p, vf.createLiteral(i % 1000), g);
				if (i % 20000 == 19999) {
					c.commit();
					c.begin();
				}
			}
			c.commit();
		}
		LmdbTestUtil.awaitBackgroundMaintenance(store, 60, TimeUnit.SECONDS);
		String pre = "PREFIX : <" + EX + "> ";
		Map<String, String> queries = new LinkedHashMap<>();
		queries.put("04-optional-cond", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?w > ?v) } }");
		queries.put("05-optional-plain", "SELECT ?s ?v ?z { ?s :p ?v OPTIONAL { ?s :r ?z } }");
		queries.put("04b-optional-cond-const", "SELECT ?s ?v ?w { ?s :p ?v OPTIONAL { ?s :q ?w FILTER(?v > 500) } }");
		queries.put("16-two-pattern", "SELECT ?s ?v ?w { ?s :p ?v . ?s :q ?w }");
		try (FileWriter out = new FileWriter("/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/optional-condition-facts/results_opt_run" + runId + ".tsv")) {
			out.write("run\tround\tstate\tquery\trows\tmin_ms\tmedian_ms\tmax_ms\tboundaries_created\texits\troot_path\n");
			for (int round = 1; round <= 2; round++) {
				for (String state : new String[] { "BOUNDARY_ON", "BOUNDARY_OFF", "PROBE_ON" }) {
					System.setProperty("triage.boundaryOff", state.equals("BOUNDARY_OFF") ? "true" : "false");
					NativeSealedProjection.OPT_PROBE = state.equals("PROBE_ON");
					for (Map.Entry<String, String> e : queries.entrySet()) {
						String text = pre + e.getValue() + " # " + state + round;
						long[] t = new long[7];
						int rows = -1;
						String error = "";
						try (SailRepositoryConnection c = repo.getConnection()) {
							for (int i = 0; i < 3; i++) {
								SailTupleQuery qq = (SailTupleQuery) c.prepareTupleQuery(text);
								qq.setLmdbResultCacheRequested(false);
								qq.setMaxExecutionTime(120);
								rows = QueryResults.asList(qq.evaluate()).size();
							}
							for (int i = 0; i < 7; i++) {
								SailTupleQuery qq = (SailTupleQuery) c.prepareTupleQuery(text);
								qq.setLmdbResultCacheRequested(false);
								qq.setMaxExecutionTime(120);
								long a = System.nanoTime();
								rows = QueryResults.asList(qq.evaluate()).size();
								t[i] = (System.nanoTime() - a) / 1_000_000;
							}
						} catch (Exception ex) {
							error = "ERROR:" + String.valueOf(ex.getMessage()).split("\n")[0];
						}
						java.util.Arrays.sort(t);
																		String p = "";
						try (SailRepositoryConnection c = repo.getConnection()) {
							SailTupleQuery qq = (SailTupleQuery) c.prepareTupleQuery(text + " ");
							qq.setLmdbResultCacheRequested(false);
							qq.setMaxExecutionTime(120);
							p = path(qq.explain(Explanation.Level.Executed).toGenericPlanNode());
						} catch (Exception ex) {
							p = "ERROR:" + String.valueOf(ex.getMessage()).split("\n")[0];
						}
						long created = 0;
						String line = "run" + runId + "\t" + round + "\t" + state + "\t" + e.getKey() + "\t" + rows + "\t" + t[0] + "\t"
								+ t[3] + "\t" + t[6] + "\t" + created + "\t" + "-" + "\t"
								+ p + (error.isEmpty() ? "" : "\t" + error);
						out.write(line + "\n");
						out.flush();
						System.err.println("TRIAGE-COST " + line);
					}
				}
			}
		}
		repo.shutDown();
	}
}
