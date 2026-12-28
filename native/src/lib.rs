//! Stateless C ABI for the Blood package. The caller owns both buffers.
#![deny(unsafe_op_in_unsafe_fn)]

use std::{panic::catch_unwind, ptr, slice};

include!("handlers.rs");

const INVALID: i32 = -1;
const UNAVAILABLE: i32 = -2;

/// Verify the concatenation of metadata, document and trusted document.
/// Modes match the 0.4.0 portable bridge. Return a positive JSON length on
/// success, -1 for rejection, -2 on a bridge failure. Never retain a pointer.
///
/// # Safety
/// The two Blood slices must be valid and disjoint for this call. The first
/// must be readable and immutable and the second must be writable for the
/// supplied lengths. A non-null pointer alone cannot establish these facts.
// SAFETY: One versioned symbol, linked once by the ark30 package.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn ark30_blood_040(
    mode: u32,
    metadata_len: usize,
    document_len: usize,
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    capacity: usize,
) -> i32 {
    if input.is_null() || input_len == 0 || input_len > MAX_EVIDENCE + 2 * MAX_JSON {
        return INVALID;
    }
    if output.is_null() || capacity == 0 {
        return UNAVAILABLE;
    }
    catch_unwind(|| {
        // SAFETY: Bounded above, borrowed under the caller's slice contract.
        let bytes = unsafe { slice::from_raw_parts(input, input_len) };
        let Ok(value) = dispatch(mode, bytes, metadata_len, document_len) else {
            return INVALID;
        };
        let Ok(response) = serde_json::to_vec(&value) else {
            return UNAVAILABLE;
        };
        if response.len() > capacity || response.len() > i32::MAX as usize {
            return UNAVAILABLE;
        }
        // SAFETY: The complete response fits. The fresh Vec is disjoint from
        // the caller's output. No partial result is written on failure.
        unsafe { ptr::copy_nonoverlapping(response.as_ptr(), output, response.len()) };
        response.len() as i32
    })
    .unwrap_or(UNAVAILABLE)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn response_is_all_or_nothing() {
        let evidence = include_bytes!("../tests/sample/evidence.json");
        let receipt = include_bytes!("../tests/sample/receipt.json");
        let pin = include_str!("../tests/sample/pin.txt").trim();
        let meta = json!({
            "genesisPin": pin,
            "expected": {
                "tenant": "sandbox", "approver": "maintainer", "request": "req-814",
                "operation": "preview.queue", "schemaVersion": 1, "resource": "814",
                "revision": "1", "effect": "job-814", "profile": "classical",
                "fields": { "project": "docs", "artifact": "ab".repeat(32),
                            "environment": "preview", "requestedBy": "agent-7" }
            }
        })
        .to_string();
        let input = [meta.as_bytes(), evidence, receipt].concat();
        let run = |output: &mut [u8]| {
            // SAFETY: The independent input and output are live throughout this call.
            unsafe {
                ark30_blood_040(
                    4,
                    meta.len(),
                    evidence.len(),
                    input.as_ptr(),
                    input.len(),
                    output.as_mut_ptr(),
                    output.len(),
                )
            }
        };
        let mut out = [0; 4096];
        let count = usize::try_from(run(&mut out)).unwrap();
        let response: Value = serde_json::from_slice(&out[..count]).unwrap();
        assert_eq!(response["effect"], "job-814");
        assert_eq!(response["delivery"], "unknown");
        let mut short = vec![42; count - 1];
        assert_eq!(run(&mut short), UNAVAILABLE);
        assert!(short.iter().all(|&byte| byte == 42));
        assert_eq!(run(&mut out[..count]), count as i32);
    }

    #[test]
    fn rejects_bad_frames_without_writing() {
        let mut out = [42u8; 8];
        for (mode, meta, data) in [(0, 0, 0), (4, usize::MAX, 1), (1, 1, 2), (4, 1, 0)] {
            // SAFETY: Both slices are live, disjoint and have the given sizes.
            let status = unsafe {
                ark30_blood_040(
                    mode,
                    meta,
                    data,
                    b"{}".as_ptr(),
                    2,
                    out.as_mut_ptr(),
                    out.len(),
                )
            };
            assert_eq!(status, INVALID);
            assert_eq!(out, [42; 8]);
        }
    }
}
