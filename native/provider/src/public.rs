use sha3::{Digest, Sha3_512};
use std::fmt;

/// Explicit provisional algorithm registry.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum AlgorithmId {
    /// FIPS 204 ML-DSA-65.
    MlDsa65,
    /// FIPS 204 ML-DSA-87.
    MlDsa87,
    /// FIPS 205 SLH-DSA-SHAKE-192s.
    SlhDsaShake192s,
    /// FIPS 205 SLH-DSA-SHAKE-256s.
    SlhDsaShake256s,
    /// FIPS 205 SLH-DSA-SHA2-192s, new v2 identifier.
    SlhDsaSha2192s,
    /// FIPS 205 SLH-DSA-SHA2-256s, new v2 identifier.
    SlhDsaSha2256s,
}
impl AlgorithmId {
    /// Explicit stable wire ID; never an enum ordinal.
    pub const fn wire_id(self) -> u16 {
        match self {
            Self::MlDsa65 => 0x0101,
            Self::MlDsa87 => 0x0102,
            Self::SlhDsaShake192s => 0x0201,
            Self::SlhDsaShake256s => 0x0202,
            Self::SlhDsaSha2192s => 0x0203,
            Self::SlhDsaSha2256s => 0x0204,
        }
    }
    /// Fail closed on unknown mandatory IDs.
    pub fn from_wire(id: u64) -> Result<Self, Error> {
        match id {
            0x0101 => Ok(Self::MlDsa65),
            0x0102 => Ok(Self::MlDsa87),
            0x0201 => Ok(Self::SlhDsaShake192s),
            0x0202 => Ok(Self::SlhDsaShake256s),
            0x0203 => Ok(Self::SlhDsaSha2192s),
            0x0204 => Ok(Self::SlhDsaSha2256s),
            _ => Err(Error::UnsupportedAlgorithm),
        }
    }
    /// Required public key bytes.
    pub const fn public_key_len(self) -> usize {
        match self {
            Self::MlDsa65 => 1952,
            Self::MlDsa87 => 2592,
            Self::SlhDsaShake192s | Self::SlhDsaSha2192s => 48,
            Self::SlhDsaShake256s | Self::SlhDsaSha2256s => 64,
        }
    }
    /// Required signature bytes.
    pub const fn signature_len(self) -> usize {
        match self {
            Self::MlDsa65 => 3309,
            Self::MlDsa87 => 4627,
            Self::SlhDsaShake192s | Self::SlhDsaSha2192s => 16224,
            Self::SlhDsaShake256s | Self::SlhDsaSha2256s => 29792,
        }
    }
}

/// Public errors never contain key, message or signature bytes.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum Error {
    /// OS entropy unavailable.
    Entropy,
    /// Unsupported algorithm ID.
    UnsupportedAlgorithm,
    /// Wrong primitive key/signature length.
    InvalidLength,
    /// Signature verification failed.
    InvalidSignature,
    /// Key handle unavailable, retired or owned by another provider.
    KeyUnavailable,
    /// Provider lock poisoned.
    ProviderUnavailable,
    /// Key resource or message size limit exceeded.
    Limit,
}
impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Entropy => "OS entropy unavailable",
            Self::UnsupportedAlgorithm => "unsupported cryptographic algorithm",
            Self::InvalidLength => "invalid cryptographic input length",
            Self::InvalidSignature => "invalid signature",
            Self::KeyUnavailable => "key unavailable",
            Self::ProviderUnavailable => "cryptographic provider unavailable",
            Self::Limit => "cryptographic resource limit exceeded",
        })
    }
}
impl std::error::Error for Error {}


/// Stateless verification boundary used by the synchronous protocol engine.
pub trait SignatureVerifier: Send + Sync {
    /// Strictly verify a pure (not prehashed) signature with empty FIPS context.
    fn verify(
        &self,
        algorithm: AlgorithmId,
        public_key: &[u8],
        message: &[u8],
        signature: &[u8],
    ) -> Result<(), Error>;
}


/// SHA3-512 over an ordered sequence of byte slices.
pub fn hash_parts(parts: &[&[u8]]) -> [u8; 64] {
    let mut hash = Sha3_512::new();
    for part in parts {
        hash.update(part);
    }
    hash.finalize().into()
}


const MAX_MESSAGE: usize = 256 * 1024;

impl SignatureVerifier for RustCryptoProvider {
    fn verify(
        &self,
        algorithm: AlgorithmId,
        public_key: &[u8],
        message: &[u8],
        signature: &[u8],
    ) -> Result<(), Error> {
        if message.len() > MAX_MESSAGE {
            return Err(Error::Limit);
        }
        if public_key.len() != algorithm.public_key_len()
            || signature.len() != algorithm.signature_len()
        {
            return Err(Error::InvalidLength);
        }
        match algorithm {
            AlgorithmId::MlDsa65 => {
                let key = ml_dsa::VerifyingKey::<ml_dsa::MlDsa65>::new_from_slice(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = ml_dsa::Signature::<ml_dsa::MlDsa65>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                key.verify(message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
            AlgorithmId::MlDsa87 => {
                let key = ml_dsa::VerifyingKey::<ml_dsa::MlDsa87>::new_from_slice(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = ml_dsa::Signature::<ml_dsa::MlDsa87>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                key.verify(message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
            AlgorithmId::SlhDsaShake192s => {
                let key = slh_dsa::VerifyingKey::<slh_dsa::Shake192s>::try_from(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = slh_dsa::Signature::<slh_dsa::Shake192s>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                slh_dsa::signature::Verifier::verify(&key, message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
            AlgorithmId::SlhDsaSha2192s => {
                let key = slh_dsa::VerifyingKey::<slh_dsa::Sha2_192s>::try_from(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = slh_dsa::Signature::<slh_dsa::Sha2_192s>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                slh_dsa::signature::Verifier::verify(&key, message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
            AlgorithmId::SlhDsaShake256s => {
                let key = slh_dsa::VerifyingKey::<slh_dsa::Shake256s>::try_from(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = slh_dsa::Signature::<slh_dsa::Shake256s>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                slh_dsa::signature::Verifier::verify(&key, message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
            AlgorithmId::SlhDsaSha2256s => {
                let key = slh_dsa::VerifyingKey::<slh_dsa::Sha2_256s>::try_from(public_key)
                    .map_err(|_| Error::InvalidLength)?;
                let signature = slh_dsa::Signature::<slh_dsa::Sha2_256s>::try_from(signature)
                    .map_err(|_| Error::InvalidSignature)?;
                slh_dsa::signature::Verifier::verify(&key, message, &signature)
                    .map_err(|_| Error::InvalidSignature)
            }
        }
    }
}
