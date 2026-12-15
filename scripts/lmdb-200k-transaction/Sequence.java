/*******************************************************************************
 * Copyright (c) 2026 Eclipse RDF4J contributors.
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.BitSet;
import java.util.Comparator;
import java.util.HexFormat;
import jdk.jfr.Recording;
import org.eclipse.rdf4j.common.concurrent.locks.Properties;
import org.eclipse.rdf4j.common.transaction.IsolationLevels;
import org.eclipse.rdf4j.model.IRI;
import org.eclipse.rdf4j.model.impl.SimpleValueFactory;
import org.eclipse.rdf4j.repository.RepositoryConnection;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;
import org.eclipse.rdf4j.sail.lmdb.config.LmdbStoreConfig;

/** One fresh LMDB store per sequence. All times in nanoseconds. */
public final class Sequence {
    final int n;
    Sequence(int n) {
        require(n > 0, "empty cohort");
        this.n = n;
    }
    static final long TRIPLE_MIB = Long.getLong("tripleMiB", 5120L);
    static final long VALUE_MIB = Long.getLong("valueMiB", 125615L);
    static final SimpleValueFactory VF = SimpleValueFactory.getInstance();
    static final IRI P = VF.createIRI("urn:r:trial");
    static final boolean GC_MARKERS = Boolean.getBoolean("gcMarkers");

    IRI[] terms(String prefix) {
        IRI[] result = new IRI[n];
        for (int i = 0; i < n; i++) result[i] = VF.createIRI(prefix + i);
        return result;
    }

