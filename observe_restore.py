"""Run from a copy of the tenant-restore-lab directory. Python 3.11+, Docker.
The GET runs between the third and fourth write using a local read-only
observer. Passing --pause lets you refresh the browser during the test.
"""
import json, sys, threading
from urllib.request import build_opener, ProxyHandler
from lab import Lab, HERE
from server import open_site
from late import inserts, count_sql, invalid_note
from scope import prepare
from subprocess import Popen, PIPE, STDOUT

def trial(db,web):
    url="http://"+web.addr
    get=build_opener(ProxyHandler({})).open
    staging,guards=prepare(db)
    with Popen(["docker","exec","-i",db.cid,"psql","-X","-qAt","-h","/drill","-p","5432","-d","postgres"],stdin=PIPE,stdout=PIPE,stderr=STDOUT) as w:
        def sql(query, code="00000"):
            w.stdin.write((query+"\n\\echo __end__ :SQLSTATE\n").encode())
            w.stdin.flush()
            lines=[]
            for ln in w.stdout:
                s=ln.decode().rstrip()
                if s.startswith("__end__ "):
                    if s.split()[-1]!=code: raise RuntimeError([s,*lines])
                    return "\n".join(lines)
                lines.append(s)
            raise RuntimeError("writer connection closed")
        sql("SET statement_timeout = '10s';")
        sql(staging+"\n"+invalid_note+"\n"+guards)
        for stmt in inserts()[:3]: sql(stmt)
        writer=sql(count_sql)
        other=db.sql(count_sql)
        assert writer=="3" and other=="0"
        print("01 Writer 3 / reader 0. Transaction still open.",flush=True)
        if "--pause" in sys.argv:
            print("Visit",url,"and select Live, Forma, Refresh.")
            input("Press Enter after checking the project board. ")
        with get(url+"/state",timeout=8) as response:
            state=json.load(response)
            assert response.status==200 and state["live"]==db.after and state["past"]==db.before
            print("02 GET /state completed. HTTP 200. Live: Nord only. Backup: Forma and Nord.")
        assert sql(count_sql)=="3"
        print("03 Writer still sees 3 before insert 4.")
        reason=sql(inserts()[3],"23503")
        assert "999" in reason
        print("04 Fourth write failed with SQLSTATE 23503.")
        sql("ROLLBACK;")
        assert sql(count_sql)=="0" and db.snapshot()==db.after
        print("05 ROLLBACK. Writer sees 0. Nord matches its state after the update.")
        w.stdin.close()
        assert w.wait(timeout=10)==0

def check_titles(db):
    stage,checks=prepare(db)
    original="CREATE TEMP TABLE reference_notes AS SELECT * FROM n;\n"
    dirty="""UPDATE t SET title=CASE id WHEN 101 THEN 'Test discount codes'
             WHEN 102 THEN 'Deploy shopping cart' END
             WHERE firm=1 AND project=11 AND id IN (101,102);
"""
    diff=(HERE/'differences.sql').read_text(encoding="utf-8")
    # Keep one transaction open for the two comparisons, then roll it back.
    probe="""SELECT count(*) FROM differences;
SELECT t.title,n.body FROM tasks t JOIN notes n
 ON (t.firm,t.project,t.id)=(n.firm,n.project,n.task)
 WHERE n.firm=1 AND n.project=11 AND n.task=101 AND n.id=2;
SELECT count(*) FROM ((SELECT * FROM reference_tasks EXCEPT ALL SELECT * FROM tasks WHERE firm=1)
 UNION ALL (SELECT * FROM tasks WHERE firm=1 EXCEPT ALL SELECT * FROM reference_tasks)) AS delta;
ROLLBACK;"""
    for change in ("",dirty):
        out=db.sql(stage+original+"CREATE TEMP TABLE reference_tasks AS SELECT * FROM t;\n"+change+checks+"\n"+"\n".join(inserts())+"\n"+diff+"\n"+probe)
        expected="Test discount codes" if change else "Deploy shopping cart"
        assert out.splitlines()==["0",expected+"|Customer signed off.","4" if change else "0"],out
        print("Swapped task titles" if change else "Unchanged tasks",out.splitlines())
        assert db.snapshot()==db.after

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Run without -O")
    with Lab() as db,open_site(db) as web:
        db.incident()
        db.finish_task("Refund #814 confirmed.")
        db.recover()
        web.checking=True
        thread=threading.Thread(target=web.serve_forever,daemon=True)
        thread.start()
        try:
            trial(db,web)
            check_titles(db)
            db.merge()
            assert db.snapshot()==[db.before[0],db.after[0]]
            print("PASS. Clean import matches both expected states.")
        finally:
            web.shutdown()
            thread.join(timeout=3)
