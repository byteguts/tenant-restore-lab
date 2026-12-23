# Tenant restore lab

**Can you bring back one customer without erasing another customer's latest work?**

Forma and Nord use the same project tracker. An operator deletes Forma. Then Nord closes task #201 and records that refund #814 was confirmed. Restoring the whole database to the instant before the deletion would recover Forma and quietly lose Nord's new comment.

This Byteguts lab lets you reproduce the problem on real PostgreSQL 16, inspect two snapshots, and try three ways a selective import can fail. The data is fictional. The refund is text in a comment. No payment is processed.

## Start here

Use Python 3.11 or newer, the Docker CLI and a running Docker engine with Linux containers. Run the commands from this directory. The host needs only the Python standard library. The database, `psql` and backup tools run inside Docker.

```sh
docker pull postgres:16-alpine
python demo814.py
```

On systems where Python 3 is named `python3`, use that command instead. Keep Python assertions enabled. Use a local Docker engine, as each drill creates and stops its own disposable container.

1. Open the loopback URL printed in your terminal. Keep the terminal open. Notice the customer acceptance comment under Forma's task #101.
2. On the Forma account, click **Delete account**, then **Refresh**. Switch to Nord, open task #201, type `Refund #814 confirmed.` and close the task.
3. Click **Restore backup**. Switch between the recovered copy and the live database. Compare Nord's task in the two views.
4. Return to the terminal and press Enter. The first two experiments deliberately trigger errors. Wait for the confirmation that the live rows are unchanged.
5. Select **Live**, then **Restore Forma**. Check task #101 and then Nord's #201. Press Enter in the terminal for the full comparison and once more to close the lab.

**Try the third experiment separately.** Predict whether a foreign key will object to changing a comment's task from 101 to 102. Both tasks exist in the same project.

```sh
python trial3.py
```

**Watch an open transaction in the browser.** Run `python observe_restore.py --pause` to refresh the board between the third and fourth writes. Omit `--pause` to run both [extra checks](EXTRA-CHECKS.md) automatically, including a task title swap that a comments-only comparison misses.

## What you can prove

| Experiment | Deliberate change | Expected result |
| --- | --- | --- |
| Wrong tenant | Move staged project 11 to Nord. The count stays at three. | A tenant check stops the import. |
| Missing task | Point a comment at task 999. | The writer sees three projects and a second connection sees zero. The fourth insert fails with SQLSTATE `23503`. Rollback leaves zero on both connections. |
| Wrong existing task | Attach comment 2 to task 102 instead of 101. | Counts, ownership and foreign keys all pass. A full comparison detects the mistake. Repeating the experiment with a pre-commit comparison stops it. |

The third trial begins with a deliberately committed mistake. It explicitly clears the imported Forma data in the disposable database before repeating the test. A rollback cannot undo a transaction that has already committed. A final run passes correct data through the same checks to show the guard can accept a valid restore.

## How recovery works

```text
time         base backup      last Forma edit       delete Forma       new Nord comment
live     ─────────┬──────────────────●───────────────────×────────────────────●────────▶
                  │                                     │                         ▲
replay            └──── replay archived WAL ──────▶ pause before commit             │
                                                     │                             │
                                                     └── export only Forma ────────┘
```

- **Capture.** [lab.py](lab.py) creates a physical backup and verifies it with `pg_verifybackup`. The last acceptance comment is added *after* the backup. Its presence in the recovered copy tests whether replay reached that change.
- **Recover alongside live.** The fixture records the transaction ID of the deletion. [recover.sh](recover.sh) replays archived write-ahead log (WAL) in a second cluster and pauses before the delete commits. The transaction ID can vary across runs. PostgreSQL recovers the cluster. Tenant selection happens later.
- **Import.** [merge.sql](merge.sql) stages four CSVs and validates their scope before inserting the company, projects, tasks and comments together. The checks expect this fixture's exact counts. They are intentionally incomplete for the third experiment.
- **Verify.** [view.sql](view.sql) orders and nests all four tables. The successful result must match **Forma just before deletion** and **Nord after the new comment**. [trial3.py](trial3.py) also compares the comment rows in both directions before the transaction commits. One moved comment creates two differences, a missing original and an unexpected replacement.

## Repeat without a browser

```sh
python lab.py
python -m unittest -v
```

The first command exercises recovery, restore and refusal of a duplicate import. The integration tests use fresh containers and include the controlled failures above. The interactive demo writes `result.json`, trial 3 writes `trial3.json` and the automated restore writes `evidence.json`. The files include the comment you typed. Use fictional data only. Generated JSON evidence stays local and is ignored by Git. Each repeat replaces the previous output for that command.

## Boundaries

The web app listens on a random loopback port. Its "live" environment is local to the exercise. The database container has networking disabled and uses Unix sockets and an in-memory filesystem in `/drill`. No host directory is mounted. The lab normally stops the container on exit and the container's main process expires after one hour. If interrupted, inspect `docker ps` for the individual `bg-drill-` container.

The demo assumes a known deletion transaction, a small fixed schema, empty target rows for Forma and no concurrent writers during the merge. The third trial saves its reference **after export**, before changing the staged row. It cannot catch a pre-existing error in that reference. A real recovery also needs an independent source of truth, a plan for concurrent edits, object storage, authorization, downstream events and a measured recovery window.

The example explores a problem raised by [Atlassian's April 2022 incident review](https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage). The application and recovery steps here are an independent teaching exercise.