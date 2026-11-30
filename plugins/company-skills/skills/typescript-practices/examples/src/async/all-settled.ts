/**
 * Revokes every key, `batchSize` at a time, and returns the IDs whose
 * revocation failed. Each call gets `signal`, and no batch starts after it
 * aborts.
 */
export async function revokeAll(
  keyIds: readonly string[],
  revoke: (keyId: string, signal: AbortSignal) => Promise<void>,
  batchSize: number,
  signal: AbortSignal,
): Promise<string[]> {
  const failed: string[] = [];
  for (let start = 0; start < keyIds.length; start += batchSize) {
    signal.throwIfAborted();
    const batch = keyIds.slice(start, start + batchSize);
    const results = await Promise.allSettled(
      batch.map((keyId) => revoke(keyId, signal)),
    );
    failed.push(...batch.filter((_, i) => results[i]?.status === "rejected"));
  }
  return failed;
}
