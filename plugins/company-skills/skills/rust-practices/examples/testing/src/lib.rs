//! A token cache, a token client and a poll loop, with the tests that the testing references quote.

pub mod client;
pub mod codes;
pub mod poll;
#[cfg(test)]
mod stress_tests;
pub mod token;

use std::fmt;

use tokio::sync::OnceCell;

pub use codes::AuthError;
pub use reqwest::Error as HttpError;
pub use token::Token;
pub use zeroize::Zeroizing;

/// Caches a token, fetching it once however many callers ask for it at the same time.
pub struct TokenCache<F> {
    fetch: F,
    token: OnceCell<Token>,
}

impl<F, Fut> TokenCache<F>
where
    F: Fn() -> Fut,
    Fut: Future<Output = Result<Token, AuthError>>,
{
    /// Creates an empty cache that calls `fetch` for its token.
    pub fn new(fetch: F) -> Self {
        Self {
            fetch,
            token: OnceCell::new(),
        }
    }

    /// Returns the cached token, fetching it first if the cache is empty.
    ///
    /// # Errors
    ///
    /// Returns the fetch's error, and leaves the cache empty so the next call fetches again.
    pub async fn get(&self) -> Result<&Token, AuthError> {
        self.token.get_or_try_init(&self.fetch).await
    }
}

/// Says whether a token is cached, and prints neither the token nor the fetch.
impl<F> fmt::Debug for TokenCache<F> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("TokenCache")
            .field("cached", &self.token.initialized())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::{AtomicUsize, Ordering};

    use super::*;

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

    mod given_a_cached_token {
        use super::*;

        #[tokio::test]
        async fn returns_it_without_fetching_again() {
            let fetches = AtomicUsize::new(0);
            let cache = TokenCache::new(|| {
                fetches.fetch_add(1, Ordering::SeqCst);
                async { Ok(Token::new("cached".to_owned())) }
            });
            cache.get().await.expect("the first fetch should succeed");

            let token = cache
                .get()
                .await
                .expect("the cached token should be returned");

            assert_eq!(
                token.expose(),
                "cached",
                "the second call should return the cached token"
            );
            assert_eq!(
                fetches.load(Ordering::SeqCst),
                1,
                "only the first call should fetch"
            );
        }

        #[tokio::test]
        async fn debug_prints_no_part_of_it() {
            fn fetch() -> std::future::Ready<Result<Token, AuthError>> {
                std::future::ready(Ok(Token::new("live-access-token".to_owned())))
            }
            let cache = TokenCache::new(fetch as fn() -> _);
            cache.get().await.expect("the fetch should succeed");

            let debug = format!("{cache:?}");

            assert!(
                !debug.contains("live-access-token"),
                "the cache's Debug should not print the token, got: {debug}"
            );
        }
    }
}
