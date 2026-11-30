/** A value of type `T` in `data`, or an expected failure of type `E` in `failure`. */
export type Result<T, E> =
  | { data: T; failure?: never }
  | { data?: never; failure: E };

/** Why `parsePort` could not read a port. */
export type PortFailure = {
  type: "NotANumber" | "OutOfRange";
  message: string;
};

/**
 * Reads a port number from text. Returns an expected failure in the result, and never throws.
 */
export function parsePort(input: string): Result<number, PortFailure> {
  // Number() also accepts "", " 80 ", "0x50", and "1e3", so check the text first.
  if (!/^[0-9]+$/.test(input)) {
    return {
      failure: {
        type: "NotANumber",
        message: `port ${JSON.stringify(input)} is not a number`,
      },
    };
  }
  const port = Number(input);
  if (port < 1 || port > 65535) {
    return {
      failure: {
        type: "OutOfRange",
        message: `port ${input} is not 1 to 65535`,
      },
    };
  }
  return { data: port };
}
