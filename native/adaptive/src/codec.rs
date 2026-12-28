/// Fixed-size public fingerprint. Serialized in lowercase hexadecimal in artifacts.
pub type Digest = [u8; 64];

fn encode(value: &impl Serialize) -> Result<Vec<u8>> {
    serde_json::to_vec(value).map_err(|_| Error::Rejected)
}
fn hash(value: &impl Serialize) -> Result<Digest> {
    Ok(hash_parts(&[&encode(value)?]))
}
fn checked_proof(proof: &Proof) -> Result<()> {
    checked::proof(&encode(proof)?)
        .map(|_| ())
        .map_err(|_| Error::Rejected)
}
