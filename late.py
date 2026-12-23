"""A deliberate bad reference, confined to the temporary table in the lab."""

from lab import HERE
from scope import prepare

count_sql = "SELECT count(*) FROM projects WHERE firm = 1;"
invalid_note = (
    "UPDATE n SET task = 999 WHERE firm=1 AND project=11 AND task=101 AND id=2;"
)


def inserts():
    queries = [
        q
        for q in (HERE / "merge.sql").read_text(encoding="utf-8").splitlines()
        if q.startswith("INSERT INTO ")
    ]
    assert len(queries) == 4
    return queries


def exercise(db):
    stage, checks = prepare(db)
    prefix = stage + invalid_note + "\n" + checks + "\n"
    commands = inserts()
    first = prefix + "\n".join(commands[:3]) + "\n"
    assert db.sql(first + count_sql + "\nROLLBACK;") == "3"
    print("Inside transaction: 3 projects")
    try:
        db.sql(first + commands[3] + "\nCOMMIT;")
    except RuntimeError as err:
        if "violates foreign key constraint" not in str(err):
            raise
        print(str(err).splitlines()[0])
    else:
        raise AssertionError("Expected foreign key rejection")
    assert db.sql(count_sql) == "0" and db.snapshot() == db.after
    print("After failure: 0 projects. Nord unchanged.")
    db.record("last insert refused, all live records unchanged", True)
