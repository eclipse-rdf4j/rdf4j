package org.eclipse.rdf4j.sail.lmdb.frontier;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class ProjectedPlanesProbe implements FrontierSnapshotSource {
    public long snapshotEpoch() { return 1L; }
    public long rowCount(boolean explicit) { return explicit ? 100L : 1000L; }
    public long scan(boolean explicit, RawQuadSink sink) throws IOException {
        for (long index = 0; index < rowCount(explicit); index++) {
            sink.accept(explicit ? 10000 + index : 20000, explicit ? 1 : 100 + index, 50000, 0);
        }
        return rowCount(explicit);
    }
    public boolean contains(long s, long p, long o, long c, boolean explicit) {
        return o == 50000 && c == 0 && (explicit ? s >= 10000 && s < 10100 && p == 1 : s == 20000 && p >= 100 && p < 1100);
    }
    public void close() { }
    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory(Path.of(args[0]), "proj-");
        long mb = 1024L * 1024L;
        FrontierStatisticsBuildConfig config = new FrontierStatisticsBuildConfig(64 * mb, 8 * mb, 16 * mb,
                16 * mb, 16 * mb, 8 * mb, mb, 4, 2, 256, 3, 100, 100, 0.0d, 4, 1024, 16, 8);
        FrontierStatisticsHeapGovernor governor = new FrontierStatisticsHeapGovernor(256 * mb, 32 * mb, 64 * mb, 32 * mb);
        var manifest = FrontierStatisticsBuilder.build(directory, 1L, -1L, new ProjectedPlanesProbe(), governor, config);
        new FrontierStatisticsManifestStore(directory, NioFrontierFileOps.INSTANCE).publish(manifest);
        try (var service = LmdbStatisticsService.open(directory, governor, 1024 * mb, 60_000L)) {
            for (int planeMask : new int[] {1, 2, 3}) {
                FrontierLeafProbe probe = new FrontierLeafProbe(planeMask, FrontierLeafProbe.OBJECT, 0L, 0L, 50000L, 0L);
                System.out.println("planeMask=" + planeMask + ", leaf=" + service.estimateLeaf(1L, probe));
                System.out.println("planeMask=" + planeMask + ", subjects=" + service.estimateProjectedDistinct(1L, probe, 0));
            }
        }
    }
}
