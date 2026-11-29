# Operational safety phase 2 (draft)

- Direct payment/receipt corrections are limited to unallocated amounts, preserving original batch floors and a separate reason/actor history.
- Wrongly registered output/movement and internal receipts may be canceled only when unique, unsettled and without downstream production, later LOT work or stocktake dependencies. Original records are retained in a cancellation archive; numbers are never reused.
- Supplier receipt cancellation deliberately remains blocked pending an atomic QC claim guard. Actual physical returns must remain separate transactions, not corrections.
- Reconstruct depleted stock candidates from valid physical history for a current-day stocktake correction from 0, without inventing lots or editing original documents. Valuation remains outside this feature.
- Concurrent row-level data migration is not implemented by this commit. A versioned shadow ledger and command API must be tested without modifying active company data; no production DDL in this PR.