    static SailRepository open(Path dir) {
        var config = new LmdbStoreConfig("spoc,posc").setForceSync(false)
                .setTripleDBSize(TRIPLE_MIB << 20).setValueDBSize(VALUE_MIB << 20);
        var repository = new SailRepository(new LmdbStore(dir.toFile(), config));
        repository.init();
        return repository;
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static String prefix(String role, int batch) {
        return "urn:r:fresh-" + role + "-" + batch + ":";
    }

    void verify(RepositoryConnection c, int committedBatch) {
        var seen = new BitSet(n);
        String s = prefix("s", committedBatch);
        String o = prefix("o", committedBatch);
        try (var rows = c.getStatements(null, null, null, false)) {
            while (rows.hasNext()) {
                var st = rows.next();
                String subject = st.getSubject().stringValue();
                require(st.getSubject() instanceof IRI && subject.startsWith(s), "unexpected subject");
                int i = Integer.parseInt(subject, s.length(), subject.length(), 10);
                require(i >= 0 && i < n && !seen.get(i) && subject.equals(s + i)
                        && st.getPredicate().equals(P) && st.getObject() instanceof IRI
                        && st.getObject().stringValue().equals(o + i) && st.getContext() == null,
                        "wrong or duplicate quad");
                seen.set(i);
            }
        }
        require(seen.cardinality() == n, "missing committed statement");
    }

    void stage(RepositoryConnection c, IRI[] ss, IRI[] oo) {
        c.begin(IsolationLevels.SERIALIZABLE);
        for (int i = 0; i < n; i++) c.add(ss[i], P, oo[i]);
    }

    static void prepare(RepositoryConnection c) { c.prepare(); }
    static void rollback(RepositoryConnection c) { c.rollback(); }
    static void commit(RepositoryConnection c) { c.commit(); }

    long transaction(RepositoryConnection c, int round, int step) {
        int batch = 3 * round + step;
        IRI[] ss = terms(prefix("s", batch));
        IRI[] oo = terms(prefix("o", batch));
        // Optional diagnostics only. Bean reads and formatting stay outside every measured phase.
        GcMark before = GC_MARKERS ? GcMark.capture() : null;
        long a = System.nanoTime();
        stage(c, ss, oo);
        long b = System.nanoTime();
        long d;
        if (step == 1) {
            d = b;
            commit(c);
        } else {
            prepare(c);
            d = System.nanoTime();
            rollback(c);
        }
        long e = System.nanoTime();
        GcMark after = GC_MARKERS ? GcMark.capture() : null;
        System.out.printf("TX,%d,%d,%d,%d,%d,%d%n", round, step, b-a, d-b, e-d, e-a);
        if (before != null) {
            long originNs = before.midpointNs();
            System.out.printf("CLOCK,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n", round, step,
                    before.uptimeMs(), before.uncertaintyNs(), a-originNs, b-originNs, d-originNs, e-originNs,
                    after.count()-before.count(), after.millis()-before.millis());
        }
        return e - a;
    }

    private record GcMark(long uptimeMs, long midpointNs, long uncertaintyNs, long count, long millis) {
        private static final class Beans {
            static final java.lang.management.RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
            static final java.util.List<java.lang.management.GarbageCollectorMXBean> collectors = ManagementFactory.getGarbageCollectorMXBeans();
        }

        static GcMark capture() {
            long count = 0, millis = 0;
            for (var collector : Beans.collectors) {
                count += Math.max(0, collector.getCollectionCount());
                millis += Math.max(0, collector.getCollectionTime());
            }
            // JDK uptime has millisecond precision. The bracketing span bounds the cost of the query itself.
            long a = System.nanoTime();
            long uptime = Beans.runtime.getUptime();
            long b = System.nanoTime();
            return new GcMark(uptime, a + (b-a)/2, 1_000_000 + (b-a)/2, count, millis);
        }
    }

    void sequence(Path dir, int round, boolean warm) {
        long total;
        var repo = open(dir);
        try (var c = repo.getConnection()) {
            total = transaction(c, round, 0);
            require(c.size() == 0, "first rollback visible");
            total += transaction(c, round, 1);
            require(c.size() == n, "wrong size after commit");
            total += transaction(c, round, 2);
            verify(c, 3 * round + 1);
        } finally {
            repo.shutDown();
        }
        repo = open(dir);
        try (var c = repo.getConnection()) {
            verify(c, 3 * round + 1);
        } finally {
            repo.shutDown();
        }
        System.out.printf("%s,%d,%d,REOPEN_ORACLE_OK%n", warm ? "WARM" : "RESULT", round, total);
    }

    static void provenance(Class<?> type) throws Exception {
        var sha = MessageDigest.getInstance("SHA-256");
        try (var in = type.getResourceAsStream(type.getSimpleName() + ".class")) {
            require(in != null, "missing class");
            System.out.println("CLASS," + type.getName() + "," + HexFormat.of().formatHex(sha.digest(in.readAllBytes())));
        }
    }

    void run(int round, boolean warm) throws Exception {
        Path dir = Files.createTempDirectory("rdf4j-seq-");
        try {
            sequence(dir, round, warm);
        } finally {
            try (var files = Files.walk(dir)) {
                for (Path path : files.sorted(Comparator.reverseOrder()).toList()) Files.delete(path);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        int n = Integer.getInteger("n", 200_000);
        int warm = Integer.parseInt(args[0]);
        int runs = Integer.parseInt(args[1]);
        require(warm >= 0 && runs > 0 && n > 0, "invalid arguments");
        System.out.printf("CONFIG,%s,%d,%d,%d,%d,%d,%b%n", System.getProperty("java.runtime.version"),
                n, TRIPLE_MIB, VALUE_MIB, Runtime.getRuntime().maxMemory(),
                Runtime.getRuntime().availableProcessors(), Properties.lockTrackingEnabled());
        provenance(LmdbStore.class);
        provenance(SailRepository.class);
        for (String name : new String[]{"model.impl.DynamicModel", "sail.base.Changeset",
                "sail.lmdb.ValueStore", "sail.lmdb.TripleStore", "sail.lmdb.LmdbSailStore"}) {
            provenance(Class.forName("org.eclipse.rdf4j." + name));
        }
        try (Recording recording = args.length > 2 ? new Recording() : null) {
            for (int round = 0; round < warm + runs; round++) {
                if (recording != null && round == warm) {
                    recording.enable("jdk.CPUTimeSample").with("throttle", "1ms").withStackTrace();
                    recording.start();
                }
                new Sequence(n).run(round, round < warm);
            }
            if (recording != null) {
                recording.stop();
                recording.dump(Path.of(args[2]));
            }
        }
    }
}
