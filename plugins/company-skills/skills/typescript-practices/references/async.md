# Async code

How to write code that waits: await every promise, pass an `AbortSignal` down so a caller can cancel, and choose between `Promise.all` and `Promise.allSettled`. The examples target TypeScript 7.0 and Node 24, with the compiler settings that [checks.md](checks.md) requires. They are quoted from the [examples package](../examples/package.json), where CI type-checks, lints, and tests them.

## Await every promise

A promise that nothing awaits is un-awaited. Its rejection is lost or crashes the process with an unhandled rejection, and the code after it runs before its work is done.

- `await` every promise, or `return` it to a caller that does. oxlint's `no-floating-promises` rule reports one that is neither.
- Do not pass an `async` function where a caller expects a function that returns nothing, such as an `Array.prototype.forEach` callback or an event listener. Nothing awaits the promise it returns. oxlint's `no-misused-promises` rule reports it. Use a `for...of` loop with `await`, or map to promises and await them together.
- Start work in the background only when nothing needs its result. Mark it with `void`, give it a `.catch()` that logs the failure, and add a comment saying why nothing waits for it.
- Inside `try`, write `return await`, so a rejection reaches the `catch`. [error-handling.md](error-handling.md) shows it.
- Never mix callbacks and promises in one API. Wrap a callback API once with `util.promisify`, or use the `node:*/promises` modules.

## Cancellation with `AbortSignal`

A function that waits on the network, a timer, a file, or a child process takes an `AbortSignal` and passes it to every call it makes that accepts one: `fetch`, `node:timers/promises`, `node:fs/promises`, streams, and `child_process`. The caller decides when to stop. From [`src/async/cancel.ts`](../examples/src/async/cancel.ts):

```ts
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
```

- The caller makes the signal: `AbortSignal.timeout(ms)` for a deadline, an `AbortController` to cancel by hand, and `AbortSignal.any([a, b])` for whichever comes first.
- When the signal aborts, the waiting call rejects. Node's own APIs reject with an error named `AbortError` whose `cause` is the signal's `reason`. `fetch` rejects with the `reason` itself, which `AbortSignal.timeout` makes a `TimeoutError`. Let the rejection reach the caller. Catch it only to clean up, then rethrow it.
- In a loop of steps that take no signal, call `signal.throwIfAborted()` before each step, as `poll` does before each check. Pass the signal on to callbacks too, so `check` can stop its own work.
- Remove an `abort` event listener in a `finally` when the work finishes. Or register it with `{ signal }` from an `AbortController` made for the call, and abort that controller when the work finishes. Otherwise a long-lived signal that never aborts keeps every listener alive. `{ once: true }` does not prevent this: it removes the listener only after the event fires.
- A public function may make the signal optional, as `fetch` does. Under `exactOptionalPropertyTypes`, declare it as `signal?: AbortSignal | undefined` in an options object if callers pass `undefined` through.

## `Promise.all` or `Promise.allSettled`

- Use `Promise.all` when every result is needed and one failure makes the rest useless. It rejects with the first failure. It does not stop the other promises: they keep running, and their results and failures are lost. Pass them one shared signal and abort it when `Promise.all` rejects, so they stop.
- Use `Promise.allSettled` when the pieces of work are independent and each failure must be reported. It waits for every promise and never rejects. Each result has a `status` of `"fulfilled"` with a `value`, or `"rejected"` with a `reason`.

From [`src/async/all-settled.ts`](../examples/src/async/all-settled.ts):

```ts
/**
 * Revokes every key, `batchSize` at a time, and returns the IDs whose
 * revocation failed. Each call gets `signal`, and no batch starts after it
 * aborts. Throws a `RangeError` unless `batchSize` is a positive integer.
 */
export async function revokeAll(
  keyIds: readonly string[],
  revoke: (keyId: string, signal: AbortSignal) => Promise<void>,
  batchSize: number,
  signal: AbortSignal,
): Promise<string[]> {
  if (!Number.isInteger(batchSize) || batchSize <= 0) {
    throw new RangeError(`batchSize must be a positive integer: ${batchSize}`);
  }
  const failed: string[] = [];
  for (let start = 0; start < keyIds.length; start += batchSize) {
    signal.throwIfAborted();
    const batch = keyIds.slice(start, start + batchSize);
    // An async callback turns a synchronous throw into a rejection, so one
    // bad call does not stop the rest of the batch from starting.
    const results = await Promise.allSettled(
      batch.map(async (keyId) => revoke(keyId, signal)),
    );
    // A loop, not push(...ids): a spread of a large batch can exceed the
    // engine's limit on arguments.
    for (const [i, keyId] of batch.entries()) {
      if (results[i]?.status === "rejected") {
        failed.push(keyId);
      }
    }
  }
  return failed;
}
```

- Map with an arrow function that passes only the argument you mean. `keyIds.map(revoke)` would also pass the index and the array.
- `Promise.race` settles with the first promise to settle, and `Promise.any` with the first to fulfil. Neither stops the others. To time out a call, pass it `AbortSignal.timeout(ms)` instead of racing it against a timer.

## How much runs at once

- Mapping a long list to promises starts every one at once. For network calls, keys, or files, limit how many run at a time: work through the list in fixed-size batches, as `revokeAll` does, or with a small pool of workers that each take the next item. A pool keeps the limit busy when some calls are slow.
- Prefer one call that handles many items, such as a bulk encrypt, to many calls that each handle one. [performance.md](performance.md) says why.
- Keep shared state that several async functions change in one place, and change it only between `await`s. Code between two `await`s runs without interruption. Any `await` lets other code change the state.
