//! Typed action encodings, wallet plans and read-only historical verification.
mod action;
// The reference also contains an internal constructor used only by its host.
#[allow(dead_code)]
mod evidence;

pub use crate::host::{Error, Result, UnixSeconds, signing::SigningPlan};
pub use action::{ActionSpec, Field, Kind, Review, Terms};
pub use evidence::{Evidence, MAX_EVIDENCE, Outcome, Receipt, Transition};

use crate::{Proof, checked};
use ark30_crypto::hash_parts;
use serde::Serialize;

include!("codec.rs");

impl Evidence {
    /// Parse a single bounded document and reject duplicate keys recursively.
    /// This does not authenticate the evidence. Call [Evidence::verify] with a
    /// separately trusted receipt and genesis pin before using the decoded data.
    pub fn decode_bytes(bytes: &[u8]) -> Result<Self> {
        checked::decode_bounded(bytes, MAX_EVIDENCE).map_err(|_| Error::Rejected)
    }
}
