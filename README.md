# Replication Ledger

This contract records an original study source and replication report alongside a preregistered research claim and protocol. Both documents are pinned by URL and SHA-256 at registration. GenLayer validators fetch both, check that the registered claim is supported by the original source, and independently classify the report as `replicated`, `partial`, `not_reproduced`, or `inconclusive`.

The ledger does not label research fraudulent. IDs are scoped to the submitting wallet, only that wallet can trigger review, and read methods take the submitter address and local study ID. A new ID is required after an inconclusive result to preserve each attempt. Applications can query `is_replicated(submitter, study_id)` to gate a workflow.

The contract checks that fetched bytes match the registrant's hashes; it does not independently authenticate the publisher, study provenance, or report authorship. Integrations should verify provenance before registration.

Run `genvm-lint check contracts/replication_ledger.py` and `python -m pytest tests -q` from this folder.
