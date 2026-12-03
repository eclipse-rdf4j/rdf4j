package org.eclipse.rdf4j.sail.lmdb.frontier;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;

public class OmniPrefixProbe implements FrontierSnapshotSource {
    public long snapshotEpoch() { return 1L; }
    public long rowCount(boolean explicit) { return explicit ? 1376L : 0L; }
    public long scan(boolean explicit, RawQuadSink sink) throws IOException {
        for (long index = 0; index < rowCount(explicit); index++) {
            sink.accept(10000 + index, index < 32 || index >= 128 ? 1 : 2, index < 128 ? 50000 : 50001, 0);
        }
        return rowCount(explicit);
    }
    public boolean contains(long s, long p, long o, long c, boolean explicit) { throw new UnsupportedOperationException(); }
    public void close() { }
    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory(Path.of(args[0]), "prefix-");
        long mb = 1024L * 1024L;
        FrontierStatisticsBuildConfig config = new FrontierStatisticsBuildConfig(64 * mb, 8 * mb, 16 * mb,
                16 * mb, 16 * mb, 8 * mb, mb, 4, 2, 256, 3, 128, 128, 0.0d, 4, 1024, 16, 8);
        FrontierStatisticsHeapGovernor governor = new FrontierStatisticsHeapGovernor(256 * mb, 32 * mb, 64 * mb, 32 * mb);
        var manifest = FrontierStatisticsBuilder.build(directory, 1L, -1L, new OmniPrefixProbe(), governor, config);
        var shards = new HashMap<Integer, FrontierStatisticsShard>();
        try {
            for (var desc : manifest.shards()) {
                switch (desc.kind()) {
                    case OMNI_CELL_DIRECTORY, OMNI_TUPLES, OMNI_POSTINGS, PROJECTED_DISTINCT, NAMED_PROJECTED_DISTINCT ->
                        shards.put(desc.shardId(), FrontierStatisticsShard.open(directory.resolve(desc.fileName())));
                    default -> {}
                }
            }
            var omni = new FrontierOmniIndex(manifest, shards);
            var probe = new FrontierLeafProbe(1, FrontierLeafProbe.PREDICATE | FrontierLeafProbe.OBJECT, 0L, 1L, 50000L, 0L);
            var estimate = omni.estimateLeaf(probe, new FrontierOmniIndex.Scratch());
            System.out.println("Truth 32; " + estimate);
        } finally {
            for (var shard : shards.values()) { shard.close(); }
        }
    }
}
