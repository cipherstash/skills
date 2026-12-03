import { createHash, timingSafeEqual } from "node:crypto";

/** Compares two tokens in constant time. */
// Hash both sides first, so timingSafeEqual always gets two 32-byte inputs.
// It throws on inputs of different lengths.
export function tokensMatch(given: string, expected: string): boolean {
  const a = createHash("sha256").update(given).digest();
  const b = createHash("sha256").update(expected).digest();
  return timingSafeEqual(a, b);
}
