// A brand makes two types with the same base type incompatible. The
// constructors below are the one place a value gets its brand.
type Brand<T, B extends string> = T & { readonly __brand: B };

/** A user's ID. Only `toUserId` makes one. */
export type UserId = Brand<string, "UserId">;

/** An order's ID. Only `toOrderId` makes one. */
export type OrderId = Brand<number, "OrderId">;

/** Brands a string that holds a user's ID. */
// The brand exists only in the type system, so a cast is the only way to add it.
export const toUserId = (id: string): UserId => id as UserId;

/** Brands a number that holds an order's ID. */
// The brand exists only in the type system, so a cast is the only way to add it.
export const toOrderId = (id: number): OrderId => id as OrderId;

/**
 * Gets a user's order. The brands stop a caller from passing the two IDs in
 * the wrong order.
 */
export function getOrder(_userId: UserId, _orderId: OrderId): void {}
