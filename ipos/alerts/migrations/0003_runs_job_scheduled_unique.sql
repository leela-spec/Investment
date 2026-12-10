-- 0003 (R1 F16): one run record per scheduled slot. Two stacks that point at one database cannot both run a slot: the
-- second INSERT conflicts and OPS treats the slot as done. startup runs have scheduled_for NULL and never conflict.
ALTER TABLE runs ADD CONSTRAINT runs_job_scheduled_for_key UNIQUE (job, scheduled_for);
DROP INDEX IF EXISTS runs_job_sched_idx;  -- the unique constraint's index serves the same lookups
