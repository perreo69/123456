-- ERP next: read-only cutover preflight. Run with authorized database administrator.
-- No changes to the current snapshot, projection, QC records, or Pickle.
WITH source AS (
  SELECT revision, body FROM public.erp_next_company_state WHERE id=1
), tx AS (
  SELECT j.key AS section, e.value AS payload
  FROM source CROSS JOIN LATERAL jsonb_each(body) j
  CROSS JOIN LATERAL jsonb_array_elements(
    CASE WHEN jsonb_typeof(j.value)='array' THEN j.value ELSE '[]'::jsonb END
  ) e(value)
  WHERE j.key IN ('입고입력','출고입력','이동입력')
), duplicates AS (
  SELECT section,payload->>'_seq' AS seq,count(*) AS n
  FROM tx GROUP BY 1,2 HAVING count(*)>1 OR payload->>'_seq' IS NULL
)
SELECT source.revision,
       source.body IS NOT DISTINCT FROM erp_next_rows_private.reconstruct() AS exact_projection,
       (SELECT count(*) FROM erp_next_rows_private.record) AS projected_rows,
       (SELECT count(*) FROM erp_next_rows_private.section) AS sections,
       (SELECT count(*) FROM duplicates) AS invalid_transaction_id_groups,
       EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='public.erp_next_company_state'::regclass
         AND tgname='erp_next_qc_guard_claimed_receipts' AND tgenabled IN ('O','A')) AS qc_guard_enabled
FROM source;
-- Passing this preflight is necessary but NOT sufficient to switch the write path.
-- Stable IDs, atomic LOT/stock validation, trade/settlement/QC guards,
-- independent concurrent writes and conflicting same-LOT writes must be verified
-- on an isolated database before production cutover. Retain original snapshot and rollback path.
