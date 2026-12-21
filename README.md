# Replication Ledger

ReplicationLedger records a hash-bound evidence packet for a preregistered research claim and protocol. GenLayer validators independently review whether the packet tests the same claim and classify it as \`replicated\`, \`partial\`, \`not_reproduced\`, or \`inconclusive\`.

The ledger does not label research fraudulent. It stores one categorical assessment and the exact claim, protocol, evidence URL, and evidence digest used for that review. Applications can query is_replicated to gate a workflow on a consensus-confirmed replication. Evidence should include the replication setup, measured outcomes, and enough detail to compare them with the registered protocol.

Run \`genvm-lint check contracts/replication_ledger.py\` and \`python -m pytest tests -q\` from this folder.

