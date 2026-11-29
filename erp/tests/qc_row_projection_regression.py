"""Disposable PostgreSQL: actual QC trigger, receipt guard and row projection."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import os,time
import psycopg
from psycopg.types.json import Jsonb
dsn=os.environ["QC_ROWLAB_DSN"]
assert "dbname=qc_rowlab_test" in dsn
root=Path(__file__).resolve().parents[1]
actor=uuid4()
def conn():
    c=psycopg.connect(dsn,connect_timeout=5)
    c.execute("select set_config('rowlab.uid',%s,false)",(str(actor),))
    c.execute("set statement_timeout='10s'")
    return c
with conn() as c:
    c.execute("""
    create role anon nologin;
    create role authenticated nologin;
    create schema auth;
    create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('rowlab.uid',true),'')::uuid$$;
    grant usage on schema auth to authenticated;
    create table public.erp_staff(user_id uuid primary key,display_name text);
    grant select on public.erp_staff to authenticated;
    create table public.erp_next_company_state(id int primary key,revision bigint not null default 0,body jsonb not null);
    grant select on public.erp_next_company_state to authenticated;
    create schema storage;
    create table storage.buckets(id text,name text,public boolean,file_size_limit int,allowed_mime_types text[]);
    create table storage.objects(bucket_id text,name text);
    create function storage.foldername(name text) returns text[] language sql as $$select string_to_array(name,'/')$$;
    create function public.erp_next_save(p_revision bigint,p_personal_revision bigint,p_company jsonb,p_personal jsonb) returns jsonb
    language plpgsql security definer set search_path='' as $$
    declare r bigint;
    begin
     if not exists(select 1 from public.erp_staff where user_id=auth.uid()) then raise exception 'not staff'; end if;
     update public.erp_next_company_state set body=p_company,revision=revision+1 where id=1 and revision=p_revision returning revision into r;
     if not found then raise exception 'conflict' using errcode='40001';end if;
     return jsonb_build_object('company_revision',r,'personal_revision',0);
    end $$;
    revoke all on function public.erp_next_save(bigint,bigint,jsonb,jsonb) from public,anon;
    grant execute on function public.erp_next_save(bigint,bigint,jsonb,jsonb) to authenticated;
    """)
    c.execute("insert into public.erp_staff values(%s,'테스트')",(actor,))
    initial={"입고입력":[{"_seq":i,"날짜":"2026-01-01","품목명":"육","LOT":f"R-{i}","수량":10,"단위":"kg"} for i in range(1,5)],"품목관리":[{"품목명":"테스트"}],"변경이력":[],"__itemBatches":{"a":{"x":1},"b":None},"empty":{},"null":None,"scalar":True}
    c.execute("insert into public.erp_next_company_state(id,body) values(1,%s)",(Jsonb(initial),))
    for name in ("qc-schema.sql","qc-receipt-cancel-schema.sql","row-projection-schema.sql"):
        c.execute((root/name).read_text())
    assert c.execute("select erp_next_rows_private.reconstruct()").fetchone()[0]==initial
def read(c):
    return c.execute("select revision,body from public.erp_next_company_state where id=1").fetchone()
def cancel(c,seq):
    rev,b=read(c)
    b["입고입력"]=[r for r in b["입고입력"] if r["_seq"]!=seq]
    return c.execute("select public.erp_next_cancel_receipt_save(%s,0,%s,null)",(rev,Jsonb(b))).fetchone()[0]
def claim(c,seq):
    u=uuid4()
    p={"date":"2026-01-01","status":"draft","target":"테스트","receipts":[{"seq":str(seq),"date":"2026-01-01","lot":f"R-{seq}","item":"육"}]}
    c.execute("insert into public.erp_next_qc_events(id,thread_id,kind,payload) values(%s,%s,'inspection',%s)",(u,u,Jsonb(p)))
    return u,p
def attempt(fn):
    try:
        with conn() as c:
            c.execute("set role authenticated")
            fn(c)
        return None
    except psycopg.Error as e:
        return (e.sqlstate,str(e))
with ThreadPoolExecutor(max_workers=2) as pool:
    with conn() as first:
        first.execute("set role authenticated")
        uid,p=claim(first,1)
        f=pool.submit(attempt,lambda c:cancel(c,1))
        time.sleep(.15)
        assert not f.done(),"cancel should wait for claim"
    error=f.result(timeout=12)
    assert error and 'erp_next_qc_receipt_locked' in error[1],error
    with conn() as first:
        first.execute("set role authenticated")
        cancel(first,2)
        f=pool.submit(attempt,lambda c:claim(c,2))
        time.sleep(.15)
        assert not f.done(),"claim should wait for cancellation"
    error=f.result(timeout=12)
    assert error and 'receipt not found or changed' in error[1],error
def edit(c,key,value):
    rev,b=read(c)
    next(r for r in b["입고입력"] if r["_seq"]==1)[key]=value
    c.execute("select public.erp_next_save(%s,0,%s,null)",(rev,Jsonb(b)))
assert attempt(lambda c:edit(c,"단가",100)) is None
error=attempt(lambda c:edit(c,"수량",3))
assert error and 'erp_next_qc_receipt_locked' in error[1],error
with conn() as c:
    c.execute("set role authenticated")
    v={**p,"status":"void","reason":"테스트 정정"}
    c.execute("insert into public.erp_next_qc_events(id,thread_id,previous_id,kind,payload) values(%s,%s,%s,'inspection',%s)",(uuid4(),uid,uid,Jsonb(v)))
    cancel(c,1)
assert attempt(lambda c:cancel(c,3)) is None
with conn() as c:
    rev,b=read(c)
    assert [r["_seq"] for r in b["입고입력"]]==[4]
    assert c.execute("select erp_next_rows_private.reconstruct()").fetchone()[0]==b
    b["__itemBatches"]={"c":{"new":True}};b["empty"]=[1,None];b["scalar"]={};del b["null"]
    c.execute("select public.erp_next_save(%s,0,%s,null)",(rev,Jsonb(b)))
    assert c.execute("select erp_next_rows_private.reconstruct()").fetchone()[0]==b
    assert not c.execute("select has_schema_privilege('authenticated','erp_next_rows_private','usage')").fetchone()[0]
    assert not c.execute("select has_function_privilege('anon','public.erp_next_cancel_receipt_save(bigint,bigint,jsonb,jsonb)','execute')").fetchone()[0]
print("PASS actual QC guard race in both lock orders, claimed facts immutable, void releases, exact row projection and restricted permissions")
