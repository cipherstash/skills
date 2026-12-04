/** Revokes every key and returns the IDs whose revocation failed. */
export async function revokeAll(
  keyIds: readonly string[],
  revoke: (keyId: string) => Promise<void>,
): Promise<string[]> {
  // An async callback turns a synchronous throw into a rejection, so one bad
  // call does not stop the rest from starting.
  const results = await Promise.allSettled(
    keyIds.map(async (keyId) => revoke(keyId)),
  );
  return keyIds.filter((_, i) => results[i]?.status === "rejected");
}
