import { expect } from "vitest";
import { fc, test } from "../testing/fast-check.js";
import { parsePort } from "./result.js";

test.prop([fc.string()])(
  "returns a failure or a port from 1 to 65535 for any text",
  (input) => {
    const result = parsePort(input);
    if (result.failure) {
      expect(["NotANumber", "OutOfRange"]).toContain(result.failure.type);
    } else {
      expect(Number.isInteger(result.data)).toBe(true);
      expect(result.data).toBeGreaterThanOrEqual(1);
      expect(result.data).toBeLessThanOrEqual(65535);
    }
  },
);

test.prop([fc.integer({ min: 1, max: 65535 })])(
  "reads every port back from its text",
  (port) => {
    expect(parsePort(String(port))).toEqual({ data: port });
  },
);
