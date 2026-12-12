# PR #6631 review hardening

Review base: `1aca8f652d6fbad7fadcd6f28186e7a5318d64c6`.

## Changes

- Separate bounded asynchronous event and INFO delivery from construction, publication and shutdown. Never use caller-runs delivery. Capture barriers are test/benchmark-only.
- Request cancellation when publication is no longer possible, but retain the worker observation until the completion callback. Abandonment at the bounded close deadline invalidates final work measurements.
- Read the expected epoch before the effective gate, and refresh the gate on contention.
- Capture historical plane metadata and the modeled account gauge at observation time.
- Account for actual worker, applier, completion and maintenance-deferred queue waits as wait residence.
- Restore a reservation fast path: only snapshot enabled milestones, and traverse the parent chain for delivery only when there is a pending log.

## Validation status

Focused regressions were added for blocked terminal/log sinks, visits after cancellation, an interleaved stale gate read, historical plane metadata, explicit queue residence and abandonment. Actual recording and milestone tests now await asynchronous delivery before reading results. The common benchmark harness drains capture delivery outside the timed construction window.

The editing environment has Java 21, no Maven, no Java 25 toolchain and no direct Git checkout access. The repository source was read and updated through GitHub. A standalone JDK 21 Flight Recorder smoke check confirmed that committing an ended span on a delivery thread preserves its duration and the separately captured producer ID. This is not a project test result. Java 25 compilation, formatter verification, regression execution and fresh overhead measurements are pending CI or a suitable build host. No red/green project test report is claimed.

Earlier benchmark results and CI belong to the previously validated revision. The queue bounds and independent sinks are design guarantees, not measurements of transactional or parallel-build overhead. No production paging diagnosis is implied.
