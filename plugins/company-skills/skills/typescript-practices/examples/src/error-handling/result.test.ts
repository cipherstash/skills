import { expect, expectTypeOf, test } from "vitest";
import { parsePort } from "./result.js";

test("returns the port as data", () => {
  expect(parsePort("8080")).toEqual({ data: 8080 });
});

test("returns each expected failure as a failure", () => {
  expect(parsePort("http")).toEqual({
    failure: { type: "NotANumber", message: 'port "http" is not a number' },
  });
  expect(parsePort("70000")).toEqual({
    failure: { type: "OutOfRange", message: "port 70000 is not 1 to 65535" },
  });
});

test("rejects text that is not only digits", () => {
  for (const input of [
    "",
    " ",
    "0x50",
    "0x1F90",
    "1e3",
    " 80 ",
    "80.0",
    "-1",
  ]) {
    expect(parsePort(input)).toEqual({
      failure: {
        type: "NotANumber",
        message: `port "${input}" is not a number`,
      },
    });
  }
});

test("keeps outside text out of the message as it came", () => {
  expect(parsePort("80\nINFO forged").failure?.message).toBe(
    'port "80\\nINFO forged" is not a number',
  );
  expect(parsePort("99999999999999999999999").failure?.message).toBe(
    "port 99999999999999999999999 is not 1 to 65535",
  );
});

test("narrows on failure", () => {
  const result = parsePort("443");
  if (result.failure) {
    expect.unreachable(result.failure.message);
  }
  const port: number = result.data;
  expect(port).toBe(443);
});

test("types data as a number once failure is ruled out", () => {
  const result = parsePort("443");
  expectTypeOf(result.data).toEqualTypeOf<number | undefined>();
  if (!result.failure) {
    expectTypeOf(result.data).toEqualTypeOf<number>();
  }
});
