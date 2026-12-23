"""Repeat the scope experiment shown in the film. Only disposable data is modified."""

from lab import HERE, Lab


def setup(lab):
    lab.incident()
    lab.finish_task()
    lab.recover()
    return prepare(lab)


def prepare(lab):
    lab.export()
    script = (HERE / "merge.sql").read_text(encoding="utf8")
    where = script.index("DO $$")
    stage = script[:where]
    checks = script[where : script.index("INSERT INTO firms")]
    lab.shell(
        "cat > stage.sql <<'SQL'\n"
        + stage
        + "\nSQL\ncat > check.sql <<'SQL'\n"
        + checks
        + "\nSQL"
    )
    return stage, checks


steps = [
    "SELECT id, firm FROM p ORDER BY id;",
    "UPDATE p SET firm=2 WHERE id=11;",
    "SELECT count(*) FROM p;",
    "SELECT id, firm FROM p WHERE firm <> 1;",
]
if __name__ == "__main__":
    with Lab() as lab:
        stage, checks = setup(lab)
        report = lab.sql(stage + "\n".join(steps) + "\nROLLBACK;")
        print(report)
        if report.splitlines() != ["11|1", "12|1", "13|1", "3", "11|2"]:
            raise RuntimeError("Unexpected project ownership")
        try:
            lab.sql(stage + "\n".join(steps) + checks)
        except RuntimeError as err:
            if "wrong tenant or incomplete fixture" not in str(err):
                raise
            print("Expected rejection:", str(err).splitlines()[0])
        else:
            raise RuntimeError("Unexpected acceptance of a mixed set")
        if lab.snapshot() != lab.after:
            raise RuntimeError("Partial write detected")
        lab.merge()
        print("PASS: unchanged after refusal, clean restore succeeded")
