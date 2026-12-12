//! Runs the worker until Ctrl-C, then cancels it and waits for it to finish.

use std::time::Duration;

use anyhow::Context;
use async_tasks::run_until_cancelled;
use tokio_util::sync::CancellationToken;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let token = CancellationToken::new();
    let worker = tokio::spawn(run_until_cancelled(token.clone(), Duration::from_secs(1)));

    tokio::signal::ctrl_c()
        .await
        .context("failed to listen for Ctrl-C")?;
    token.cancel();
    worker.await.context("the worker panicked")?;
    Ok(())
}
