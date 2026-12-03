# Agent d (second run): runtime feedback, 16 cases
See final report. Converted to paired read (class 1): LegacyFileLifecycle x2 (also reopen estimate), ClosePersistence, PublicationCache (partly), CommittedFailure.
Class 2-wait: RolledBack#learningResumes (explicit frontier rebuild after commit + converged plan refresh).
Class 3 defect fixed: LmdbSailStore commit catch branch (committed-with-exception) now degrades learned state: Recovery x2, CommittedFailure.
Class 2-buffer (unchanged): 8 Deferred* cases. PublicationCache: undecided (leoRevision does not change during a held commit).
Evidence tags: d-f1 (baseline), d-f2, d-f3, d-f4, d-f5, d-f6 (green), d-final.
