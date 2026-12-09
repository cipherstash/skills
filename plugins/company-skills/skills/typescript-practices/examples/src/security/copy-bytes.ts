/**
 * Encrypts a copy of `plaintext` with the native binding, so the caller can
 * change `plaintext` while the call runs.
 */
export function encrypt(
  plaintext: Uint8Array,
  native: (bytes: Uint8Array) => Promise<Uint8Array>,
): Promise<Uint8Array> {
  // new Uint8Array() copies into a new buffer that holds only these bytes.
  return native(new Uint8Array(plaintext));
}
