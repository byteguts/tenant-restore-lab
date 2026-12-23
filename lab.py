"""An isolated, disposable PostgreSQL recovery drill. Only Python and Docker required."""

import json
import pathlib
import re
import secrets
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
IMAGE = "postgres:16-alpine"


def docker(*args, data=None, limit=120):
    p = subprocess.run(
        ["docker", *args],
        input=data.encode("utf8") if data else None,
        capture_output=True,
        check=False,
        timeout=limit,
    )
    if p.returncode:
        raise RuntimeError((p.stderr + p.stdout)[-2200:].decode("utf8", "replace"))
    return p.stdout.decode("utf8").strip()


class Lab:
    def __init__(self):
        if not __debug__:
            raise RuntimeError("Run Python without -O so all lab checks are enabled.")
        self.name = "bg-drill-" + secrets.token_hex(7)
        self.cid = None
        self.stage = "new"
        self.events = []

    def __enter__(self):
        self.cid = docker(
            "run",
            "--rm",
            "--pull=never",
            "-d",
            "--name",
            self.name,
            "--network",
            "none",
            "--tmpfs",
            "/drill:rw,nosuid,nodev,size=640m,uid=70,gid=70,mode=0700",
            "--user",
            "postgres",
            "--entrypoint",
            "sleep",
            IMAGE,
            "3600",
        )
        assert re.fullmatch("[a-f0-9]{64}", self.cid)
        try:
            self.shell((HERE / "start.sh").read_text(encoding="utf8"))
            self.sql((HERE / "schema.sql").read_text(encoding="utf8"))
            self.shell(
                "pg_basebackup -h /drill -p 5432 -D /drill/past -X stream -c fast\npg_verifybackup /drill/past"
            )
            self.sql("INSERT INTO notes VALUES(1,11,101,2,'Customer signed off.');")
            self.stage = "ready"
            self.before = self.snapshot()
            self.record("base verified + new write in WAL", self.before)
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *args):
        if self.cid:
            docker("stop", "-t", "1", self.cid)
            self.cid = None

    def shell(self, code):
        return docker(
            "exec", "-i", self.cid, "sh", "-seu", data="cd /drill\n" + code + "\n"
        )

    def sql(self, code, past=False):
        return docker(
            "exec",
            "-i",
            self.cid,
            "psql",
            "-X",
            "-v",
            "ON_ERROR_STOP=1",
            "-h",
            "/drill",
            "-p",
            "5433" if past else "5432",
            "-d",
            "postgres",
            "-qAt",
            data=code + "\n",
        )

    def snapshot(self, past=False):
        return json.loads(
            self.sql((HERE / "view.sql").read_text(encoding="utf8"), past)
        )

    def record(self, label, data):
        self.events.append({"step": label, "data": data})

    def require(self, stage):
        if self.stage != stage:
            raise ValueError(f"Expected {stage}, got {self.stage}")

    def incident(self):
        self.require("ready")
        # Fixed disposable fixture only. One transaction ID, not a time estimate.
        self.xid = self.sql("""BEGIN;
          SELECT pg_current_xact_id();
          DELETE FROM firms WHERE id=1 AND name='Forma';
          COMMIT;""")
        assert self.xid.isdigit()
        self.stage = "incident"
        d = self.snapshot()
        assert len(d) == 1 and d[0] == self.before[1]
        self.record("deleted Forma, xid " + self.xid, d)

    def finish_task(self, note="Refund test passed."):
        self.require("incident")
        if (
            not isinstance(note, str)
            or not 1 <= len(note.strip()) <= 180
            or any(ord(c) < 32 for c in note)
        ):
            raise ValueError("Invalid comment")
        raw = note.encode("utf8").hex()
        self.sql(f"""BEGIN;
          UPDATE tasks SET state='Done' WHERE firm=2 AND project=21 AND id=201;
          INSERT INTO notes VALUES(2,21,201,2,convert_from(decode('{raw}','hex'),'utf8'));
          COMMIT;""")
        self.after = self.snapshot()
        assert self.after[0] != self.before[1]
        self.stage = "changed"
        self.record("Nord shipped a fix", self.after)

    def recover(self):
        self.require("changed")
        wal = self.sql("SELECT pg_walfile_name(pg_current_wal_insert_lsn());")
        assert re.fullmatch("[A-F0-9]{24}", wal)
        self.sql("SELECT pg_switch_wal();")
        self.shell(
            "wal="
            + wal
            + "\nxid="
            + self.xid
            + "\n"
            + (HERE / "recover.sh").read_text(encoding="utf8")
        )
        assert (
            self.sql("SELECT pg_is_in_recovery(),pg_is_wal_replay_paused();", True)
            == "t|t"
        )
        self.past = self.snapshot(True)
        assert self.past == self.before and self.past[1] != self.after[0]
        self.stage = "recovered"
        self.record("PITR paused before commit " + self.xid, self.past)
        self.record(
            "recovery settings",
            self.shell("grep '^recovery_target_' past/postgresql.conf"),
        )
        self.record(
            "evidence",
            self.shell(
                "grep -E 'recovery stopping before|pausing at the end' /drill/past.log"
            ),
        )

    def export(self):
        self.require("recovered")
        from export_data import export_forma

        export_forma(self)

    def merge(self):
        self.export()
        restore = (HERE / "merge.sql").read_text(encoding="utf8")
        self.sql(restore)
        self.stage = "merged"
        self.final = self.snapshot()
        assert self.final == [self.before[0], self.after[0]]
        self.record("selective transaction committed", self.final)
        try:
            self.sql(restore)
        except RuntimeError as err:
            if "target is not empty" not in str(err):
                raise
            self.record("psql duplicate response", str(err))
        else:
            raise RuntimeError("Second restore must refuse the conflict")
        assert self.snapshot() == self.final
        self.record("repeated restore refused; both companies unchanged", True)

    def evidence(self, out):
        pathlib.Path(out).write_text(
            json.dumps(
                {
                    "version": self.sql("SHOW server_version;"),
                    "xid": self.xid,
                    "events": self.events,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )


if __name__ == "__main__":
    with Lab() as lab:
        print(
            "PostgreSQL",
            lab.sql("SHOW server_version;"),
            "| base backup verified",
            flush=True,
        )
        for step in (lab.incident, lab.finish_task, lab.recover, lab.merge):
            step()
            print(lab.events[-1]["step"], str(lab.events[-1]["data"])[:140], flush=True)
        lab.evidence(HERE / "evidence.json")
        print("PASS | Forma restored, Nord preserved, duplicate rejected")
