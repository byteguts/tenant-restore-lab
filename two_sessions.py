"""Run one writer and an independent reader against the same disposable database."""

from subprocess import PIPE, STDOUT, Popen

from late import count_sql, inserts, invalid_note
from scope import prepare


def experiment(db):
    stage, checks = prepare(db)
    statements = inserts()
    args = [
        "docker",
        "exec",
        "-i",
        db.cid,
        "psql",
        "-X",
        "-qAt",
        "-h",
        "/drill",
        "-p",
        "5432",
        "-d",
        "postgres",
    ]
    with Popen(args, stdin=PIPE, stdout=PIPE, stderr=STDOUT) as writer:

        def execute(query, expected="00000"):
            script = query + "\n\\echo __end__ :SQLSTATE\n"
            writer.stdin.write(script.encode("utf8"))
            writer.stdin.flush()
            lines = []
            for line in writer.stdout:
                value = line.decode("utf8").rstrip()
                if value.startswith("__end__ "):
                    if value.split()[-1] != expected:
                        raise RuntimeError(value + "\n" + "\n".join(lines))
                    return "\n".join(lines)
                lines.append(value)
            raise RuntimeError("Lost writer connection")

        execute("SET statement_timeout = '10s';")
        execute(stage + "\n" + invalid_note + "\n" + checks)
        for statement in statements[:3]:
            execute(statement)
        inside = execute(count_sql)
        outside = db.sql(count_sql)
        print(count_sql)
        print(f"Writer sees {inside}, reader sees {outside}", flush=True)
        if (inside, outside) != ("3", "0") or db.snapshot() != db.after:
            raise RuntimeError("Unexpected visibility before commit")
        reason = execute(statements[3], "23503")
        print("SQLSTATE 23503", reason)
        if "999" not in reason:
            raise RuntimeError("Unexpected foreign key error")
        execute("ROLLBACK;")
        remaining = execute(count_sql)
        print("Writer after ROLLBACK", remaining)
        if remaining != "0" or db.snapshot() != db.after:
            raise RuntimeError("Unexpected state after rollback")
        db.record(
            "visibility and failed fourth INSERT",
            {
                "writer": inside,
                "reader": outside,
                "error": reason,
                "after_rollback": remaining,
            },
        )
        writer.stdin.close()
        if writer.wait(timeout=10) != 0:
            raise RuntimeError("psql exited with error")


if __name__ == "__main__":
    from lab import Lab

    with Lab() as db:
        db.incident()
        db.finish_task()
        db.recover()
        experiment(db)
        db.merge()
        print("PASS: both snapshots match after clean import")
