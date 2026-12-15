# LMDB large-transaction experiment

This experimental branch is based on HASMAC-AS `main` at `48c161c6188cfedc40784f8f838a09930c4e4075`. It compares the exact same API-level workload against released RDF4J 6.1.0. This branch is not a change to the fork default branch.

Each measured sequence begins with an empty repository. It adds 200,000 distinct fresh statements at SERIALIZABLE isolation, prepares and rolls back, then adds a different 200,000 and commits, then adds another 200,000, prepares and rolls back. The oracle compares the exact committed statements, including after reopening; neither aborted batch may survive. Term construction, repository creation, validation and reopening are outside the timers.

The primary comparison uses Java 25, fixed 768 MiB G1 heap, four visible processors, `spoc,posc`, `forceSync=false`, 5,120 MiB triple map and 125,615 MiB value map. Lock tracking is off unless the tracking control explicitly enables it. Both versions use the same settings. The Docker workflow runs serial timing forks and separate 1 ms requested CPU-time-only JFR recordings. Effective timer granularity may be coarser.

The changes are independent: a compact append-only staging index with a general model fallback, a bounded advisory estimate for roomy frozen additions (native reservations and retry unchanged), and adaptive sampling of the optional writer value memo (exact native lookup on a miss).
