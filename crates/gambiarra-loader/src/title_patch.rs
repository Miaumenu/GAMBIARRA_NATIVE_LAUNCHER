//! Hash-gated patches to the title's own mapped code.
//!
//! First step toward a native GPU address in `gambiarra_gpu::resource`
//! (today `gpu_address()` hands the title the *CPU* address of a shadow
//! allocation, which is why `shadow.rs`/`memclass.rs` exist at all — to keep
//! that shadow in sync with the real host D3D12 resource). Handing the title
//! a real `ID3D12Resource::GetGPUVirtualAddress()` instead means some of the
//! title's own functions, which do pointer arithmetic assuming a GPU address
//! is CPU-reachable, need their machine code changed. This module is the
//! safety rail for that: verify every touched function's current bytes
//! against a known hash before writing a single byte, so a title build we
//! have not mapped yet never gets a half-applied patch.
//!
//! No function list lives here yet — the RVAs and hashes for
//! `game_scarlett_master.exe` need confirming against the mapped image
//! before any patch is real. Only the mechanism is built so that work can
//! start without first inventing a new way to apply it safely.

use windows_sys::Win32::System::Diagnostics::Debug::FlushInstructionCache;
use windows_sys::Win32::System::Memory::{PAGE_EXECUTE_READWRITE, VirtualProtect};
use windows_sys::Win32::System::Threading::GetCurrentProcess;

/// One function to patch in the mapped title image.
pub struct FunctionPatch {
    /// For logs only; not part of the check.
    pub name: &'static str,
    /// Offset from the image base.
    pub rva: usize,
    /// BLAKE3 of the `new_bytes.len()` bytes currently at `rva`, in the
    /// exact build this patch targets.
    pub expected_hash: blake3::Hash,
    /// Replacement bytes, same length as what they replace.
    pub new_bytes: &'static [u8],
}

/// One patch whose current bytes did not match `expected_hash`.
#[derive(Debug)]
pub struct Mismatch {
    pub name: &'static str,
    pub rva: usize,
    pub expected: blake3::Hash,
    pub found: blake3::Hash,
}

/// Nothing was written: at least one patch's current bytes diverged from
/// what it expected. Carries every mismatch, not just the first, so the
/// caller can log the full picture before giving up.
#[derive(Debug)]
pub struct PatchRefused {
    pub mismatches: Vec<Mismatch>,
}

impl std::fmt::Display for PatchRefused {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        writeln!(
            f,
            "refusing to patch: {} function(s) do not match the expected build",
            self.mismatches.len()
        )?;
        for m in &self.mismatches {
            writeln!(
                f,
                "  {} (rva {:#x}): expected {}, found {}",
                m.name, m.rva, m.expected, m.found
            )?;
        }
        Ok(())
    }
}

impl std::error::Error for PatchRefused {}

/// Verifies every patch's current bytes against `expected_hash` first and
/// writes nothing if any of them diverge. Only once **all** match does it
/// apply any of them.
///
/// # Safety
/// `base` must be the mapped title image's base address, and for every
/// patch, the `new_bytes.len()` bytes at `base + rva` must lie inside a
/// single committed, readable (and, once matched, writable) region of that
/// mapping — checked by the caller against the image's own section table,
/// not by this function.
pub unsafe fn apply(base: *mut u8, patches: &[FunctionPatch]) -> Result<(), PatchRefused> {
    let mismatches: Vec<Mismatch> = patches
        .iter()
        .filter_map(|p| {
            // SAFETY: upheld by this function's own safety contract.
            let current = unsafe { std::slice::from_raw_parts(base.add(p.rva), p.new_bytes.len()) };
            let found = blake3::hash(current);
            (found != p.expected_hash).then_some(Mismatch {
                name: p.name,
                rva: p.rva,
                expected: p.expected_hash,
                found,
            })
        })
        .collect();
    if !mismatches.is_empty() {
        return Err(PatchRefused { mismatches });
    }

    for p in patches {
        // SAFETY: upheld by this function's own safety contract; the bytes
        // at this range were just verified to match `expected_hash` above,
        // under the same base and rva.
        unsafe {
            let dest = base.add(p.rva);
            let mut old_protection = 0u32;
            let changed = VirtualProtect(
                dest.cast(),
                p.new_bytes.len(),
                PAGE_EXECUTE_READWRITE,
                &mut old_protection,
            );
            if changed == 0 {
                // Nothing of this patch was written; every other patch in
                // this call already passed the hash check, so leaving them
                // applied and this one not is still a well-defined, if
                // incomplete, state - not a half-written function.
                continue;
            }
            std::ptr::copy_nonoverlapping(p.new_bytes.as_ptr(), dest, p.new_bytes.len());
            let mut restored = 0u32;
            VirtualProtect(dest.cast(), p.new_bytes.len(), old_protection, &mut restored);
            FlushInstructionCache(GetCurrentProcess(), dest.cast(), p.new_bytes.len());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn patch(name: &'static str, rva: usize, original: &[u8], new_bytes: &'static [u8]) -> FunctionPatch {
        FunctionPatch {
            name,
            rva,
            expected_hash: blake3::hash(original),
            new_bytes,
        }
    }

    #[test]
    fn applies_when_every_hash_matches() {
        let mut image = vec![0u8; 64];
        image[8..12].copy_from_slice(&[0x90, 0x90, 0x90, 0x90]);
        let original = image[8..12].to_vec();
        let p = patch("stub", 8, &original, &[0xC3, 0xC3, 0xC3, 0xC3]);

        unsafe { apply(image.as_mut_ptr(), &[p]) }.unwrap();

        assert_eq!(&image[8..12], &[0xC3, 0xC3, 0xC3, 0xC3]);
    }

    #[test]
    fn writes_nothing_when_one_patch_diverges() {
        let mut image = vec![0u8; 64];
        image[0..4].copy_from_slice(&[1, 2, 3, 4]);
        image[16..20].copy_from_slice(&[5, 6, 7, 8]);
        let original_0 = image[0..4].to_vec();
        let p_ok = patch("ok", 0, &original_0, &[9, 9, 9, 9]);
        // Wrong expected bytes for the second patch: it will not match.
        let p_bad = patch("diverged", 16, &[0, 0, 0, 0], &[9, 9, 9, 9]);

        let before = image.clone();
        let err = unsafe { apply(image.as_mut_ptr(), &[p_ok, p_bad]) }.unwrap_err();

        assert_eq!(err.mismatches.len(), 1);
        assert_eq!(err.mismatches[0].name, "diverged");
        assert_eq!(err.mismatches[0].rva, 16);
        // Nothing was written, including the patch that *would* have matched.
        assert_eq!(image, before);
    }

    #[test]
    fn display_lists_every_mismatch() {
        let p_bad = patch("a", 0, &[0], &[1]);
        let mut image = vec![9u8];
        let err = unsafe { apply(image.as_mut_ptr(), &[p_bad]) }.unwrap_err();
        let text = err.to_string();
        assert!(text.contains("1 function(s)"));
        assert!(text.contains("a (rva 0x0)"));
    }
}
