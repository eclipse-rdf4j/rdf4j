package org.eclipse.rdf4j.sail.lmdb.frontier;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

public class CenterPlanesProbe {
    public static void main(String[] args) throws Exception {
        Path directory = Path.of(args[0]);
        Path explicitPath = directory.resolve("generation-1-shard-00500.fs2s");
        Path inferredPath = directory.resolve("generation-1-shard-00501.fs2s");
        FrontierStatisticsShardDescriptor explicit = write(explicitPath, 500, 0,
                new long[] {1L, 1L, 2L}, new long[] {8L, 9L, 7L},
                new long[] {11L, 12L, 13L}, new long[] {7L, 8L, 9L}, new int[] {2, 0, 1});
        FrontierStatisticsShardDescriptor inferred = write(inferredPath, 501, 1,
                new long[] {1L}, new long[] {7L}, new long[] {14L}, new long[] {7L}, new int[] {0});
        FrontierStatisticsManifest manifest = new FrontierStatisticsManifest(
                1L, -1L, 1L, 1L, 0L, 1L, 30L, List.of(explicit, inferred));
        FrontierLeafProbe left = new FrontierLeafProbe(3, FrontierLeafProbe.PREDICATE, 0L, 7L, 0L, 0L);
        FrontierLeafProbe right = new FrontierLeafProbe(3, FrontierLeafProbe.PREDICATE, 0L, 9L, 0L, 0L);
        FrontierJoinProbe probe = new FrontierJoinProbe(left, 0, right, 0);
        try (FrontierStatisticsShard explicitShard = FrontierStatisticsShard.open(explicitPath);
                FrontierStatisticsShard inferredShard = FrontierStatisticsShard.open(inferredPath)) {
            FrontierCenterIndex index = new FrontierCenterIndex(manifest, Map.of(500, explicitShard, 501, inferredShard), 1);
            System.out.println("actual join = 1, actual rows per left = 0.5");
            System.out.println(index.estimateJoin(probe, 2.0d));
            System.out.println(index.estimateConditionalJoin(probe, 1.0d));
        }
    }

    private static FrontierStatisticsShardDescriptor write(Path path, int id, int plane,
            long[] subjects, long[] predicates, long[] objects, long[] postingPredicates, int[] postingOrdinals)
            throws Exception {
        int rows = subjects.length;
        try (FrontierStatisticsShardWriter writer = new FrontierStatisticsShardWriter(path, 1L, id, 1L, 40L, rows)) {
            writer.addTermColumn(0, subjects, rows);
            writer.addTermColumn(1, predicates, rows);
            writer.addTermColumn(2, objects, rows);
            writer.addTermColumn(3, new long[rows], rows);
            writer.addTermColumn(4, postingPredicates, rows);
            writer.addUnsignedIntColumn(5, postingOrdinals, rows);
            writer.finish();
        }
        return new FrontierStatisticsShardDescriptor(id, FrontierStatisticsTier.JOIN_SAMPLES, true,
                path.getFileName().toString(), Files.size(path), rows, FrontierStatisticsShardKind.CENTER_SAMPLES,
                (long) plane << 32, 0, Long.MAX_VALUE, Long.MAX_VALUE);
    }
}
