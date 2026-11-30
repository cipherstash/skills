import { z } from "zod";
import type { Result } from "../error-handling/result.js";

/** A request for a key. */
export type KeyRequest = { keyId: string; context: string };

const keyRequestSchema: z.ZodType<KeyRequest> = z.object({
  keyId: z.string().min(1),
  context: z.string(),
});

/** A request body that is not a `KeyRequest`. */
export type InvalidRequest = { type: "InvalidRequest"; message: string };

/**
 * Parses a request body into a `KeyRequest`. Returns a failure that does not
 * repeat the body, and never throws.
 */
export function parseKeyRequest(
  body: string,
): Result<KeyRequest, InvalidRequest> {
  let json: unknown;
  try {
    json = JSON.parse(body);
  } catch {
    json = undefined;
  }
  const parsed = keyRequestSchema.safeParse(json);
  if (!parsed.success) {
    return {
      failure: { type: "InvalidRequest", message: "body is not a KeyRequest" },
    };
  }
  return { data: parsed.data };
}
