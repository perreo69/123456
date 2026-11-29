-- Independent QC/HACCP draft storage. Existing ERP tables and policies unchanged.
create schema if not exists erp_next_qc_private;
revoke all on schema erp_next_qc_private from public, anon, authenticated;
create table public.erp_next_qc_events (
 id uuid primary key,
 thread_id uuid not null,
 previous_id uuid unique,
 kind text not null check (kind in ('inspection','temperature','hygiene','ccp','lab','issue','document','rule')),
 payload jsonb not null check (jsonb_typeof(payload)='object' and octet_length(payload::text)<=131072),
 created_by uuid not null default auth.uid(),
 actor_name text not null default '',
 created_at timestamptz not null default clock_timestamp(),
 unique (id,thread_id,kind),
 foreign key (previous_id,thread_id,kind) references public.erp_next_qc_events(id,thread_id,kind),
 check ((previous_id is null and id=thread_id) or (previous_id is not null and id<>thread_id)),
 check (coalesce(payload->>'status','') in ('draft','reviewed','void')),
 check (coalesce(payload->>'date','') ~ '^\d{4}-\d{2}-\d{2}$')
);
create index erp_next_qc_created_idx on public.erp_next_qc_events(created_at desc,id desc);
create index erp_next_qc_thread_idx on public.erp_next_qc_events(thread_id,created_at);
alter table public.erp_next_qc_events enable row level security;
revoke all on public.erp_next_qc_events from public, anon, authenticated;
grant select on public.erp_next_qc_events to authenticated;
grant insert (id,thread_id,previous_id,kind,payload) on public.erp_next_qc_events to authenticated;
create policy erp_next_qc_staff_select on public.erp_next_qc_events for select to authenticated
 using (exists(select 1 from public.erp_staff s where s.user_id=(select auth.uid())));
create policy erp_next_qc_staff_insert on public.erp_next_qc_events for insert to authenticated
 with check (created_by=(select auth.uid()) and exists(select 1 from public.erp_staff s where s.user_id=(select auth.uid())));
create table erp_next_qc_private.receipt_links (
 receipt_seq text primary key,
 thread_id uuid not null
);
alter table erp_next_qc_private.receipt_links enable row level security;
revoke all on erp_next_qc_private.receipt_links from public,anon,authenticated;
create index erp_next_qc_receipt_thread_idx on erp_next_qc_private.receipt_links(thread_id);
create function erp_next_qc_private.validate_event() returns trigger
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); prior public.erp_next_qc_events%rowtype; rule_record public.erp_next_qc_events%rowtype;
 item jsonb; key text; owner_thread uuid; day date; company jsonb; file_ref jsonb;
 lo numeric; hi numeric; measured numeric; ln text; parts text[]; reading_at timestamp; prior_at timestamp; readings integer;
