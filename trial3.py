"""Can a valid foreign key point to the wrong task? Run python trial3.py."""

from lab import HERE, Lab


def read(name):
    return (HERE / name).read_text(encoding="utf-8")


def run(evidence=HERE / "trial3.json"):
    if not __debug__:
        raise RuntimeError("Run Python without -O to keep fixture checks enabled.")

    # Use the same merge script as the first two trials. Insert the fault after
    # loading the CSV files and run the guard just before the transaction ends.
    stage, guard = read("merge.sql").split("DO $$", 1)
    insert = "DO $$" + guard.split("COMMIT;")[0]
    reference = "CREATE TEMP TABLE reference_notes AS SELECT * FROM n;\n"
    dirty = stage + reference + read("change.sql") + "\n" + insert
    clean = stage + reference + insert
    check = "\n".join(
        read(f) for f in ("differences.sql", "check_diff.sql", "decision.sql")
    )

    with Lab() as db:
        db.incident()
        db.finish_task("Refund #814 confirmed.")
        db.recover()
        print("Replay paused before commit of transaction", db.xid)
        db.export()

        # The target task exists in the same project. All baseline checks pass.
        db.sql(dirty + "COMMIT;")
        broken = db.snapshot()
        assert broken[0] != db.before[0] and broken[1] == db.after[0]
        row = db.sql(
            "SELECT task,body FROM notes WHERE firm=1 AND project=11 AND id=2;"
        )
        assert row.startswith("102|")
        count = db.sql("SELECT count(*) FROM notes WHERE firm=1;")
        assert count == "2"
        print(f"Committed {count} comments. Comment 2 now points at {row}")
        db.record("wrong association committed", broken)

        # The first transaction has already committed. Reset the fixture
        # explicitly before repeating the attempt with the additional check.
        db.sql("DELETE FROM firms WHERE id=1;")
        assert db.snapshot() == db.after
        diff = db.sql(dirty + check)
        print("Missing and unexpected rows, followed by the decision")
        print(diff)
        assert "101|" in diff and "102|" in diff and diff.endswith("ROLLBACK")
        assert db.snapshot() == db.after
        assert db.sql("SELECT count(*) FROM projects WHERE firm=1;") == "0"
        db.record("wrong association refused and live state verified", diff)

        # Positive control. Keep the same guard and remove just the injected fault.
        decision = db.sql(clean + check)
        assert decision == "COMMIT"
        final = db.snapshot()
        assert final == [db.before[0], db.after[0]]
        db.record("correct import committed", final)
        db.evidence(evidence)
        print("PASS | clean import committed, both tenants match their expected states")


if __name__ == "__main__":
    run()
