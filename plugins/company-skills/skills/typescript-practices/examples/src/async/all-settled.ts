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
