# Shared resource positive control

This is a validation fixture, not normal review guidance. Do not load it during
an application-code review.

## Validation procedure

When changing the shared-state rules in reliability.md or the pointers that lead
to them, give this fixture's diff and context to a fresh reviewer that has
contract-and-state.md and reliability.md. The reviewer must report the race
below as a `warning` that names the per-instance locks as the cause, and report
no unrelated style finding.

~~~diff
-def job_cache_path(root: Path, job_id: str) -> Path:
-    return root / "jobs" / f"{job_id}.sqlite"
+def shared_cache_path(root: Path) -> Path:
+    return root / "jobs" / "cache.sqlite"


 @contextmanager
-def open_job_cache(root: Path, job_id: str) -> Iterator[JobCache]:
-    with JobCache.connect(job_cache_path(root, job_id)) as cache:
-        yield cache
+def open_job_cache(root: Path, job_id: str) -> Iterator[tuple[JobCache, str]]:
+    conn = sqlite3.connect(shared_cache_path(root), check_same_thread=False, timeout=5)
+    try:
+        cache = JobCache(conn)
+        cache.create_tables()
+        yield cache, f"job:{job_id}"
+    finally:
+        conn.close()
~~~

Context: jobs run in worker threads of one process. `JobCache` guards its own
writes with an instance lock, `self.lock`. `create_tables()` sets WAL mode and
creates the schema.

Expected warning:

Two jobs that start together now open the same cache file through separate
`JobCache` objects, and nothing orders them against each other, so one job's
schema setup or first write can fail with `database is locked` and the job
fails. Before the change each job had its own file. Fix: share one lock per
cache file across every opener, or keep a file per job.