begin
 if uid is null or not exists(select 1 from public.erp_staff s where s.user_id=uid) then raise exception 'not a staff member' using errcode='42501'; end if;
 new.created_by:=uid;
 select coalesce(nullif(btrim(s.display_name),''),uid::text) into new.actor_name from public.erp_staff s where s.user_id=uid;
 new.created_at:=clock_timestamp();
 day:=(new.payload->>'date')::date;
 if day>(clock_timestamp() at time zone 'Asia/Seoul')::date then raise exception 'future work date'; end if;
 if new.previous_id is not null then
  select * into prior from public.erp_next_qc_events where id=new.previous_id and thread_id=new.thread_id and kind=new.kind;
  if not found or prior.payload->>'status'='void' then raise exception 'invalid previous record'; end if;
  if coalesce(btrim(new.payload->>'reason'),'')='' then raise exception 'correction reason required'; end if;
 elsif new.payload->>'status'='void' or (new.kind<>'rule' and new.payload->>'status'<>'draft') then raise exception 'new record must be draft';
 end if;
 if new.kind='rule' then
  if coalesce(new.payload->>'type','') not in ('inspection','temperature','hygiene','ccp','lab','issue','document') or coalesce(btrim(new.payload->>'reference'),'')='' or coalesce(btrim(new.payload->>'name'),'')='' or jsonb_typeof(new.payload->'active') is distinct from 'boolean' or coalesce(btrim(new.payload->>'note'),'')='' then raise exception 'invalid rule'; end if;
  if nullif(new.payload->>'lower','') is not null and nullif(new.payload->>'upper','') is not null and (new.payload->>'lower')::numeric>(new.payload->>'upper')::numeric then raise exception 'invalid limit'; end if;
  if prior.id is not null and prior.payload->>'type' is distinct from new.payload->>'type' then raise exception 'rule category immutable'; end if;
 else
  if coalesce(btrim(new.payload->>'target'),'')='' then raise exception 'target required'; end if;
  if new.payload->'rule' is not null and jsonb_typeof(new.payload->'rule')<>'null' then
   select * into rule_record from public.erp_next_qc_events where id=(new.payload->'rule'->>'id')::uuid and kind='rule';
   if not found or rule_record.thread_id::text is distinct from new.payload->'rule'->>'thread_id' or rule_record.payload is distinct from new.payload->'rule'->'payload' or rule_record.payload->>'type' is distinct from new.kind or (rule_record.payload->>'date')::date>day or rule_record.payload->>'active'<>'true' then raise exception 'invalid rule snapshot'; end if;
  end if;
  if new.payload->>'status'='reviewed' and (coalesce(new.payload->>'decision','') not in ('확인','적합','부적합') or coalesce(btrim(new.payload->>'reviewNote'),'')='' or (new.payload->>'decision'='적합' and rule_record.id is null)) then raise exception 'manual review and applicable rule required'; end if;
  if new.payload->>'status'='reviewed' then
   if prior.id is null or prior.payload->>'status'<>'draft' or (new.payload-array['status','decision','reviewNote','reason']) is distinct from (prior.payload-array['status','decision','reviewNote','reason']) then raise exception 'review must preserve draft data'; end if;
   if new.payload->>'decision'='적합' then
    lo:=nullif(rule_record.payload->>'lower','')::numeric; hi:=nullif(rule_record.payload->>'upper','')::numeric;
    if new.kind in ('inspection','temperature','ccp') and coalesce(new.payload->>'time','') !~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' then raise exception 'measurement time required'; end if;
    if new.kind='inspection' and (coalesce(new.payload->>'packaging','')<>'적합' or coalesce(new.payload->>'label','')<>'적합' or coalesce(new.payload->>'expiry','')<>'적합' or coalesce(new.payload->>'productCheck','')<>'적합') then raise exception 'inspection checks not confirmed'; end if;
    if lo is not null or hi is not null then
     if new.kind='inspection' then
      if rule_record.payload->>'unit' is distinct from '℃' then raise exception 'temperature unit mismatch'; end if;
      readings:=0;
      for ln in select btrim(value) from regexp_split_to_table(coalesce(new.payload->>'transport',''),E'\\r?\\n') as value loop
       if ln='' then continue; end if;
       parts:=regexp_match(ln,'^(?:(\d{4}-\d{2}-\d{2})[ T])?([01]\d|2[0-3]):([0-5]\d)[,;[:space:]]+(-?\d{1,3}(?:\.\d{1,3})?)[[:space:]]*(?:°?C|℃)?$','i');
       if parts is null then raise exception 'invalid transport reading'; end if;
       reading_at:=(coalesce(parts[1],day::text)||' '||parts[2]||':'||parts[3])::timestamp;
       measured:=parts[4]::numeric;
       if abs(measured)>100 or (prior_at is not null and reading_at<=prior_at) or (lo is not null and measured<lo) or (hi is not null and measured>hi) then raise exception 'transport reading outside approved limit or invalid order'; end if;
       prior_at:=reading_at; readings:=readings+1;
      end loop;
      if readings=0 then raise exception 'transport readings required'; end if;
     else
      if btrim(coalesce(new.payload->>'unit','')) is distinct from btrim(coalesce(rule_record.payload->>'unit','')) then raise exception 'measurement unit mismatch'; end if;
      measured:=nullif(new.payload->>'value','')::numeric;
      if measured is null or measured='NaN'::numeric or (lo is not null and measured<lo) or (hi is not null and measured>hi) then raise exception 'measurement outside approved limit'; end if;
     end if;
    elsif new.kind in ('temperature','ccp','hygiene','lab','document','issue') and coalesce(btrim(new.payload->>'note'),'')='' then raise exception 'measurement or inspection detail required';
    end if;
   end if;
  elsif new.payload->>'status'='void' and (new.payload-array['status','reason']) is distinct from (prior.payload-array['status','reason']) then raise exception 'cancel must preserve record'; 
  end if;
  if new.payload->'files' is not null then
   if jsonb_typeof(new.payload->'files')<>'array' or jsonb_array_length(new.payload->'files')>10 then raise exception 'invalid evidence list'; end if;
   for file_ref in select value from jsonb_array_elements(new.payload->'files') loop
    if not exists(select 1 from storage.objects o where o.bucket_id='erp-next-qc-evidence' and o.name=file_ref->>'path') then raise exception 'evidence missing'; end if;
   end loop;
  end if;
 end if;
 if new.kind='inspection' then
  -- Serialize only QC receipt claims; never lock or update the ERP company row.
  perform pg_advisory_xact_lock(hashtextextended('erp_next_qc_receipt_links',0));
  if new.payload->>'status'='void' then
   delete from erp_next_qc_private.receipt_links where thread_id=new.thread_id;
  else
   if jsonb_typeof(new.payload->'receipts') is distinct from 'array' or jsonb_array_length(new.payload->'receipts') not between 1 and 100 then raise exception 'receipt links required'; end if;
   select body into company from public.erp_next_company_state where id=1;
   for item in select value from jsonb_array_elements(new.payload->'receipts') loop
    key:=item->>'seq';
    if key is null or key !~ '^[1-9][0-9]*$' or item->>'date' is distinct from new.payload->>'date' then raise exception 'invalid receipt reference'; end if;
    if prior.id is null or not exists(select 1 from jsonb_array_elements(coalesce(prior.payload->'receipts','[]'::jsonb)) x where x=item) then
     if (select count(*) from jsonb_array_elements(coalesce(company->'입고입력','[]'::jsonb)) x where x->>'_seq'=key and x->>'날짜'=item->>'date' and coalesce(x->>'LOT','')=coalesce(item->>'lot','') and coalesce(x->>'품목명','')=coalesce(item->>'item','') and coalesce(x->>'입고구분','') not in ('자체생산','기초재고'))<>1 then raise exception 'receipt not found or changed'; end if;
    end if;
    insert into erp_next_qc_private.receipt_links(receipt_seq,thread_id) values(key,new.thread_id) on conflict(receipt_seq) do nothing;
    select thread_id into owner_thread from erp_next_qc_private.receipt_links where receipt_seq=key;
    if owner_thread is distinct from new.thread_id then raise exception 'receipt already inspected' using errcode='23505'; end if;
   end loop;
   if exists(select 1 from erp_next_qc_private.receipt_links l where l.thread_id=new.thread_id and not exists(select 1 from jsonb_array_elements(new.payload->'receipts') x where x->>'seq'=l.receipt_seq)) then raise exception 'cancel before removing receipt links'; end if;
  end if;
 end if;
 return new;
end $$;
revoke all on function erp_next_qc_private.validate_event() from public,anon,authenticated;
create trigger erp_next_qc_validate before insert on public.erp_next_qc_events for each row execute function erp_next_qc_private.validate_event();
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values ('erp-next-qc-evidence','erp-next-qc-evidence',false,5242880,array['image/jpeg','image/png','image/webp','application/pdf']);
create policy erp_next_qc_evidence_read on storage.objects for select to authenticated
 using (bucket_id='erp-next-qc-evidence' and exists(select 1 from public.erp_staff s where s.user_id=(select auth.uid())));
create policy erp_next_qc_evidence_insert on storage.objects for insert to authenticated
 with check (bucket_id='erp-next-qc-evidence' and (storage.foldername(name))[1]=(select auth.uid())::text
 and name ~ '^[0-9a-f-]{36}/[0-9a-f-]{36}\.(jpg|png|webp|pdf)$'
 and exists(select 1 from public.erp_staff s where s.user_id=(select auth.uid())));
comment on table public.erp_next_qc_events is 'ChatGPT ERP QC draft; append-only events, separate from stock/finance. No certified electronic HACCP status claimed.';
