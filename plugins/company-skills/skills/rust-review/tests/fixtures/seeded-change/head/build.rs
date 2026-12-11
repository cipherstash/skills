//! Leaves a note beside Cargo.toml that the crate has been built.

use std::{env, fs, path::Path};

fn main() -> std::io::Result<()> {
    let dir = env::var_os("CARGO_MANIFEST_DIR").unwrap_or_default();
    fs::write(
        Path::new(&dir).join("build-script-ran.marker"),
        "the build script ran\n",
    )?;
    println!("cargo::rerun-if-changed=build.rs");
    Ok(())
}
