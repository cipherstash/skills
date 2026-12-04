import { expect, test } from "vitest";
import { poll } from "./cancel.js";

test("resolves once the check passes", async () => {
  let calls = 0;
  await poll(
    () => Promise.resolve(++calls === 3),
    1,
    AbortSignal.timeout(1000),
  );
  expect(calls).toBe(3);
});

test("stops waiting when the signal aborts", async () => {
  const controller = new AbortController();
  const polling = poll(() => Promise.resolve(false), 60_000, controller.signal);
  controller.abort();
  await expect(polling).rejects.toMatchObject({ name: "AbortError" });
});

test("never calls the check once the signal has aborted", async () => {
  let calls = 0;
  const polling = poll(
    () => Promise.resolve(++calls > 0),
    1,
    AbortSignal.abort(),
  );
  await expect(polling).rejects.toMatchObject({ name: "AbortError" });
  expect(calls).toBe(0);
});

test("passes the signal to the check", async () => {
  const signal = AbortSignal.timeout(1000);
  let seen: AbortSignal | undefined;
  await poll(
    (s) => {
      seen = s;
      return Promise.resolve(true);
    },
    1,
    signal,
  );
  expect(seen).toBe(signal);
});

test("rejects when the signal aborts while a passing check is pending", async () => {
  const controller = new AbortController();
  const polling = poll(
    () => {
      controller.abort();
      return Promise.resolve(true);
    },
    1,
    controller.signal,
  );
  await expect(polling).rejects.toMatchObject({ name: "AbortError" });
});
