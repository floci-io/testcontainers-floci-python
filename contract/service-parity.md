# Service configuration inventory

Run `python3 scripts/check-service-parity.py --self-test` offline using Python 3.9 or newer.
The script uses only the standard library. CI runs it beside the shared configuration-alias check.

`service-parity-reference.json` pins the Java and emulator source commits used for this inventory.
It lists reviewed Java service tokens, accepted keys and explicitly explained exceptions per cloud.
The reference checksum covers the complete payload, including revision pins and exception reasons.
`service-parity-baseline.json` records this language's reviewed source-key lower bound, its reference
checksum and a checksum of its own payload. The recorded source revision is the base before the
inventory update, so a subsequent guard commit does not require a circular revision reference.

The guard rejects unknown inventoried keys and deletion of baseline keys. Language adapters recognize
literal keys and the repository's service-token/settings patterns. C-style comments and Python
comments/docstrings do not count. The Go adapter handles one-line calls, nested arguments and quoted
parentheses, and ignores calls/settings that appear only inside quoted examples. Negative fixtures
exercise these cases, future unknown services/properties, source deletion and reference/baseline edits.

This measures static source presence. It does not execute the configs, establish public registration,
inspect defaults or evaluate conditional behavior. Arbitrary dynamic map keys and code patterns outside
the adapters can be missed; dead executable branches or unused code literals can still count. Complete
properties, caller ownership, disabling/replacement, socket decisions, ports, inline files and SDK
operations require independent unit/integration tests. A matching service inventory is not proof of
complete emulator API or behavioral coverage.

To refresh the inventory, first review the pinned Java/emulator changes and relevant tests. Update
source revisions and accepted keys together, keeping an explicit reason for each additional key.
Generate the language baseline from the reviewed implementation after it is stable. Recompute each
checksum over its complete JSON payload excluding its own checksum field, using sorted object keys
and compact separators (`(',', ':')`). Refresh the baseline's reference link when the reference changes,
then run both offline contract checks and the language's affected unit/SDK checks. Do not erase a
baseline key simply to make a failing deletion check pass.

The checksums detect inconsistent inventory edits; they are not signatures or an authenticity claim.
