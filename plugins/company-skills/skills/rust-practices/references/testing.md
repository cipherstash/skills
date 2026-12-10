# Testing

How to write, name, run and measure Rust tests. This reference targets edition 2024 with a minimum of Rust 1.89. Its example is in the [examples workspace](../examples/Cargo.toml), with tokio 1. HTTP mocks and paused time are in [testing-mocks.md](testing-mocks.md), concurrency tests in [stress-testing.md](stress-testing.md), napi-rs crates in [napi-testing.md](napi-testing.md), and fuzz targets in [fuzzing.md](fuzzing.md).

## Running tests

Run tests with cargo-nextest. nextest does not run doctests, so run those with `cargo test --doc`. [checks.md](checks.md) has the commands CI runs.

1. Use the repository's own test tasks when it has them: a mise task, a Makefile or justfile target, or a cargo alias in `.cargo/config.toml`.
2. Load the test environment the way the repository documents, such as `mise x --env test -- <command>`, a `.env.test` file or a `docker compose` service. Do not guess environment variables.
3. With no task, run `cargo nextest run -p <package> -E 'test(<pattern>)'` and `cargo test --doc -p <package>`.

Use nextest for the normal test run and `cargo test --doc` for doctests. The minimum-Rust-version gate uses Cargo on the declared toolchain to test all workspace features.

## Coverage

Measure coverage with cargo-llvm-cov, as `cargo llvm-cov nextest`. Coverage is reported with no threshold: no `--fail-under` and no minimum percentage. Do not use tarpaulin.

## Test groups, not serial_test

nextest runs each test in its own process. The in-process lock from `#[serial]` cannot coordinate these processes. `#[file_serial]` uses a shared file lock. Use a nextest group for either case. To limit how many tests of a kind run at once, put them in a test group in `.config/nextest.toml`:

```toml
[test-groups]
serial-integration = { max-threads = 1 }

[[profile.default.overrides]]
filter = 'package(db-tests)'
test-group = 'serial-integration'
```

For tests that collide because they insert the same row, generate IDs and data per test and use those IDs in every query and cleanup. Keep the tests on the schema they exercise in production. Use a group when the resource itself must be shared. A new use of `serial_test` in a crate that runs under nextest is a review finding. A repository that still runs its tests with `cargo test` keeps the `serial_test` it has until it moves to nextest.

## Names: given a scenario, the test states the expectation

Put tests in nested modules. The module names the scenario, `given_<scenario>`, and the function names what is expected, such as `returns_error`, so the path reads as a sentence: `given_an_empty_cache::returns_the_fetched_token`. Never start a name with `test_`, and never pack the scenario and the expectation into one long name.

From [`testing/src/lib.rs`](../examples/testing/src/lib.rs):

```rust
    mod given_an_empty_cache {
        use super::*;

        #[tokio::test]
        async fn returns_the_fetched_token() {
            let cache = TokenCache::new(|| async { Ok(Token::new("fresh".to_owned())) });

            let token = cache.get().await.expect("the fetch should succeed");

            assert_eq!(
                token.expose(),
                "fresh",
                "the cache should return what it fetched"
            );
        }

        #[tokio::test]
        async fn returns_the_fetch_error() {
            let cache = TokenCache::new(|| async { Err(AuthError::AccessDenied) });

            let err = cache.get().await.expect_err("the fetch should fail");

            assert!(
                matches!(err, AuthError::AccessDenied),
                "expected AccessDenied, got: {err:?}"
            );
        }
    }
```

- Arrange, act and assert, with a blank line between each.
- When several tests in a scenario need the same setup, give the module a `scenario()` helper that returns it.
- Move an assertion that several tests repeat into an `assertions` submodule of plain functions.
- Move a large test module into its own file: `#[cfg(test)] mod tests;` in `src/cache.rs`, with the tests in `src/cache/tests.rs`.
- Test the error paths as well as the success path.

## Assertion messages

Give every `assert!`, `assert_eq!` and `assert_ne!` a message as its last argument, saying what should be true. In an `assert!`, put the actual value in the message with `{value:?}`, since `assert!` prints nothing else. Tests may call `.expect()` with a message saying what the test expected. `.unwrap()` and `.expect()` are allowed in tests: the workspace baseline does not deny them, and in a crate with the secrets lint block, its `cfg_attr(test, ...)` lines relax them, as [security-secrets.md](security-secrets.md) says. Never add `#[allow(clippy::unwrap_used)]` to a test module. To lift another lint for a test module, use `#[expect(lint, reason = "...")]`.

## Random test data

Generate IDs and other data in each test. Hard-coded IDs make parallel tests fight over the same database rows, which makes them slow or flaky. Use the `fake` crate for realistic values: `let name: String = Faker.fake();`.

- Pin fake 4 with rand 0.9 when using them together. fake 5 moved to rand 0.10, so keep `fake` and `rand` on matching versions.
- Implement `fake::Dummy<T>` on a domain type so tests can generate it, with a marker type as `T` for each shape you need, such as `Dummy<Role>`.
- Put `Dummy` impls and other test helpers behind a `test-utils` feature, with `fake` as an optional dependency, so they never ship in production.

## Property tests

Use `proptest` for a property that holds for every input, such as encode then decode giving back the input. In pull request CI, a property test runs with a fixed seed and a bounded number of cases. Long runs go on a schedule, as [fuzzing.md](fuzzing.md) says for fuzzing.
