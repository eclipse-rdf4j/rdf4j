package org.eclipse.rdf4j.sail.lmdb.evaluation;
import java.nio.file.*;
import org.eclipse.rdf4j.model.*;
import org.eclipse.rdf4j.repository.sail.*;
import org.eclipse.rdf4j.sail.lmdb.*;
import org.eclipse.rdf4j.sail.lmdb.config.*;
import org.eclipse.rdf4j.query.*;

class FallbackLearning {
  public static void main(String[] x) throws Exception {
    System.setProperty("rdf4j.lmdb.nativeQueryEngine.enabled","true");
    System.setProperty(LmdbNativeAdvisoryLearner.ENABLED_PROPERTY,"true");
    System.setProperty(LmdbNativeHashJoin.MIN_ROWS_PROPERTY,"1");
    System.setProperty(LmdbNativeHashJoin.BYTE_ADMISSION_PROPERTY,"true");
    LmdbNativeHashJoin.queryMemoryOverride = LmdbQueryMemoryManager.createForTesting(1, 1);
    Path dir = Files.createTempDirectory("hash-learn-fallback");
    var r = new SailRepository(new LmdbStore(dir.toFile(), new LmdbStoreConfig("spoc,ospc,psoc,posc").setNativeEvaluationEnabled(true)));
    var seen = LmdbNativeHashJoin.PREFLIGHT_REFUSALS.get();
    var builds = LmdbNativeHashJoin.BUILDS.get();
    try (var c = r.getConnection()) {
      var f = c.getValueFactory();
      var p = f.createIRI("urn:p"); var q = f.createIRI("urn:q");
      c.begin();
      for (int i = 0; i < 100; i++) {var n = f.createIRI("urn:n:"+i); c.add(n,p,f.createIRI("urn:p"+i)); c.add(n,q,f.createIRI("urn:q"+i));}
      c.commit();
      for (int i = 0; i < 8; i++) {
         var t = (SailTupleQuery)c.prepareTupleQuery("SELECT ?a ?b ?c WHERE { ?a <urn:p> ?b . ?a <urn:q> ?c . }");
         t.setForcedLmdbExecutionStrategy("batch(hashJoin)");
         System.out.println("rows="+QueryResults.asList(t.evaluate()).size());
      }
    } finally { r.shutDown(); }
    System.out.println("refusals="+(LmdbNativeHashJoin.PREFLIGHT_REFUSALS.get()-seen)+" builds="+(LmdbNativeHashJoin.BUILDS.get()-builds));
    System.out.println(Files.readString(dir.resolve(LmdbNativeAdvisoryLearner.FILE_NAME)));
  }
}
