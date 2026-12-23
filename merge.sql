BEGIN;
CREATE TEMP TABLE f (LIKE firms INCLUDING ALL) ON COMMIT DROP;
CREATE TEMP TABLE p (LIKE projects INCLUDING ALL) ON COMMIT DROP;
CREATE TEMP TABLE t (LIKE tasks INCLUDING ALL) ON COMMIT DROP;
CREATE TEMP TABLE n (LIKE notes INCLUDING ALL) ON COMMIT DROP;
\copy f from '/drill/firms.csv' with (format csv)
\copy p from '/drill/projects.csv' with (format csv)
\copy t from '/drill/tasks.csv' with (format csv)
\copy n from '/drill/notes.csv' with (format csv)
DO $$
BEGIN
 IF EXISTS (SELECT 1 FROM firms WHERE id=1) THEN RAISE EXCEPTION 'target is not empty'; END IF;
 IF (SELECT count(*) FROM f WHERE id=1 AND name='Forma')<>1
 OR (SELECT count(*) FROM f)<>1 OR (SELECT count(*) FROM p)<>3
 OR (SELECT count(*) FROM t)<>5 OR (SELECT count(*) FROM n)<>2
 OR EXISTS (SELECT 1 FROM p WHERE firm <> 1)
 OR EXISTS (SELECT 1 FROM t WHERE firm <> 1)
 OR EXISTS (SELECT 1 FROM n WHERE firm <> 1)
 THEN RAISE EXCEPTION 'wrong tenant or incomplete fixture'; END IF;
END $$;
INSERT INTO firms SELECT * FROM f;
INSERT INTO projects SELECT * FROM p;
INSERT INTO tasks SELECT * FROM t;
INSERT INTO notes SELECT * FROM n;
COMMIT;