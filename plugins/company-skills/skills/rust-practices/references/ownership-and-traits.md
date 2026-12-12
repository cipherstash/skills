# Ownership and traits

How to pass, borrow and slice values, and how to design traits. This reference targets edition 2024 with a minimum of Rust 1.89. Its examples are in the [examples workspace](../examples/Cargo.toml).

## Borrow what you only read

A function that only reads a value borrows it. Take the borrowed form of the type, which every owner can lend:

| Take | Not | Because |
| --- | --- | --- |
| `&str` | `&String` | a `&String` turns into a `&str` for free, and a literal is already one |
| `&[T]` | `&Vec<T>` | an array, a slice and a `Vec` all lend a `&[T]` |
| `&Path` | `&PathBuf` | a `&PathBuf` and a `&str` path both lend a `&Path` |

Take ownership only when the function keeps the value, such as storing it in a struct or sending it to another task. Then the caller decides whether to clone. A function that returns part of its input returns a borrow of it, so nothing is copied:

From [`ownership-and-traits/src/lib.rs`](../examples/ownership-and-traits/src/lib.rs):

```rust
/// Returns at most the first `max_chars` characters of `text`.
///
/// It borrows `text` and returns part of it, so nothing is copied, and a caller can pass a `&String` or a literal.
pub fn preview(text: &str, max_chars: usize) -> &str {
    match text.char_indices().nth(max_chars) {
        // `char_indices` gives the byte offset where a character starts, so this slice cannot split a character.
        Some((end, _)) => &text[..end],
        // `text` has `max_chars` characters or fewer.
        None => text,
    }
}
```

## Slicing a string never panics

`&text[..n]` panics when `text` is shorter than `n` bytes, or when byte `n` falls inside a character that takes several bytes, such as `é`. Never slice a string at a byte offset that came from a count or from input. Cut at a character with `char_indices`, as `preview` above does, or use `text.get(..n)`, which returns `None` instead of panicking. The same holds for `split_at`; use `split_at_checked`.

## Clone and copy

- Clone when the code needs a second owner, and say so with `.clone()`, never hidden in a helper. Do not clone to silence the borrow checker when a borrow would do.
- Put shared, read-only data behind `Arc<T>`, and clone the `Arc`, not the data.
- Derive `Copy` only for small values with no heap data, such as IDs over integers. Adding `Copy` later is fine, but removing it is a breaking change.
- Return `Cow<'_, str>` when a function usually returns its input as it is but sometimes needs to change it.

## Lifetimes

Leave lifetimes out when the elision rules give the right answer, and name them only when they do not. Name a lifetime for what it ties together, such as `'input`, when a function has more than one. Never use `'static` or `Box::leak` to make a borrow checker error go away.

## Traits

- Implement the standard traits, not methods of your own: `From` for a conversion that cannot fail and `TryFrom` for one that can (never `Into` directly), `Display` for text a user reads, `FromStr` for parsing, `Default`, and `IntoIterator` for collections (C-CONV-TRAITS).
- Accept `impl Trait` or a generic for a parameter the function calls. Use `dyn Trait` when the type changes at run time or when one collection holds several types.
- Keep traits small and focused on one capability. A trait with a dozen methods is hard to implement and to mock.
- Write `async fn` in a trait directly, as [async.md](async.md) says.

## Sealed traits

A trait that other crates use but must not implement is sealed: its supertrait is public but sits in a private module, so no other crate can name it. Then you can add a method to the trait without breaking anyone (C-SEALED). Say in the doc comment that the trait is sealed.

From [`ownership-and-traits/src/sealed.rs`](../examples/ownership-and-traits/src/sealed.rs):

```rust
/// A wire format the client can send a request in.
///
/// Only this crate implements it, so adding a method is not a breaking change.
pub trait Format: private::Sealed {
    /// Returns the format's media type.
    fn media_type(&self) -> &'static str;
}

/// The JSON wire format.
#[derive(Debug, Clone, Copy, Default)]
pub struct Json;

impl private::Sealed for Json {}

impl Format for Json {
    fn media_type(&self) -> &'static str {
        "application/json"
    }
}

mod private {
    /// A public trait in a private module: other crates cannot name it, so they cannot implement `Format`.
    pub trait Sealed {}
}
```

Unsealing a trait later is not a breaking change. Sealing one is, so decide before the first release.

## Iterators

Return `impl Iterator<Item = T>` from a function that yields values, rather than a `Vec` the caller may not need. Prefer iterator adapters, such as `map`, `filter` and `collect`, to an index loop: they cannot go out of bounds.

## What is not here

The nightly features `const_trait_impl` and `try` blocks are not used: these rules target stable Rust only.
