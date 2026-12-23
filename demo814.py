"""Interactive terminal companion for the two browser experiments."""

import threading

from lab import HERE, Lab
from scope import prepare, steps
from server import open_site
from two_sessions import experiment


def wait_for_stage(web, stage, prompt):
    while True:
        input(prompt + "  [Enter] ")
        with web.lock:
            if web.lab.stage == stage:
                return
            print(f"Current stage: {web.lab.stage}. Finish the browser steps first.")


def scope_check(db):
    stage, checks = prepare(db)
    dirty = stage + "\n".join(steps) + "\n"
    report = db.sql(dirty + "ROLLBACK;")
    print("Projects, count and mismatched row:", report, sep="\n")
    assert report.splitlines() == ["11|1", "12|1", "13|1", "3", "11|2"]
    try:
        db.sql(dirty + checks)
    except RuntimeError as err:
        if "wrong tenant or incomplete fixture" not in str(err):
            raise
        print("Expected rejection:", str(err).splitlines()[0])
    else:
        raise RuntimeError("The scope check should have rejected the wrong tenant")
    assert db.snapshot() == db.after
    db.record("refused mixed project, rollback verified", True)


def run():
    latest = (HERE / "latest.sql").read_text(encoding="utf-8")
    with Lab() as db, open_site(db) as web:
        web.checking = True
        thread = threading.Thread(target=web.serve_forever, daemon=True)
        thread.start()
        try:
            print("http://" + web.addr + "/", flush=True)
            wait_for_stage(
                web,
                "recovered",
                "Delete Forma, add Nord's test result and restore the backup.",
            )
            with web.lock:
                for label, past in [("Backup", True), ("Live", False)]:
                    print(label, db.sql(latest, past), flush=True)
                scope_check(db)
                experiment(db)
                web.checking = False

            print("Rejected. Live data unchanged.", flush=True)
            wait_for_stage(web, "merged", "Restore Forma from the live view.")
            with web.lock:
                assert db.snapshot() == [db.before[0], db.after[0]]
                print("After import", db.sql(latest))
                for company in db.final:
                    print(company["name"], "OK")
                db.evidence(HERE / "result.json")
            input("Check both accounts in the browser. Press Enter to stop. ")
        finally:
            web.shutdown()
            thread.join(timeout=3)


if __name__ == "__main__":
    run()
