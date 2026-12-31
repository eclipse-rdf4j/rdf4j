import java.nio.file.*;
import java.util.*;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.sail.memory.MemoryStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.Sail;
public class QueryWitness {
  public static void main(String[] args) throws Exception {
    var queries = List.of(
      "SELECT ?s WHERE { ?s :p ?o FILTER(\"false\") }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(\"test\") }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(2) }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(0) }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(\"false\"^^<http://www.w3.org/2001/XMLSchema#boolean>) }",
      "SELECT ?s ?x WHERE { { ?s :p ?t OPTIONAL { ?s :missing ?x } FILTER(?x = ?t) } ?s :supplies ?x }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(RAND() < 0 || \"false\") }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(RAND() < 0 || 2) }",
      "SELECT ?s WHERE { ?s :p ?o FILTER(RAND() < 0 || \"apple\") }",
      "SELECT ?s ?x WHERE { { { ?s :p ?t } UNION { ?s :missing ?x } FILTER(?x = ?t) } ?s :supplies ?x }"
    );
    for (Sail sail: List.of(new MemoryStore(), new LmdbStore(Files.createTempDirectory(Path.of(args[0]),"store").toFile()))) {
      var repository=new SailRepository(sail);
      repository.init();
      try (var c=repository.getConnection()) {
        var f=c.getValueFactory();
        for (var p: List.of("p", "supplies")) c.add(f.createIRI("urn:s"), f.createIRI("urn:"+p),f.createIRI("urn:o"));
        for (var q: queries) {
          try (var rows=c.prepareTupleQuery("PREFIX : <urn:> "+q).evaluate()) {
            System.out.println(sail.getClass().getSimpleName()+" "+q+" => "+rows.stream().toList());
          } catch (RuntimeException e) {
            System.out.println(sail.getClass().getSimpleName()+" "+q+" => "+e);
            if(q.contains("test")) e.printStackTrace(System.out);
          }
        }
      } finally {repository.shutDown();}
    }
  }
}
