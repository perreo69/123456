"""Actual PostgreSQL transaction/RLS contract test on disposable CI database.
No production credentials or connections. JWT identity is simulated; Auth and QC/projection triggers are not covered.
"""
import concurrent.futures as cf
import os
from pathlib import Path
import threading
import psycopg
from psycopg.types.json import Jsonb

DSN=os.environ["ERP_TEST_DSN"]
assert "127.0.0.1" in DSN and "erp_contract_test" in DSN, "Use disposable local test database only"
SQL=Path(__file__).with_name("postgres_contract.sql").read_text(encoding="utf-8")

def uid(i): return f"00000000-0000-4000-8000-{i:012d}"
def connection(i=None,role="authenticated"):
    c=psycopg.connect(DSN,autocommit=True)
    if i is not None:
        c.execute("SET ROLE "+role)
        c.execute("SELECT set_config('request.jwt.claim.sub',%s,false)",(uid(i),))
    return c
def save(c,cr,pr,company=None,personal=None):
    return c.execute("SELECT public.erp_next_save(%s,%s,%s,%s)",(cr,pr,Jsonb(company) if company is not None else None,Jsonb(personal) if personal is not None else None)).fetchone()[0]
def read(c):
    return c.execute("SELECT revision,body FROM public.erp_next_company_state WHERE id=1").fetchone()
def stale(fn):
    try: fn()
    except psycopg.Error as exc:
        assert exc.sqlstate=="40001",exc
        return True
    return False
def denied(fn):
    try: fn()
    except psycopg.Error as exc:
        assert exc.sqlstate=="42501",exc
        return True
    return False
with connection() as c:
    c.execute(SQL)
with connection(99) as c:
    assert read(c) is None
    assert denied(lambda:save(c,0,0,{"forbidden":True}))
with connection(1) as c:
    assert denied(lambda:c.execute("UPDATE public.erp_next_company_state SET revision=99"))
with connection(1,"anon") as c:
    assert read(c) is None
    assert denied(lambda:save(c,0,0,{"forbidden":True}))
barrier=threading.Barrier(10)
def race(i):
    with connection(i) as c:
        cr,_=read(c)
        barrier.wait(timeout=20)
        try:
            save(c,cr,0,{"입고입력":[{"_seq":1,"actor":i,"수량":10},{"_seq":2,"actor":i,"수량":20}]})
            return i
        except psycopg.Error as exc:
            assert exc.sqlstate=="40001",exc
            return None
with cf.ThreadPoolExecutor(max_workers=10) as pool:
    winners=[i for i in pool.map(race,range(1,11)) if i is not None]
assert len(winners)==1,winners
with connection() as c:
    rev,body=read(c)
    assert rev==1 and len(body["입고입력"])==2 and {r["actor"] for r in body["입고입력"]}==set(winners)
    assert c.execute("SELECT count(*) FROM erp_next_internal.save_audit").fetchone()[0]==1
print("PASS actual PostgreSQL: 10 concurrent writers, one complete batch, nine stale rejections, one audit")
def personal(i):
    with connection(i) as c:
        save(c,1,0,None,{"__prefs":{"actor":i}})
        got=c.execute("SELECT user_id::text,body FROM public.erp_next_personal_state").fetchall()
        assert got==[(uid(i),{"__prefs":{"actor":i}})],got
        assert c.execute("SELECT count(*) FROM public.erp_staff").fetchone()[0]==1
        assert stale(lambda:save(c,1,0,None,{"__prefs":{"actor":999}}))
        assert read(c)[0]==1
with cf.ThreadPoolExecutor(max_workers=10) as pool:list(pool.map(personal,range(1,11)))
with connection(2) as c:
    assert read(c)[1]==body
    assert stale(lambda:save(c,0,1,{"wrong":True},{"__prefs":{"actor":999}}))
    assert c.execute("SELECT body FROM public.erp_next_personal_state").fetchone()[0]=={"__prefs":{"actor":2}}
with connection() as c:
    assert c.execute("SELECT count(*) FROM public.erp_next_personal_state").fetchone()[0]==10
    assert read(c)==(1,body)
    assert c.execute("SELECT count(*) FROM erp_next_internal.save_audit").fetchone()[0]==11
print("PASS actual PostgreSQL: own-account RLS, staff/anon guards, 10 personal saves, stale and atomic failure isolation")
