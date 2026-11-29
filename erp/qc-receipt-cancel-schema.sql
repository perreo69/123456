-- ChatGPT ERP only. Existing QC schema required. No company data mutation.
SET LOCAL lock_timeout='5s';
LOCK TABLE public.erp_next_company_state IN SHARE ROW EXCLUSIVE MODE;
CREATE FUNCTION erp_next_qc_private.lock_receipt_source() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
BEGIN
 IF NEW.kind='inspection' THEN
  IF auth.uid() IS NULL OR NOT EXISTS(SELECT 1 FROM public.erp_staff WHERE user_id=auth.uid()) THEN RAISE EXCEPTION 'not a staff member' USING ERRCODE='42501'; END IF;
  PERFORM 1 FROM public.erp_next_company_state WHERE id=1 FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'company state missing'; END IF;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION erp_next_qc_private.lock_receipt_source() FROM public,anon,authenticated;
CREATE TRIGGER erp_next_qc_a_lock_receipt_source BEFORE INSERT ON public.erp_next_qc_events FOR EACH ROW EXECUTE FUNCTION erp_next_qc_private.lock_receipt_source();
CREATE FUNCTION erp_next_qc_private.receipt_facts(r jsonb) RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path='' AS $$
 SELECT jsonb_build_array(r->'_seq',r->'날짜',r->'품목명',r->'LOT',r->'업체명',r->'제조사 LOT',r->'분류',r->'하위분류',r->'원산지',r->'브랜드',r->'수량',r->'중량(kg)',r->'단위',r->'소비기한',r->'보관조건',r->'창고',r->'보관상태',r->'입고구분',r->'실제 입고일',r->'제조일')
$$;
REVOKE ALL ON FUNCTION erp_next_qc_private.receipt_facts(jsonb) FROM public,anon,authenticated;
CREATE FUNCTION erp_next_qc_private.guard_claimed_receipts() RETURNS trigger
LANGUAGE plpgsql SET search_path='' AS $$
DECLARE claim record; old_rows jsonb; new_rows jsonb; a jsonb; b jsonb;
BEGIN
 IF NEW.body->'입고입력' IS NOT DISTINCT FROM OLD.body->'입고입력' THEN RETURN NEW; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('erp_next_qc_receipt_links',0));
 old_rows:=CASE WHEN jsonb_typeof(OLD.body->'입고입력')='array' THEN OLD.body->'입고입력' ELSE '[]'::jsonb END;
 new_rows:=CASE WHEN jsonb_typeof(NEW.body->'입고입력')='array' THEN NEW.body->'입고입력' ELSE '[]'::jsonb END;
 FOR claim IN SELECT receipt_seq FROM erp_next_qc_private.receipt_links LOOP
  SELECT jsonb_agg(erp_next_qc_private.receipt_facts(x)) INTO a FROM jsonb_array_elements(old_rows) x WHERE x->>'_seq'=claim.receipt_seq;
  SELECT jsonb_agg(erp_next_qc_private.receipt_facts(x)) INTO b FROM jsonb_array_elements(new_rows) x WHERE x->>'_seq'=claim.receipt_seq;
  IF jsonb_array_length(coalesce(a,'[]'::jsonb))<>1 OR a IS DISTINCT FROM b THEN RAISE EXCEPTION 'erp_next_qc_receipt_locked' USING ERRCODE='P0001'; END IF;
 END LOOP;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION erp_next_qc_private.guard_claimed_receipts() FROM public,anon,authenticated;
CREATE TRIGGER erp_next_qc_guard_claimed_receipts BEFORE UPDATE OF body ON public.erp_next_company_state FOR EACH ROW EXECUTE FUNCTION erp_next_qc_private.guard_claimed_receipts();
CREATE FUNCTION public.erp_next_cancel_receipt_save(p_revision bigint,p_personal_revision bigint,p_company jsonb,p_personal jsonb)
RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
 IF auth.uid() IS NULL OR NOT EXISTS(SELECT 1 FROM public.erp_staff WHERE user_id=auth.uid()) THEN RAISE EXCEPTION 'not a staff member' USING ERRCODE='42501'; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='public.erp_next_company_state'::regclass AND tgname='erp_next_qc_guard_claimed_receipts' AND tgenabled IN ('O','A'))
 OR NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='public.erp_next_qc_events'::regclass AND tgname='erp_next_qc_a_lock_receipt_source' AND tgenabled IN ('O','A')) THEN RAISE EXCEPTION 'receipt cancellation guard unavailable'; END IF;
 RETURN public.erp_next_save(p_revision,p_personal_revision,p_company,p_personal);
END $$;
REVOKE ALL ON FUNCTION public.erp_next_cancel_receipt_save(bigint,bigint,jsonb,jsonb) FROM public,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.erp_next_cancel_receipt_save(bigint,bigint,jsonb,jsonb) TO authenticated;
