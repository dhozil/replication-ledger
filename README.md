# Replication Ledger

Replication Ledger is a GenLayer intelligent contract for evidence-backed assessment of research replication reports. A submitter registers a claim, a protocol, an original source document, and a replication report. The contract fetches both committed documents, checks their SHA-256 digests, and asks the leader and validators to independently assess whether the report reproduces the source-supported claim under the registered protocol.

It records a categorical assessment of submitted evidence. It does not run experiments, certify research validity, or label researchers fraudulent. Applications can query `is_replicated(submitter, study_id)` as a signal in an evidence-review workflow.

## Assessment categories

| Status | Interpretation | `is_replicated` |
| --- | --- | --- |
| `replicated` | The report directly tests the source-supported claim and reports an outcome matching the protocol. | `true` after successful review |
| `partial` | The report tests the claim but omits a material outcome or protocol condition. | `false` |
| `not_reproduced` | A direct, sufficiently described replication reports a conflicting outcome. | `false` |
| `inconclusive` | Evidence is missing, indirect, ambiguous, or underspecified. | `false` |

These are AI-mediated judgments over documents. An unreviewed record has an empty status and returns `false` from `is_replicated`.

## Workflow

1. Publish the original source and replication report at stable HTTPS URLs. Compute SHA-256 digests from the exact bytes served by those URLs.
2. Call `register_study` with an ID, claim, protocol, URLs, and digests. Registration fixes the inputs and validates their format without fetching the evidence.
3. The registering wallet calls `review`. The contract retrieves both documents and checks HTTP status, size, UTF-8 decoding, and hashes before supplying their contents to the assessment.
4. Validators independently fetch and assess the evidence, check support for the claim in the original source, and compare the exact bound category with the leader's result.
5. Read the outcome using `get_study` or `is_replicated`.

IDs are unique per submitting wallet. Different wallets can use the same local ID without overwriting one another's records. A successfully reviewed record cannot be reviewed again, including after an `inconclusive` outcome. Register a new ID for revised materials to preserve earlier attempts.

## Contract interface

| Method | Access | Description |
| --- | --- | --- |
| `register_study(study_id, claim, protocol, source_url, source_sha256, evidence_url, evidence_sha256)` | Write | Creates a caller-owned pending study with committed source and report references. |
| `review(study_id)` | Write | Reviews the caller's pending study once and returns the agreed category. |
| `get_study(submitter, study_id)` | View | Returns the submitter, claim, protocol, URLs, digests, review flag, status, and finding. |
| `is_replicated(submitter, study_id)` | View | Returns whether the record has been reviewed and classified as `replicated`. |

Unknown records raise an error in both view methods.

### Input limits

| Input | Limit |
| --- | --- |
| Study ID | 1–64 characters |
| Claim | Nonblank printable text, up to 1,000 UTF-8 bytes |
| Protocol | Nonblank printable text, up to 2,000 UTF-8 bytes |
| Each URL | HTTPS prefix, at most 500 characters |
| Each digest | 64 hexadecimal characters; stored in lowercase |
| Each document | HTTP 200, nonempty, at most 200,000 bytes and 12,000 decoded UTF-8 characters |

Claim and protocol validation permits LF line endings. These limits apply independently to each document.

## Consensus and stored state

The assessment result contains an input binding and a status. The binding includes the study ID, submitter, claim, protocol, URLs, and hashes. Validators independently repeat the fetch and classification and compare that result with the leader's.

The model's free-form note is checked for shape but discarded. The stored finding is derived only from the category, for example `Consensus assessment: replicated`. Unverified narrative is not reused as evidence in a later decision.

A successful review sets the status, derived finding, and reviewed flag. Failed execution does not complete the review. Inspect the transaction's own receipt and read the record before retrying: an `ACCEPTED` or `FINALIZED` lifecycle status alone does not establish execution success.

## Security and trust boundaries

