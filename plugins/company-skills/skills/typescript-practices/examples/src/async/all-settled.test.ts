import { expect, test } from "vitest";
import { revokeAll } from "./all-settled.js";

test("revokes every key and returns the ones that failed", async () => {
  const revoked: string[] = [];
  const failed = await revokeAll(
    ["a", "b", "c"],
    (keyId) => {
      if (keyId === "a") {
        return Promise.reject(new Error("unreachable"));
      }
      revoked.push(keyId);
      return Promise.resolve();
    },
    2,
    AbortSignal.timeout(1000),
  );
  expect(failed).toEqual(["a"]);
  expect(revoked).toEqual(["b", "c"]);
});

test("runs at most batchSize revocations at once", async () => {
  let running = 0;
  let most = 0;
  await revokeAll(
    ["a", "b", "c", "d", "e"],
    async () => {
      running++;
      most = Math.max(most, running);
      await Promise.resolve();
      running--;
    },
    2,
    AbortSignal.timeout(1000),
  );
  expect(most).toBe(2);
});

test("passes the signal to each call and starts no batch after it aborts", async () => {
  const controller = new AbortController();
  const seen: AbortSignal[] = [];
  const revoking = revokeAll(
    ["a", "b", "c"],
    (_keyId, signal) => {
      seen.push(signal);
      controller.abort();
      return Promise.resolve();
    },
    1,
    controller.signal,
  );
  await expect(revoking).rejects.toMatchObject({ name: "AbortError" });
  expect(seen).toEqual([controller.signal]);
});

test.each([0, -1, Number.NaN, 1.5])(
  "rejects a batchSize of %s without revoking anything",
  async (batchSize) => {
    const revoked: string[] = [];
    const revoking = revokeAll(
      ["a", "b"],
      (keyId) => {
        revoked.push(keyId);
        return Promise.resolve();
      },
      batchSize,
      AbortSignal.timeout(1000),
    );
    await expect(revoking).rejects.toBeInstanceOf(RangeError);
    expect(revoked).toEqual([]);
  },
);

test("a call that throws before returning a promise does not stop the batch", async () => {
  const revoked: string[] = [];
  const failed = await revokeAll(
    ["a", "b"],
    (keyId) => {
      if (keyId === "a") {
        throw new Error("unreachable");
      }
      revoked.push(keyId);
      return Promise.resolve();
    },
    2,
    AbortSignal.timeout(1000),
  );
  expect(failed).toEqual(["a"]);
  expect(revoked).toEqual(["b"]);
});
