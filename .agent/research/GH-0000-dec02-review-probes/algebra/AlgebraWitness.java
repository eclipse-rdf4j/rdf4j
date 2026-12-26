import java.nio.file.*;
import java.util.*;
import org.eclipse.rdf4j.model.impl.SimpleValueFactory;
import org.eclipse.rdf4j.query.algebra.*;
import org.eclipse.rdf4j.query.parser.ParsedTupleQuery;
import org.eclipse.rdf4j.repository.sail.*;
import org.eclipse.rdf4j.sail.Sail;
import org.eclipse.rdf4j.sail.memory.MemoryStore;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;

public class AlgebraWitness {
  static StatementPattern st(String s,String p,String o) {
     return new StatementPattern(Var.of(s),Var.of("pred"+p,SimpleValueFactory.getInstance().createIRI("urn:"+p),true),Var.of(o));
  }
  static TupleExpr limitedTuple() {return new QueryRoot(new Slice(new LeftJoin(st("s","p","t"),st("s","supplies","extra")),0,1));}
  static TupleExpr hoist() {return new QueryRoot(new Join(new Filter(new LeftJoin(st("s","p","t"),st("s","missing","x")),new Compare(Var.of("x"),Var.of("t"),Compare.CompareOp.EQ)), st("s","supplies","x")));}
  public static void main(String[] args) throws Exception {
    for(Sail s:List.of(new MemoryStore(), new LmdbStore(Files.createTempDirectory(Path.of(args[0]),"algebra").toFile()),
       new LmdbStore(Files.createTempDirectory(Path.of(args[0]),"native").toFile(),new LmdbStoreConfig().setNativeEvaluationEnabled(true)))) {
      var rep=new SailRepository(s); rep.init();
      try(var c=rep.getConnection()) {
        var f=c.getValueFactory();
        for(var p:List.of("p","supplies")) c.add(f.createIRI("urn:s"),f.createIRI("urn:"+p),f.createIRI("urn:o"));
        for(var q:List.of(limitedTuple(),hoist())) {
          var tuple=new SailTupleQuery(new ParsedTupleQuery(q),c);
          try(var res=tuple.evaluate()) {System.out.println("PROBE "+s.getClass().getSimpleName()+" "+q.getSignature()+" "+((QueryRoot)q).getArg().getSignature()+" "+res.stream().toList());}
          catch(RuntimeException e) {System.out.println("PROBE ERR "+e); e.printStackTrace(System.out);}
        }
        String parsed="SELECT * WHERE { ?s <urn:p> ?t OPTIONAL { ?s <urn:supplies> ?extra } } LIMIT 1";
        try(var res=c.prepareTupleQuery(parsed).evaluate()){System.out.println("PROBE parsed LIMIT "+s.getClass().getSimpleName()+" "+res.stream().toList());}
        for(var cond:List.of("RAND()<0 || \"false\"","RAND()<0 || 2")) {
          try(var res=c.prepareTupleQuery("SELECT ?s WHERE { ?s <urn:p> ?o FILTER("+cond+") }").evaluate()) {System.out.println("PROBE EBV "+s.getClass().getSimpleName()+" "+cond+" "+res.stream().toList());}
          catch(RuntimeException e) {System.out.println("PROBE ERR EBV "+s.getClass().getSimpleName()+" "+e);e.printStackTrace(System.out);}
        }
      } finally {rep.shutDown();}
    }
  }
}
