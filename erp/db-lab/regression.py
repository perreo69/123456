"""Run only against the disposable CI PostgreSQL service, not a production database."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4
import os
import psycopg
from psycopg.types.json import Jsonb

DSN = os.environ["ROWLAB_TEST_DSN"]
assert "dbname=rowlab_test" in DSN, "Refuse non-lab database"
actor = uuid4()
def conn():
    return psycopg.connect(DSN, connect_timeout=5)
def stock(kind, changes, command=None):
    with conn() as c:
        return c.execute("select erp_next_rowlab.apply_stock(%s,%s,%s,%s)",(command or uuid4(),actor,kind,Jsonb(changes))).fetchone()[0]
def pay(changes, command=None):
    with conn() as c:
        return c.execute("select erp_next_rowlab.apply_payment(%s,%s,%s)",(command or uuid4(),actor,Jsonb(changes))).fetchone()[0]
def rejected(f):
    try:
        f()
    except psycopg.Error:
        return True
    return False
def delta(k,n):
    return {"key":k,"delta":n}
def alloc(k,n):
    return {"key":k,"amount":n}
with conn() as c:
    c.execute(Path(__file__).with_name("schema.sql").read_text())
    sample={"입고입력":[{"_seq":2,"수량":3.25,"LOT":"TEST"}, {"_seq":1,"수량":0}], "변경이력":[], "__meta":{"flag":False}, "null":None}
    c.execute("select erp_next_rowlab.project_snapshot(%s)",(Jsonb(sample),))
    assert c.execute("select erp_next_rowlab.read_snapshot()").fetchone()[0]==sample
    c.execute("insert into erp_next_rowlab.finance(document_id,amount) values ('A',100),('B',100),('C',100)")
stock("receipt",[delta("shared",50)])
gate=Barrier(10)
def compete(i):
    gate.wait(timeout=10)
    try:
        stock("output",[delta("shared",-10)])
        return True
    except psycopg.errors.CheckViolation:
        return False
with ThreadPoolExecutor(max_workers=10) as pool:
    assert sum(pool.map(compete,range(10)))==5
# Different lots must not block each other even when another lot remains locked.
stock("receipt",[delta("locked",10),delta("other",10)])
with conn() as held:
    held.execute("select * from erp_next_rowlab.stock where lot_key='locked' for update")
    with conn() as independent:
        independent.execute("set local statement_timeout='2s'")
        independent.execute("select erp_next_rowlab.apply_stock(%s,%s,%s,%s)",(uuid4(),actor,"receipt",Jsonb([delta("other",5)])))
# Concurrent idempotency and movement rollback.
command=uuid4()
with ThreadPoolExecutor(max_workers=10) as pool:
    replies=list(pool.map(lambda _:stock("receipt",[delta("idem",2)],command),range(10)))
assert all(x==replies[0] for x in replies)
assert rejected(lambda:stock("receipt",[delta("idem",3)],command))
assert rejected(lambda:stock("move",[delta("idem",-3),delta("new",3)]))
stock("move",[delta("idem",-1),delta("new",1)])
assert rejected(lambda:stock("move",[delta("idem",-1),delta("new",2)]))
# Concurrent payment, all-or-nothing allocation, duplicate request.
gate=Barrier(10)
def compete_pay(i):
    gate.wait(timeout=10)
    try:
        pay([alloc("A",20)])
        return True
    except psycopg.errors.CheckViolation:
        return False
with ThreadPoolExecutor(max_workers=10) as pool:
    assert sum(pool.map(compete_pay,range(10)))==5
assert rejected(lambda:pay([alloc("A",1),alloc("B",10)]))
pid=uuid4()
with ThreadPoolExecutor(max_workers=10) as pool:
    replies=list(pool.map(lambda _:pay([alloc("B",10),alloc("C",20)],pid),range(10)))
assert all(x==replies[0] for x in replies)
with conn() as c:
    assert dict(c.execute("select lot_key,quantity from erp_next_rowlab.stock").fetchall())=={"shared":0,"locked":10,"other":15,"idem":1,"new":1}
    assert dict(c.execute("select document_id,paid from erp_next_rowlab.finance").fetchall())=={"A":100,"B":10,"C":20}
    assert c.execute("select count(*) from erp_next_rowlab.stock s where s.quantity<>(select coalesce(sum(e.delta),0) from erp_next_rowlab.stock_event e where e.lot_key=s.lot_key)").fetchone()[0]==0
    assert c.execute("select count(*) from erp_next_rowlab.finance f where f.paid<>(select coalesce(sum(a.amount),0) from erp_next_rowlab.allocation a where a.document_id=f.document_id)").fetchone()[0]==0
print("10-session real PostgreSQL lab: row locks, independent lots, oversell, idempotency, movement rollback, payments and lossless snapshot projection passed")
