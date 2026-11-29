-- ChatGPT ERP only: additive shadow projection. Original snapshot remains authoritative.
SET LOCAL lock_timeout='5s';
LOCK TABLE public.erp_next_company_state IN SHARE ROW EXCLUSIVE MODE;
CREATE SCHEMA erp_next_rows_private;
REVOKE ALL ON SCHEMA erp_next_rows_private FROM public,anon,authenticated;
CREATE TABLE erp_next_rows_private.section (
 name text PRIMARY KEY, kind text NOT NULL CHECK(kind IN ('array','object','scalar')),
 scalar jsonb, CHECK((kind='scalar' AND scalar IS NOT NULL) OR (kind<>'scalar' AND scalar IS NULL))
);
CREATE TABLE erp_next_rows_private.record (
 section text NOT NULL REFERENCES erp_next_rows_private.section(name) ON DELETE CASCADE,
 row_key text NOT NULL, ordinal bigint NOT NULL, payload jsonb NOT NULL, PRIMARY KEY(section,row_key)
);
ALTER TABLE erp_next_rows_private.section ENABLE ROW LEVEL SECURITY;
ALTER TABLE erp_next_rows_private.record ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA erp_next_rows_private FROM public,anon,authenticated;
CREATE FUNCTION erp_next_rows_private.project(old_body jsonb,new_body jsonb) RETURNS void
LANGUAGE plpgsql SET search_path='' AS $$
DECLARE part record; typ text;
BEGIN
 IF jsonb_typeof(new_body) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'invalid company snapshot'; END IF;
 DELETE FROM erp_next_rows_private.section s WHERE NOT (new_body?s.name);
 FOR part IN SELECT key,value FROM jsonb_each(new_body) WHERE old_body IS NULL OR old_body->key IS DISTINCT FROM value LOOP
  typ:=CASE jsonb_typeof(part.value) WHEN 'array' THEN 'array' WHEN 'object' THEN 'object' ELSE 'scalar' END;
  INSERT INTO erp_next_rows_private.section(name,kind,scalar)
  VALUES(part.key,typ,CASE WHEN typ='scalar' THEN part.value END)
  ON CONFLICT(name) DO UPDATE SET kind=excluded.kind,scalar=excluded.scalar
  WHERE (section.kind,section.scalar) IS DISTINCT FROM (excluded.kind,excluded.scalar);
  IF typ='array' THEN
   DELETE FROM erp_next_rows_private.record r WHERE r.section=part.key AND (r.row_key<>r.ordinal::text OR r.ordinal<1 OR r.ordinal>jsonb_array_length(part.value));
   INSERT INTO erp_next_rows_private.record(section,row_key,ordinal,payload)
    SELECT part.key,ordinality::text,ordinality,v FROM jsonb_array_elements(part.value) WITH ORDINALITY x(v,ordinality)
    ON CONFLICT(section,row_key) DO UPDATE SET ordinal=excluded.ordinal,payload=excluded.payload
    WHERE (record.ordinal,record.payload) IS DISTINCT FROM (excluded.ordinal,excluded.payload);
  ELSIF typ='object' THEN
   DELETE FROM erp_next_rows_private.record r WHERE r.section=part.key AND (r.ordinal<>0 OR NOT (part.value?r.row_key));
   INSERT INTO erp_next_rows_private.record(section,row_key,ordinal,payload)
    SELECT part.key,key,0,value FROM jsonb_each(part.value)
    ON CONFLICT(section,row_key) DO UPDATE SET ordinal=excluded.ordinal,payload=excluded.payload
    WHERE (record.ordinal,record.payload) IS DISTINCT FROM (excluded.ordinal,excluded.payload);
  ELSE
   DELETE FROM erp_next_rows_private.record r WHERE r.section=part.key;
  END IF;
 END LOOP;
END $$;
CREATE FUNCTION erp_next_rows_private.reconstruct() RETURNS jsonb
LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT coalesce(jsonb_object_agg(s.name,CASE s.kind
 WHEN 'array' THEN coalesce((SELECT jsonb_agg(r.payload ORDER BY r.ordinal) FROM erp_next_rows_private.record r WHERE r.section=s.name),'[]'::jsonb)
 WHEN 'object' THEN coalesce((SELECT jsonb_object_agg(r.row_key,r.payload) FROM erp_next_rows_private.record r WHERE r.section=s.name),'{}'::jsonb)
 ELSE s.scalar END),'{}'::jsonb)
 FROM erp_next_rows_private.section s
$$;
CREATE FUNCTION erp_next_rows_private.project_on_save() RETURNS trigger
LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
 IF NEW.body IS DISTINCT FROM OLD.body THEN PERFORM erp_next_rows_private.project(OLD.body,NEW.body); END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA erp_next_rows_private FROM public,anon,authenticated;
SELECT erp_next_rows_private.project(NULL,body) FROM public.erp_next_company_state WHERE id=1;
DO $$ BEGIN
 IF (SELECT body FROM public.erp_next_company_state WHERE id=1) IS DISTINCT FROM erp_next_rows_private.reconstruct() THEN RAISE EXCEPTION 'row projection mismatch'; END IF;
END $$;
CREATE TRIGGER erp_next_row_projection AFTER UPDATE OF body ON public.erp_next_company_state FOR EACH ROW EXECUTE FUNCTION erp_next_rows_private.project_on_save();
