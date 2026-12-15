/*******************************************************************************
 * Copyright (c) 2026 Eclipse RDF4J contributors.
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import jdk.jfr.Recording;
import org.eclipse.rdf4j.common.concurrent.locks.Properties;
import org.eclipse.rdf4j.repository.sail.SailRepository;
import org.eclipse.rdf4j.sail.lmdb.LmdbStore;

/** One timed leg per transaction, one fresh store per cycle. See Sequence for the exact oracle. */
public final class Doubling {
    static final String DEFAULT_SIZES = "16,32,64,128,256,512,1024,2048,4096,8192,16384,32768,65536,131072,200000,262144";

    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.ROOT);
        int[] sizes = Arrays.stream(System.getProperty("sizes", DEFAULT_SIZES).split(","))
                .mapToInt(Integer::parseInt).sorted().distinct().toArray();
        int warm = Integer.parseInt(args[0]);
        int runs = Integer.parseInt(args[1]);
        int small = Integer.getInteger("smallRuns", runs);
        int medium = Integer.getInteger("mediumRuns", runs);
        Sequence.require(warm >= 0 && runs > 0 && small >= runs && medium >= runs, "invalid run count");
        System.out.printf("MATRIX,%s,%d,%d,%d,%d,%b,%d,%d,%d,%d%n", System.getProperty("java.runtime.version"),
                Sequence.TRIPLE_MIB, Sequence.VALUE_MIB, Runtime.getRuntime().maxMemory(),
                Runtime.getRuntime().availableProcessors(), Properties.lockTrackingEnabled(), warm, runs, medium, small);
        System.out.print("COHORTS");
        for (int size : sizes) System.out.print("," + size);
        System.out.println();
        Sequence.provenance(LmdbStore.class);
        Sequence.provenance(SailRepository.class);
        for (String name : new String[]{"model.impl.DynamicModel", "sail.base.Changeset",
                "sail.lmdb.ValueStore", "sail.lmdb.TripleStore", "sail.lmdb.LmdbSailStore"}) {
            Sequence.provenance(Class.forName("org.eclipse.rdf4j." + name));
        }
        int round = 0;
        // Warm large transaction code as well as small calls before scoring any size.
        for (int w = 0; w < warm; w++) {
            for (int i = sizes.length - 1; i >= 0; i--) {
                System.out.printf("SIZE,%d,%d%n", round, sizes[i]);
                new Sequence(sizes[i]).run(round++, true);
            }
        }
        try (Recording recording = args.length > 2 ? new Recording() : null) {
            if (recording != null) {
                recording.enable("jdk.CPUTimeSample").with("throttle", "1ms").withStackTrace();
                recording.start();
            }
            // Interleave sizes and alternate direction, so a single capacity or GC transition
            // cannot systematically coincide with one size. The data keys are arm-independent.
            for (int pass = 0; pass < Math.max(small, medium); pass++) {
                for (int k = 0; k < sizes.length; k++) {
                    int n = sizes[(pass & 1) == 0 ? k : sizes.length - 1 - k];
                    int count = n <= 1024 ? small : n <= 16384 ? medium : runs;
                    if (pass >= count) continue;
                    System.out.printf("SIZE,%d,%d%n", round, n);
                    new Sequence(n).run(round++, false);
                }
            }
            if (recording != null) {
                recording.stop();
                recording.dump(Path.of(args[2]));
            }
        }
    }
}
