-- Disposable PostgreSQL 17 only. Never run this on production.
-- Snapshot of production save_state/erp_next_save and read policies, 2026-12-03.
-- Minimal tables, synthetic users, auth.uid() emulates JWT claims; not full Supabase Auth or production triggers.
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE anon NOLOGIN;
CREATE SCHEMA auth;
CREATE SCHEMA erp_next_internal;
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
CREATE TABLE public.erp_staff(user_id uuid PRIMARY KEY, display_name text, is_admin boolean DEFAULT false);
CREATE TABLE public.erp_next_company_state(id integer PRIMARY KEY, revision bigint NOT NULL DEFAULT 0, body jsonb NOT NULL DEFAULT '{}'::jsonb, updated_at timestamptz DEFAULT now(), updated_by uuid);
CREATE TABLE public.erp_next_personal_state(user_id uuid PRIMARY KEY, revision bigint NOT NULL DEFAULT 0, body jsonb NOT NULL DEFAULT '{}'::jsonb, updated_at timestamptz DEFAULT now());
CREATE TABLE erp_next_internal.save_audit(actor uuid, company_revision bigint, personal_revision bigint);
INSERT INTO public.erp_next_company_state(id) VALUES(1);
INSERT INTO public.erp_staff(user_id,display_name) SELECT ('00000000-0000-4000-8000-'||lpad(i::text,12,'0'))::uuid,'fixture-'||i FROM generate_series(1,10) i;
CREATE OR REPLACE FUNCTION erp_next_internal.save_state(p_revision bigint, p_personal_revision bigint, p_company jsonb, p_personal jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare uid uuid:=auth.uid(); cr bigint; pr bigint; old_personal jsonb;
begin
 if uid is null or not exists(select 1 from public.erp_staff where user_id=uid) then raise exception 'not a staff member' using errcode='42501'; end if;
 if p_company is null and p_personal is null then raise exception 'no changes'; end if;
 if p_company is not null and (jsonb_typeof(p_company)<>'object' or p_company ?| array['__prefs','__workTasks','__workNotices'] or octet_length(p_company::text)>20000000) then raise exception 'invalid company state'; end if;
 if p_personal is not null and (jsonb_typeof(p_personal)<>'object' or (p_personal-array['__prefs','__workTasks','__workNotices'])<>'{}'::jsonb or octet_length(p_personal::text)>2000000) then raise exception 'invalid personal state'; end if;
 select revision into cr from public.erp_next_company_state where id=1 for update;
 if p_company is not null and cr is distinct from p_revision then raise exception 'company revision conflict' using errcode='40001';end if;
 if p_personal is not null then
   insert into public.erp_next_personal_state(user_id,body) values(uid,'{}'::jsonb) on conflict(user_id) do nothing;
   select revision,body into pr,old_personal from public.erp_next_personal_state where user_id=uid for update;
   if pr is distinct from p_personal_revision then raise exception 'personal revision conflict' using errcode='40001';end if;
   update public.erp_next_personal_state set body=p_personal,revision=revision+1,updated_at=now() where user_id=uid returning revision into pr;
 else select revision into pr from public.erp_next_personal_state where user_id=uid; end if;
 if p_company is not null then update public.erp_next_company_state set body=p_company,revision=revision+1,updated_at=now(),updated_by=uid where id=1 returning revision into cr; end if;
 insert into erp_next_internal.save_audit(actor,company_revision,personal_revision) values(uid,case when p_company is not null then cr end,case when p_personal is not null then pr end);
 return jsonb_build_object('company_revision',cr,'personal_revision',coalesce(pr,0));
end $function$;
CREATE OR REPLACE FUNCTION public.erp_next_save(p_revision bigint, p_personal_revision bigint, p_company jsonb, p_personal jsonb)
 RETURNS jsonb
 LANGUAGE sql
 SET search_path TO ''
AS $function$select erp_next_internal.save_state(p_revision,p_personal_revision,p_company,p_personal)$function$;
ALTER TABLE public.erp_staff ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.erp_next_company_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.erp_next_personal_state ENABLE ROW LEVEL SECURITY;
CREATE POLICY "next_company_staff_read" ON public.erp_next_company_state FOR SELECT TO authenticated USING ((EXISTS ( SELECT 1
   FROM erp_staff
  WHERE (erp_staff.user_id = ( SELECT auth.uid() AS uid)))));
CREATE POLICY "next_personal_own_read" ON public.erp_next_personal_state FOR SELECT TO authenticated USING (((user_id = ( SELECT auth.uid() AS uid)) AND (EXISTS ( SELECT 1
   FROM erp_staff
  WHERE (erp_staff.user_id = ( SELECT auth.uid() AS uid))))));
CREATE POLICY "own_membership" ON public.erp_staff FOR SELECT TO authenticated USING ((user_id = ( SELECT auth.uid() AS uid)));
GRANT USAGE ON SCHEMA auth,erp_next_internal TO authenticated,anon;
GRANT SELECT ON public.erp_staff,public.erp_next_company_state,public.erp_next_personal_state TO authenticated,anon;
REVOKE ALL ON FUNCTION public.erp_next_save(bigint,bigint,jsonb,jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION erp_next_internal.save_state(bigint,bigint,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.erp_next_save(bigint,bigint,jsonb,jsonb),erp_next_internal.save_state(bigint,bigint,jsonb,jsonb) TO authenticated;
