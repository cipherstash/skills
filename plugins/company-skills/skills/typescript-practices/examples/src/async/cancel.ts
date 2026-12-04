import { setTimeout } from "node:timers/promises";

/**
 * Calls `check` every `intervalMs` until it returns true. When `signal`
 * aborts, rejects with the signal's reason, or with an `AbortError` whose
 * `cause` is the reason if it aborts during the wait. Never calls `check`
 * after the signal aborts.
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
