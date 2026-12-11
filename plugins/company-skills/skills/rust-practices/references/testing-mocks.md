# Mock servers and paused time

How to test an HTTP client with mocktail, and timers with tokio's paused clock. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml), with mocktail 0.3, reqwest 0.13 and tokio 1. The client shown here uses HTTP on loopback for the mock server. Enable a TLS backend in reqwest for a production HTTPS endpoint. The names and assertion rules in [testing.md](testing.md) apply here, as does its version guidance when using fake with rand.

## Contents

- [A mocktail server per test](#a-mocktail-server-per-test)
- [Swapping mocks during a test](#swapping-mocks-during-a-test)
- [Paused time](#paused-time)

## A mocktail server per test

Use mocktail to mock HTTP services. Keep a crate's existing mocking library if it already uses another. Each test starts its own `MockServer`, so no test sees another's mocks and the tests can run at once. Point the client under test at the server's URL:

From [`testing/src/client.rs`](../examples/testing/src/client.rs):

```rust
    /// Starts a server of its own for one test, so no test sees another's mocks.
    async fn start_server(mocks: MockSet) -> MockServer {
        let server = MockServer::new_http("token").with_mocks(mocks);
        server.start().await.expect("the mock server should start");
        server
    }

    fn client_for(server: &MockServer) -> TokenClient {
        TokenClient::new(server.url("").to_string())
    }

    mod given_a_registered_client {
        use super::*;

        #[tokio::test]
        async fn returns_the_token() {
            let mut mocks = MockSet::new();
            mocks.mock(|when, then| {
                when.post().path("/oauth/token");
                then.text("token-123");
            });
            let server = start_server(mocks).await;

            let token = client_for(&server)
                .fetch_token()
                .await
                .expect("the fetch should succeed");

            assert_eq!(
                token.expose(),
                "token-123",
                "the client should return the body as the token"
            );
        }
    }
```

The client returns the token in a type that zeroizes on drop and prints no part of itself, as [security-secrets.md](security-secrets.md#secret-types) says for every secret. The test reads its text through `expose`, which only code in the crate can call:

From [`testing/src/token.rs`](../examples/testing/src/token.rs):

```rust
/// A bearer token. Its text is zeroized when it drops, and its `Debug` prints no part of it.
pub struct Token(Zeroizing<String>);
```

- Keep helpers at the top of the test module: response builders such as `fn token_json() -> serde_json::Value`, a `start_server`, and a `client_for` that injects the server's URL.
- Cover the error responses as well as success. mocktail's `then` has a helper for each status, such as `bad_request()`, `unauthorized()` and `internal_server_error()`, each followed by the body.
- Put helpers that several test files share in a `test_support` module.

## Swapping mocks during a test

To test caching, polling or retries, change what the server answers part-way through. Call `server.mocks().clear()`, then register the new mocks with `server.mocks().mock(...)`. To test a cache, swap in a mock that fails, so a second call that reaches the server fails the test. To swap while a poll runs, join the poll with a future that sleeps then swaps, using `tokio::join!`.

## Paused time

Give any test of timers, polling, retries or sleeps `#[tokio::test(start_paused = true)]`. With the clock paused, tokio moves time forward as soon as every task is waiting on a timer, so a five-second interval takes no real time, and `tokio::time::Instant` shows exactly how much time passed:

From [`testing/src/poll.rs`](../examples/testing/src/poll.rs):

```rust
#[cfg(test)]
mod given_a_polling_interval {
    use tokio::time::Instant;

    use super::*;

    #[tokio::test(start_paused = true)]
    async fn returns_on_the_third_check() {
        let start = Instant::now();
        let mut checks = 0;

        let token = poll_until(Duration::from_secs(5), || {
            checks += 1;
            let ready = checks == 3;
            async move { ready.then_some("token") }
        })
        .await;

        assert_eq!(token, "token", "the poll should return the check's value");
        assert_eq!(
            start.elapsed(),
            Duration::from_secs(10),
            "the third check should come two intervals in"
        );
    }

    #[tokio::test(start_paused = true)]
    async fn waits_an_interval_after_a_slow_check() {
        let start = Instant::now();
        let mut checks = 0;

        let token = poll_until(Duration::from_secs(5), || {
            checks += 1;
            let slow = checks == 1;
            let ready = checks == 3;
            async move {
                if slow {
                    tokio::time::sleep(Duration::from_secs(20)).await;
                }
                ready.then_some("token")
            }
        })
        .await;

        assert_eq!(token, "token", "the poll should return the check's value");
        assert_eq!(
            start.elapsed(),
            Duration::from_secs(25),
            "the checks after a slow one should still come an interval apart"
        );
    }
}
```

The second test checks the poll loop's `MissedTickBehavior`. A `tokio::time::interval` runs every tick it missed at once by default, so after a slow check the next checks would all start together and could trip a rate limit, such as OAuth's `slow_down`. A poll loop sets `ticker.set_missed_tick_behavior(MissedTickBehavior::Delay)`, so each check comes an interval after the last.

- Use `tokio::time`, not `std::thread::sleep` or `std::time::Instant`, in the code under test, or the paused clock cannot control it. Paused time needs tokio's `test-util` feature, as a dev-dependency.
- The clock also moves forward while the test waits on real I/O, such as a request to a mock server. A client timeout can then fire at once. Test the timer logic apart from the I/O where you can, as above.
