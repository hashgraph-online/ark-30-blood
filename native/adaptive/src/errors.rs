/// Machine-actionable outcomes. No provider or secret material is included.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[non_exhaustive]
pub enum Error {
    /// Malformed, unauthorized or invalid signature.
    Rejected,
    /// The validity interval has ended.
    Expired,
    /// An enrolled account signature is missing.
    AwaitingSignature,
    /// The checkpoint or a concurrent writer advanced.
    StaleCheckpoint,
    /// Existing request, invoice or effect has different terms.
    Conflict,
    /// Work is permanently closed by an accounting decision.
    Cancelled,
    /// Pending approvals require a profile or signer the successor removes.
    UpgradeBlocked,
    /// A different live preparation is awaiting resolution.
    Busy,
    /// Cannot assert durability. Reopen and look up the original ID.
    CommitUncertain,
    /// Operator has paused new decisions.
    Suspended,
    /// Restore disagrees with the independent record.
    RecoveryRequired,
    /// A configured capacity limit would be exceeded.
    Capacity,
    /// Backend operation failed before acceptance.
    Storage,
}
impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for Error {}

/// Host result with a stable error category.
pub type Result<T> = std::result::Result<T, Error>;

/// Unix seconds for Adaptive/1. Values supplied by the host's trusted clock.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct UnixSeconds(pub u64);
