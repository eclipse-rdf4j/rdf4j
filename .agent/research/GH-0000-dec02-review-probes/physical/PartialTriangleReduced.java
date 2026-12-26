package org.eclipse.rdf4j.sail.lmdb.evaluation;
import java.nio.file.*;
import org.eclipse.rdf4j.model.*;
import org.eclipse.rdf4j.repository.sail.*;
import org.eclipse.rdf4j.sail.lmdb.*;
import org.eclipse.rdf4j.sail.lmdb.config.*;
import org.eclipse.rdf4j.query.*;
import org.eclipse.rdf4j.query.explanation.*;

class PartialTriangleReduced {
  public static void main(String[] x) throws Exception {
    var r = new SailRepository(new LmdbStore(Files.createTempDirectory("partial-triangle").toFile(), new LmdbStoreConfig("spoc,ospc,psoc,posc").setNativeEvaluationEnabled(true)));
    try (var c = r.getConnection()) {
      var f = c.getValueFactory();
      var a = f.createIRI("urn:a"); var b = f.createIRI("urn:b"); var z = f.createIRI("urn:z"); var d = f.createIRI("urn:d");
      var p = f.createIRI("urn:p"); var q = f.createIRI("urn:q"); var s = f.createIRI("urn:r");
      var u = f.createIRI("urn:sa"); var v = f.createIRI("urn:sb");
      c.begin();
      c.add(b,q,z); c.add(z,s,a);
      c.add(a,p,d); c.add(d,p,b);
      for (int i = 0; i < Integer.parseInt(x[0]); i++) {var n = f.createIRI("urn:n:"+i); c.add(n,p,n); c.add(n,q,n); c.add(n,s,n);}
      c.commit();
      for (String pre : new String[]{"VALUES (?a ?b) { (<urn:a> <urn:b>) (<urn:b> <urn:a>) }"}) {
        String query = "SELECT ?a ?b ?c WHERE { "+pre+" ?a <urn:p> ?b . ?b <urn:q> ?c . ?c <urn:r> ?a .}";
        for (String variant : new String[]{"false", "true", "forced"}) {
          System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled", variant.equals("false") ? "false" : "true");
          var t = (SailTupleQuery)c.prepareTupleQuery(query);
          if (variant.equals("forced")) { t.setForcedLmdbExecutionStrategy("wcoj"); }
          var opened = LmdbNativeLeapfrogJoin.OPENED.get();
          var rows = QueryResults.asList(t.evaluate());
          if (!pre.isEmpty()) System.out.printf("prefix=%s variant=%s wcoj=%d size=%d sample=%s%n", pre, variant, LmdbNativeLeapfrogJoin.OPENED.get() - opened, rows.size(), rows.stream().limit(4).toList());
          else System.out.printf("variant=%s wcoj=%d size=%d%n", variant, LmdbNativeLeapfrogJoin.OPENED.get() - opened, rows.size());
          if (variant.equals("forced") && !pre.isEmpty()) t.explain(Explanation.Level.Optimized).toString().lines().filter(line -> line.contains("NativeRows(arg=")).forEach(System.out::println);
        }
      }
    } finally { r.shutDown(); }
  }
}
