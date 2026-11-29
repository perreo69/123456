-- TEST LAB ONLY. Run on an empty disposable PostgreSQL database, never on the production Supabase project.
CREATE SCHEMA erp_next_rowlab;
CREATE SEQUENCE erp_next_rowlab.event_seq AS bigint;
CREATE TABLE erp_next_rowlab.command (
 id uuid PRIMARY KEY, actor uuid NOT NULL, kind text NOT NULL, request jsonb NOT NULL,
 result jsonb, registered_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE erp_next_rowlab.stock (
 lot_key text PRIMARY KEY CHECK(length(lot_key) BETWEEN 1 AND 1000),
 quantity numeric(18,3) NOT NULL CHECK(quantity>=0), version bigint NOT NULL DEFAULT 0
);
CREATE TABLE erp_next_rowlab.stock_event (
 seq bigint PRIMARY KEY DEFAULT nextval('erp_next_rowlab.event_seq'),
 command_id uuid NOT NULL REFERENCES erp_next_rowlab.command(id),
 lot_key text NOT NULL REFERENCES erp_next_rowlab.stock(lot_key),
 delta numeric(18,3) NOT NULL CHECK(delta<>0), UNIQUE(command_id,lot_key)
);
CREATE TABLE erp_next_rowlab.finance (
 document_id text PRIMARY KEY CHECK(length(document_id) BETWEEN 1 AND 1000),
 amount bigint NOT NULL CHECK(amount>=0), paid bigint NOT NULL DEFAULT 0 CHECK(paid>=0 AND paid<=amount),
 version bigint NOT NULL DEFAULT 0
);
CREATE TABLE erp_next_rowlab.allocation (
 seq bigint PRIMARY KEY DEFAULT nextval('erp_next_rowlab.event_seq'),
 command_id uuid NOT NULL REFERENCES erp_next_rowlab.command(id),
 document_id text NOT NULL REFERENCES erp_next_rowlab.finance(document_id),
 amount bigint NOT NULL CHECK(amount>0), UNIQUE(command_id,document_id)
);
-- Generic snapshot projection for migration/reconciliation: preserves arrays, empty arrays, scalars and original array order.
CREATE TABLE erp_next_rowlab.snapshot_section (
 section text PRIMARY KEY, is_array boolean NOT NULL, scalar jsonb,
 CHECK((is_array AND scalar IS NULL) OR (NOT is_array AND scalar IS NOT NULL))
);
CREATE TABLE erp_next_rowlab.snapshot_record (
 section text NOT NULL REFERENCES erp_next_rowlab.snapshot_section(section), ordinal bigint NOT NULL,
 payload jsonb NOT NULL, PRIMARY KEY(section,ordinal)
);
CREATE FUNCTION erp_next_rowlab.project_snapshot(body jsonb) RETURNS void
LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
 IF jsonb_typeof(body) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'invalid snapshot'; END IF;
 IF EXISTS(SELECT 1 FROM erp_next_rowlab.snapshot_section) THEN RAISE EXCEPTION 'shadow already populated'; END IF;
 INSERT INTO erp_next_rowlab.snapshot_section
 SELECT key,jsonb_typeof(value)='array',CASE WHEN jsonb_typeof(value)='array' THEN NULL ELSE value END
 FROM jsonb_each(body);
 INSERT INTO erp_next_rowlab.snapshot_record
 SELECT key,ordinality,v FROM jsonb_each(body)
 CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(value)='array' THEN value ELSE '[]'::jsonb END) WITH ORDINALITY a(v,ordinality);
END $$;
CREATE FUNCTION erp_next_rowlab.read_snapshot() RETURNS jsonb
LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT coalesce(jsonb_object_agg(s.section,CASE WHEN s.is_array THEN
  coalesce((SELECT jsonb_agg(r.payload ORDER BY r.ordinal) FROM erp_next_rowlab.snapshot_record r WHERE r.section=s.section),'[]'::jsonb)
  ELSE s.scalar END),'{}'::jsonb) FROM erp_next_rowlab.snapshot_section s