- **Evidence integrity:** Hash checks bind retrieved bytes to registration. They do not authenticate the publisher, report author, or experiment. The submitter chooses both URLs and digests; integrations must establish source provenance separately.
- **Protocol timing:** Registration fixes the protocol before contract review. It does not prove public preregistration before the experiment or before results were known.
- **Ownership and replay:** The storage key includes the caller's address. Review cannot select another wallet's record, and the reviewed flag prevents a second successful review.
- **Public data:** View methods are public. Treat claims, protocols, evidence references, and results as public chain data.
- **Availability:** Sources can disappear or change and validators can disagree. An undetermined transaction is not a successful assessment. Retry only after checking whether a review was applied.
- **Scientific scope:** An agreed category evaluates submitted text. It does not independently reproduce experiments or provide an exhaustive scientific review. The contract holds no research escrow or payout funds.

## Deployment

| Property | Value |
| --- | --- |
| Network | GenLayer StudioNet |
| Chain ID | `61999` |
| Address | `0x4650aF4814425Adaa267AbA375404A7DC042b90c` |
| Verified source commit | `60c2e8b744dfc467559c8e2815b8a79a730220e4` |
| Source comparison | December 22, 2026; deployed source matched local source after line-ending normalization |

Verify the address and network before integration. README updates do not change deployed behavior; contract source changes require a new deployment and source comparison.

## Development and tests

Use Python 3.12 and the pinned dependencies. Direct-mode tests also need a GenVM runner bundle containing the exact `py-genlayer` hash in the contract header. On Windows PowerShell, set `GENVM_PREBUILT_DIR` to the extracted bundle root. The validated local setup used a `v0.6.0-rc19` bundle containing that runner.

```powershell
python -m pip install -r requirements.txt
$env:GENVM_PREBUILT_DIR = 'C:/path/to/extracted-genvm-bundle'
$env:PYTHONIOENCODING = 'utf-8'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -m pytest tests -q
genvm-lint check contracts/replication_ledger.py
```

Replace the example bundle path with your local directory. Without the override, the current test loader can request a legacy bundle whose download returns HTTP 404. UTF-8 output supports the linter on Windows, and the thread limits bound local numerical-library resource use. This setup does not change the contract's pinned runner.

The direct-mode tests cover successful assessment, invalid registration, duplicate IDs, repeated review, source and report hash mismatches, malformed model output, caller isolation, and independent validator checks. Web and model responses are mocked. All 11 cases passed in the validated setup. The compatibility layer in `conftest.py` supports the pinned SDK and Windows execution; these tests do not replace a live validator-network test.

### StudioNet checks

Manual checks on December 21–22, 2026 exercised successful assessment, rejection of mismatched evidence, and wallet isolation. The overlapping submission check sent a second review immediately after receiving the first hash while the first CLI process was still waiting:

| Transaction | Final observed result |
| --- | --- |
| `0xa1b4d1b833781037f83c8a9f49d949043611129b62c56973a84c45110d5feaca` | Finalized; `MAJORITY_AGREE`; `FINISHED_WITH_RETURN`. |
| `0xa0ef37336c7635ad4ad05dc0ddb762d20ec118e48f6d4be1fa8f8c99a9c571a1` | Finalized; `MAJORITY_AGREE`; `FINISHED_WITH_ERROR`, rollback: `Study already reviewed`. |

Both targeted `study-concurrent-20261222-2` for submitter `0x646454e139609564ae2bbda7762bb4adaa01b467`. The final record was reviewed with status `replicated`. Only one review succeeded. This tests overlapping submissions processed by the network; it does not establish simultaneous VM execution or exhaustive race safety.

An earlier pair included an `UNDETERMINED` result due to validator disagreement and was not counted as proof of replay rejection. Consensus availability remains dependent on evidence clarity, source availability, and validators. These targeted checks are not a formal security proof.

## Repository layout

- [Contract source](contracts/replication_ledger.py): storage, evidence acquisition, classification, and validator comparison.
- [Tests](tests/test_replication_ledger.py): direct-mode behavior and validator checks.
- [Test compatibility](conftest.py): pinned SDK and Windows support.
- [Network configuration](gltest.config.yaml): localnet and StudioNet settings.
- [Dependencies](requirements.txt): pinned development versions.

The GenVM runner is pinned in the contract's first line.
