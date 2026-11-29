-- =============================================================================
-- 미르스타푸드 ERP v2.1 — QC / HACCP 기록 표 (Supabase SQL Editor에서 한 번만 실행)
-- -----------------------------------------------------------------------------
-- · append-only: 고치거나 지우지 않고 「정정 줄」「취소 줄」을 더한다.
-- · 이 SQL을 실행하지 않아도 ERP의 품질관리 화면은 이 브라우저(localStorage)에
--   저장하며 그대로 동작한다. 실행하면 그다음부터 PC·폰이 같은 기록을 본다.
-- · 기존 표(lots · tx_logs · fp_* · acc_*)는 건드리지 않는다.
-- =============================================================================

create table if not exists public.qc_events (
  id            bigserial primary key,
  thread_id     text        not null,              -- 같은 기록의 계보 (예: inspect:lot:123)
  previous_id   bigint      null references public.qc_events(id),
  kind          text        not null,              -- inspect·temperature·hygiene·edu·ccp·nc·rule
  status        text        not null default 'ok', -- ok·hold·bad·void·open·closed
  payload       jsonb       not null default '{}'::jsonb,
  ref_lot       bigint      null,                  -- 원료육 lots.id
  ref_fp_lot    bigint      null,                  -- 완제품 fp_lots.id
  actor_name    text        not null default '',
  actor_email   text        not null default '',
  recorded_at   date        not null default current_date,
  note          text        not null default '',
  created_at    timestamptz not null default now()
);

create index if not exists qc_events_thread_idx on public.qc_events (thread_id, id);
create index if not exists qc_events_kind_idx   on public.qc_events (kind, recorded_at desc);
create index if not exists qc_events_lot_idx    on public.qc_events (ref_lot) where ref_lot is not null;

-- ---------------------------------------------------------------- 권한·RLS
alter table public.qc_events enable row level security;

drop policy if exists qc_events_read  on public.qc_events;
create policy qc_events_read  on public.qc_events for select to authenticated using (true);

drop policy if exists qc_events_write on public.qc_events;
create policy qc_events_write on public.qc_events for insert to authenticated with check (true);

-- 고치기·지우기는 정책도 권한도 주지 않는다 (append-only)
revoke update, delete, truncate on public.qc_events from authenticated, anon;
grant  select, insert on public.qc_events to authenticated;
grant  usage, select on sequence public.qc_events_id_seq to authenticated;

-- ---------------------------------------------------------------- 기록 규칙
create or replace function public.qc_events_guard() returns trigger
language plpgsql as $$
declare prev public.qc_events;
begin
  if new.recorded_at > current_date then
    raise exception 'QC: 미래 날짜는 기록할 수 없습니다.';
  end if;
  if new.kind not in ('inspect','temperature','hygiene','edu','ccp','nc','rule','note') then
    raise exception 'QC: 알 수 없는 기록 종류입니다 (%)', new.kind;
  end if;
  if new.previous_id is not null then
    select * into prev from public.qc_events where id = new.previous_id;
    if prev.id is null then
      raise exception 'QC: 정정·취소 대상 기록을 찾을 수 없습니다.';
    end if;
    if prev.thread_id <> new.thread_id then
      raise exception 'QC: 정정은 같은 기록(thread)에만 붙일 수 있습니다.';
    end if;
    if btrim(coalesce(new.note, '')) = '' then
      raise exception 'QC: 정정·취소에는 사유가 필요합니다.';
    end if;
  end if;
  if new.status = 'void' and new.previous_id is null then
    raise exception 'QC: 취소는 기존 기록을 가리켜야 합니다.';
  end if;
  if new.kind = 'rule' then
    if btrim(coalesce(new.payload->>'code', '')) = '' then
      raise exception 'QC: 관리기준에 기준코드가 없습니다.';
    end if;
    if (new.payload->>'min') ~ '^-?[0-9]+(\.[0-9]+)?$' and (new.payload->>'max') ~ '^-?[0-9]+(\.[0-9]+)?$' then
      if (new.payload->>'min')::numeric > (new.payload->>'max')::numeric then
        raise exception 'QC: 기준의 하한이 상한보다 큽니다.';
      end if;
    end if;
  end if;
  return new;
end $$;

drop trigger if exists qc_events_guard_trg on public.qc_events;
create trigger qc_events_guard_trg before insert on public.qc_events
for each row execute function public.qc_events_guard();

-- 혹시 권한이 뚫려도 UPDATE·DELETE는 서버에서 막는다
create or replace function public.qc_events_no_change() returns trigger
language plpgsql as $$
begin
  raise exception 'QC: 기록은 고치거나 지울 수 없습니다. 정정·취소 줄을 추가하세요.';
end $$;

drop trigger if exists qc_events_no_change_trg on public.qc_events;
create trigger qc_events_no_change_trg before update or delete on public.qc_events
for each row execute function public.qc_events_no_change();

-- ---------------------------------------------------------------- 확인
-- select count(*) from public.qc_events;
-- select * from public.qc_events order by id desc limit 20;