$$;
-- A repeated command with the same ID and exact request returns the original response.
-- Competing commands on different lots lock different rows. Same-lot commands serialize on that lot.
CREATE FUNCTION erp_next_rowlab.apply_stock(p_id uuid,p_actor uuid,p_kind text,p_changes jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path='' AS $$
DECLARE n int; c erp_next_rowlab.command%ROWTYPE; e record; result jsonb;
BEGIN
 IF p_actor IS NULL OR p_id IS NULL OR p_kind NOT IN ('receipt','output','move','adjust') OR
 jsonb_typeof(p_changes) IS DISTINCT FROM 'array' OR jsonb_array_length(p_changes) NOT BETWEEN 1 AND 100 THEN
 RAISE EXCEPTION 'invalid request'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_changes) x WHERE
 jsonb_typeof(x) IS DISTINCT FROM 'object' OR jsonb_typeof(x->'key') IS DISTINCT FROM 'string' OR
 length(x->>'key') NOT BETWEEN 1 AND 1000 OR jsonb_typeof(x->'delta') IS DISTINCT FROM 'number') THEN
 RAISE EXCEPTION 'invalid delta'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_changes) x WHERE
 (x->>'delta')::numeric=0 OR abs((x->>'delta')::numeric)>999999999999999 OR
 round((x->>'delta')::numeric,3)<>(x->>'delta')::numeric OR
 (p_kind='receipt' AND (x->>'delta')::numeric<0) OR (p_kind='output' AND (x->>'delta')::numeric>0)) OR
 (SELECT count(DISTINCT x->>'key') FROM jsonb_array_elements(p_changes) x)<>jsonb_array_length(p_changes) THEN
 RAISE EXCEPTION 'invalid quantity'; END IF;
 IF p_kind='move' AND (jsonb_array_length(p_changes)<>2 OR (SELECT sum((x->>'delta')::numeric) FROM jsonb_array_elements(p_changes) x)<>0) THEN
 RAISE EXCEPTION 'unbalanced movement'; END IF;
 INSERT INTO erp_next_rowlab.command(id,actor,kind,request) VALUES(p_id,p_actor,p_kind,p_changes) ON CONFLICT DO NOTHING;
 GET DIAGNOSTICS n=ROW_COUNT;
 IF n=0 THEN
  SELECT * INTO c FROM erp_next_rowlab.command WHERE id=p_id;
  IF c.actor IS DISTINCT FROM p_actor OR c.kind IS DISTINCT FROM p_kind OR c.request IS DISTINCT FROM p_changes THEN RAISE EXCEPTION 'idempotency conflict'; END IF;
  RETURN c.result;
 END IF;
 -- Deterministic row lock order, including insertion of absent stock keys.
 FOR e IN SELECT x->>'key' AS key,(x->>'delta')::numeric AS delta FROM jsonb_array_elements(p_changes) x ORDER BY x->>'key' LOOP
  INSERT INTO erp_next_rowlab.stock(lot_key,quantity) VALUES(e.key,0) ON CONFLICT DO NOTHING;
  PERFORM 1 FROM erp_next_rowlab.stock WHERE lot_key=e.key FOR UPDATE;
  IF (SELECT quantity FROM erp_next_rowlab.stock WHERE lot_key=e.key)+e.delta<0 THEN RAISE EXCEPTION 'insufficient stock' USING ERRCODE='23514'; END IF;
 END LOOP;
 FOR e IN SELECT x->>'key' AS key,(x->>'delta')::numeric AS delta FROM jsonb_array_elements(p_changes) x ORDER BY x->>'key' LOOP
  UPDATE erp_next_rowlab.stock SET quantity=quantity+e.delta,version=version+1 WHERE lot_key=e.key;
  INSERT INTO erp_next_rowlab.stock_event(command_id,lot_key,delta) VALUES(p_id,e.key,e.delta);
 END LOOP;
 SELECT jsonb_agg(jsonb_build_object('key',s.lot_key,'quantity',s.quantity,'version',s.version) ORDER BY s.lot_key) INTO result
 FROM erp_next_rowlab.stock s WHERE s.lot_key IN(SELECT x->>'key' FROM jsonb_array_elements(p_changes) x);
 UPDATE erp_next_rowlab.command SET result=apply_stock.result WHERE id=p_id;
 RETURN result;
