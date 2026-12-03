import { setTimeout } from "node:timers/promises";

/**
 * Calls `check` every `intervalMs` until it returns true. Rejects with an
 * `AbortError` when `signal` aborts, and never calls `check` after that.
 */
export async function poll(
  check: (signal: AbortSignal) => Promise<boolean>,
  intervalMs: number,
  signal: AbortSignal,
): Promise<void> {
  signal.throwIfAborted();
  while (!(await check(signal))) {
    signal.throwIfAborted();
    await setTimeout(intervalMs, undefined, { signal });
    signal.throwIfAborted();
  }
  // A check that passed after the signal aborted does not count.
  signal.throwIfAborted();
}
