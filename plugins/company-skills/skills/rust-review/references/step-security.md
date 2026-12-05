# Step: security

Area 4, high priority. Read this, and rust-practices' `references/security-secrets.md`, `references/security-crypto.md`, and `references/serialization.md`, before reviewing the change for security problems. The practices references hold the rules and safe examples. This file says what to look for in a change, what evidence shows it, and what is not a finding. The step finds defects by reading the code. The review compiles nothing, so it never runs clippy: it quotes CI's clippy result on the head commit, and uses the semgrep and cargo-deny output from step 5, as evidence.

## Contents

- [Secrets that leak](#secrets-that-leak)
- [Cryptography](#cryptography)
- [Untrusted input](#untrusted-input)
- [Evidence and tools](#evidence-and-tools)
- [Severity](#severity)
- [Not a finding](#not-a-finding)

## Secrets that leak

A secret is a key, a token, a password, a client secret, a challenge verifier, or plaintext that was encrypted. Look for one that the change lets reach a place it can be read:

- **`Debug` output**: a type that holds a secret in a plain `String`, `Vec<u8>`, or array and derives `Debug`, so `{:?}`, a panic, an error, or `tracing` prints it. Secret types are opaque wrappers whose `Debug` prints no value, as rust-practices' `references/security-secrets.md` shows.
- **Logs**: a secret in a `tracing` or `log` macro, a function that takes a secret with no `#[instrument(skip_all)]` or `skip(...)`, so its arguments are recorded, or `println!` of one.
- **Errors**: a secret in an error message or field.
- **Not zeroized**: a secret, or its hex or base64 encoding, held in a type that does not zeroize on drop, such as a plain `String` returned to the caller, or an intermediate buffer left behind. rust-practices' `references/serialization.md` says the encoded secret is secret too.
- **Hard-coded**: a real credential in source, tests that reach real services, or committed configuration. Quote the location and the kind of secret, never the secret. A committed secret stays in history: say it must be rotated.

## Cryptography

- **The wrong primitive for the job**: a cipher with no authentication, such as AES-CBC or AES-CTR alone, where AEAD was needed; a fast hash such as SHA-256 for stored credentials, or new bcrypt hashes, where Argon2id was needed (code that only verifies an existing bcrypt hash is not a finding: rust-practices allows bcrypt as a legacy option for hashes that already exist); a plain hash where a keyed MAC was needed; or a primitive written by hand. The library order is in rust-practices' `references/security-crypto.md`.
- **Missing associated data (AAD)**: a ciphertext sealed with no AAD, or with AAD that does not name where it lives, so it opens anywhere: in another tenant's row or another field.
- **Non-constant-time comparison or encoding**: `==` on a MAC, a token, a password hash, or a verifier, where the time taken shows how many bytes matched, and the fix is to compare in constant time; or `hex`, `base64`, or a hand-written encoder on a secret, where rust-practices names a constant-time encoder such as `base64ct`.
- **Weak randomness**: the `rand` crate's thread-local generator, `rand::random()`, or a fixed seed for a key, nonce, or token outside tests.
- **Unverified claims**: access granted on a JWT claim read before the signature is checked.

## Untrusted input

Also report input from outside the process that reaches a file path (`../` traversal), a shell command, SQL built with `format!`, or an allocation sized by the input with no limit. Trace where the value comes from and name the source in the finding. A value the program built itself is not untrusted input.

## Evidence and tools

Most findings here come from reading. Add these where step 5 has them:

- CI's clippy result on the head commit, for the security lint block rust-practices gives, such as `mem_forget`, `print_stdout`, and `dbg_macro`. Quote the lint, its file and line, and the run.
- semgrep `p/rust`, run for context when the network is allowed, as `checks.md` describes, and CI's SAST result. Quote the rule ID with the finding.
- cargo-deny's advisories, run for context when the network is allowed, and CI's result: an advisory against a crypto crate is reported here and under dependency management, once, with both areas named.

When none of them ran, record it as a limit and review by reading.

## Severity

- `critical`: the review traces a realistic path to exposure: a secret written to a log or error that leaves the process, a ciphertext that opens under another tenant's context, a stored password hash that is fast to crack.
- `major`: the problem is real, but the review cannot show the path, such as a secret type that derives `Debug` with no print of it in the change, or a secret not zeroized.
- `minor`: a broken rule with no demonstrated exposure, such as a constant-time encoder missing on a value that is not secret but is named like one.

## Not a finding

- Fake credentials or a fixed seed in a test that talks only to a local mock.
- A `Debug` that a manual `impl` or a secret wrapper already redacts.
- A comparison of public values, such as a key ID, with `==`.
- A theoretical attack with no path from input to the code.