END $$;
CREATE FUNCTION erp_next_rowlab.apply_payment(p_id uuid,p_actor uuid,p_allocations jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path='' AS $$
DECLARE n int; c erp_next_rowlab.command%ROWTYPE; e record; f erp_next_rowlab.finance%ROWTYPE; answer jsonb;
BEGIN
 IF p_id IS NULL OR p_actor IS NULL OR jsonb_typeof(p_allocations) IS DISTINCT FROM 'array' OR jsonb_array_length(p_allocations) NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'invalid request'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_allocations) x WHERE jsonb_typeof(x->'key') IS DISTINCT FROM 'string' OR
 jsonb_typeof(x->'amount') IS DISTINCT FROM 'number') THEN RAISE EXCEPTION 'invalid allocation'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_allocations) x WHERE (x->>'amount')::numeric<=0 OR (x->>'amount')::numeric>9223372036854775807 OR
 trunc((x->>'amount')::numeric)<>(x->>'amount')::numeric) OR
 (SELECT count(DISTINCT x->>'key') FROM jsonb_array_elements(p_allocations) x)<>jsonb_array_length(p_allocations) THEN RAISE EXCEPTION 'invalid allocation'; END IF;
 INSERT INTO erp_next_rowlab.command(id,actor,kind,request) VALUES(p_id,p_actor,'payment',p_allocations) ON CONFLICT DO NOTHING;
 GET DIAGNOSTICS n=ROW_COUNT;
 IF n=0 THEN
  SELECT * INTO c FROM erp_next_rowlab.command WHERE id=p_id;
  IF c.actor IS DISTINCT FROM p_actor OR c.kind<>'payment' OR c.request IS DISTINCT FROM p_allocations THEN RAISE EXCEPTION 'idempotency conflict'; END IF;
  RETURN c.result;
 END IF;
 FOR e IN SELECT x->>'key' AS key,(x->>'amount')::bigint AS amount FROM jsonb_array_elements(p_allocations) x ORDER BY x->>'key' LOOP
  SELECT * INTO f FROM erp_next_rowlab.finance WHERE document_id=e.key FOR UPDATE;
  IF NOT FOUND OR e.amount>f.amount-f.paid THEN RAISE EXCEPTION 'insufficient outstanding balance' USING ERRCODE='23514'; END IF;
 END LOOP;
 FOR e IN SELECT x->>'key' AS key,(x->>'amount')::bigint AS amount FROM jsonb_array_elements(p_allocations) x ORDER BY x->>'key' LOOP
  UPDATE erp_next_rowlab.finance SET paid=paid+e.amount,version=version+1 WHERE document_id=e.key;
  INSERT INTO erp_next_rowlab.allocation(command_id,document_id,amount) VALUES(p_id,e.key,e.amount);
 END LOOP;
 SELECT jsonb_agg(jsonb_build_object('key',document_id,'paid',paid,'version',version) ORDER BY document_id) INTO answer
 FROM erp_next_rowlab.finance WHERE document_id IN(SELECT x->>'key' FROM jsonb_array_elements(p_allocations) x);
 UPDATE erp_next_rowlab.command SET result=answer WHERE id=p_id;
 RETURN answer;
END $$;
REVOKE ALL ON SCHEMA erp_next_rowlab FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA erp_next_rowlab FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA erp_next_rowlab FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA erp_next_rowlab FROM PUBLIC;
