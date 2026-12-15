# LMDB large-transaction experiment

This experimental branch is based on HASMAC-AS `main` at `48c161c6188cfedc40784f8f838a09930c4e4075`. It compares the exact same API-level workload against released RDF4J 6.1.0. This branch is not a change to the fork default branch.

Each measured sequence begins with an empty repository. It adds 200,000 distinct fresh statements at SERIALIZABLE isolation, prepares and rolls back, then adds a different 200,000 and commits, then adds another 200,000, prepares and rolls back. The oracle compares the exact committed statements, including after reopening; neither aborted batch may survive. Term construction, repository creation, validation and reopening are outside the timers.

The primary comparison uses Java 25, fixed 768 MiB G1 heap, four visible processors, `spoc,posc`, `forceSync=false`, 5,120 MiB triple map and 125,615 MiB value map. Lock tracking is off unless the tracking control explicitly enables it. Both versions use the same settings. The Docker workflow runs serial timing forks and separate 1 ms requested CPU-time-only JFR recordings. Effective timer granularity may be coarser.

The changes are independent: a compact append-only staging index with a general model fallback, a bounded advisory estimate for roomy frozen additions (native reservations and retry unchanged), and adaptive sampling of the optional writer value memo (exact native lookup on a miss).

## Size sweep

Run from the repository root with a JDK 25 that supports the Linux CPU-time sampler.
Each classpath file contains just the value returned by Maven's dependency:build-classpath
for a consumer of rdf4j-repository-sail and rdf4j-sail-lmdb at that revision.
See the experiment workflow for exact classpath construction and the pinned Docker image.

    bash scripts/lmdb-200k-transaction/matrix.sh release.cp candidate.cp evidence
    python3 scripts/lmdb-200k-transaction/matrix.py evidence
    python3 scripts/lmdb-200k-transaction/matrix.py evidence tracking

The sweep uses both 10 MiB starting maps, normal feature defaults, fresh repositories,
all doublings from 16 through 262,144 statements per leg, and a 200,000 control.
It alternates ascending/descending size passes. The two unprofiled, lock-off forks per
arm run in ABBA order. Per fork: three complete warmup passes, then 61 scored cycles
per size through 1,024, 17 through 16,384 and five above that. Timing is recorded in
nanoseconds in TX lines: round, leg (0, 1, 2), begin-and-add, explicit prepare or zero,
end (rollback or commit), total. SIZE identifies the round and statements per leg.
The report uses medians of complete transaction times in microseconds, never sums
of phase medians. The last column requires all three leg medians below 115% of
their own release reference, independent of cycle speed. A negative delta means faster.

One lock-tracked and one CPU-profiled run per arm are separate diagnostics, never
pooled with primary timings. Recordings also contain setup and verification work;
use Sequence.transaction stacks to attribute foreground transaction cost. Worker
samples need separate treatment. The requested CPU-time interval is 1 ms; inspect
the actual distribution before inferring fine-grained timing. The harness does
not request allocation events. For exploratory runs, override SIZES (comma-separated),
WARM, RUNS, SMALL, MEDIUM or use CONTROLS=no. Use a new output directory per run.

The report separates the legacy “each leg less than 15% slower than 6.1.0” threshold from the stricter “each leg faster” goal. The summed cycle cannot hide a slow leg. Cohort coverage and the class fingerprints within each arm are checked before reporting either.

The Docker workflow follows the primary matrix with a separate low-sample feasibility check at 524,288 and 1,048,576 statements under the same heap and map settings. These are separate ABBA forks (four scored cycles per arm and size), not a replacement for the primary matrix or its CPU and lock controls.
