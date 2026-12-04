import { expect, test } from "vitest";
import { renderState } from "./exhaustive.js";

test("renders each state", () => {
  expect(renderState({ status: "loading" })).toBe("Loading…");
  expect(renderState({ status: "success", data: ["a", "b"] })).toBe("a, b");
  expect(renderState({ status: "error", error: new Error("boom") })).toBe(
    "boom",
  );
});

test("throws on a state the union does not list", () => {
  // Reflect.apply passes a value the union does not list, with no cast.
  expect(() => {
    Reflect.apply(renderState, undefined, [{ status: "stale" }]);
  }).toThrow(/^Unhandled state$/);
});
