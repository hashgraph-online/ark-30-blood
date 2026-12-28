use ark30_adaptive::{
    Checkpoint, Classical, Profile,
    app::{ActionSpec, Evidence, MAX_EVIDENCE, Receipt, Review, Terms, UnixSeconds},
    checked::{self, MAX_JSON},
};
use serde::{Deserialize, de::DeserializeOwned};
use serde_json::{Value, json};
use std::collections::BTreeMap;

const REJECTED: &str = "Rejected";
type Result<T> = std::result::Result<T, &'static str>;
type Pin = [u8; 64];

fn decode<T: DeserializeOwned>(raw: &[u8]) -> Result<T> {
    checked::decode(raw).map_err(|_| REJECTED)
}

fn decimal(s: &str) -> Result<u64> {
    let number = s.parse::<u64>().map_err(|_| REJECTED)?;
    if s != number.to_string() {
        return Err(REJECTED);
    }
    Ok(number)
}

fn checkpoint(raw: &[u8], pin: Pin) -> Result<Checkpoint> {
    let cp: Checkpoint = decode(raw)?;
    checked::validate(&cp).map_err(|_| REJECTED)?;
    if cp.anchor().fingerprint().map_err(|_| REJECTED)? != pin {
        return Err(REJECTED);
    }
    Ok(cp)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Expected {
    tenant: String,
    approver: String,
    request: String,
    operation: String,
    schema_version: u32,
    resource: String,
    revision: String,
    effect: String,
    profile: Profile,
    fields: BTreeMap<String, String>,
    spec: Option<ActionSpec>,
}

impl Expected {
    fn resolve(&self) -> Result<(ActionSpec, Terms)> {
        let spec = match (&self.spec, self.operation.as_str()) {
            (Some(s), _) => s.clone(),
            (None, "preview.queue") => ActionSpec::preview(),
            (None, "invoice.approve") => ActionSpec::invoice(),
            _ => return Err(REJECTED),
        };
        let terms = Terms {
            operation: self.operation.clone(),
            schema_version: self.schema_version,
            resource: self.resource.clone(),
            revision: decimal(&self.revision)?,
            effect: self.effect.clone(),
            profile: self.profile,
            fields: self.fields.clone(),
        };
        // Validate the trusted schema and the complete field set independently.
        spec.payload(&self.tenant, &terms, &self.request)
            .map_err(|_| REJECTED)?;
        Ok((spec, terms))
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ProofRequest {
    #[serde(with = "hex::serde")]
    pin: Pin,
    operation: String,
    #[serde(with = "hex::serde")]
    payload: Vec<u8>,
    profile: Profile,
    now: String,
}

fn proof(meta: &[u8], raw: &[u8], state: &[u8]) -> Result<Value> {
    let req: ProofRequest = decode(meta)?;
    let cp = checkpoint(state, req.pin)?;
    let proof = checked::proof(raw).map_err(|_| REJECTED)?;
    let next = cp
        .verify_as(
            &proof,
            &req.operation,
            &req.payload,
            req.profile,
            decimal(&req.now)?,
        )
        .map_err(|_| REJECTED)?;
    let candidate = serde_json::to_string(&next).map_err(|_| REJECTED)?;
    if candidate.len() > MAX_JSON {
        return Err(REJECTED);
    }
    Ok(
        json!({"kind":"proof","committed":false,"profile":req.profile,
        "nextSequence":next.sequence().to_string(),"candidateCheckpoint":candidate}),
    )
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct ReceiptRequest {
    #[serde(with = "hex::serde")]
    genesis_pin: Pin,
    expected: Expected,
}

fn receipt(meta: &[u8], raw: &[u8], trusted: &[u8]) -> Result<Value> {
    let req: ReceiptRequest = decode(meta)?;
    let record: Receipt = decode(trusted)?;
    let e = req.expected;
    let (spec, terms) = e.resolve()?;
    if record.tenant != e.tenant || record.approver != e.approver || record.request != e.request {
        return Err(REJECTED);
    }
    let evidence = Evidence::decode_bytes(raw).map_err(|_| REJECTED)?;
    if evidence.spec != spec || evidence.terms != terms {
        return Err(REJECTED);
    }
    let verified = evidence
        .verify(&record, req.genesis_pin)
        .map_err(|_| REJECTED)?;
    let config = &evidence.predecessor.anchor().config;
    Ok(
        json!({"kind":"historical","delivery":"unknown","operation":verified.operation,
        "effect":verified.effect, "tenant":record.tenant,"approver":record.approver,
        "request":record.request,"resource":verified.resource,"revision":e.revision,
        "profile":verified.profile,"fields":verified.fields,"schemaVersion":verified.schema_version,
        "schemaDigest":hex::encode(record.schema),"identity":config.identity,"domain":config.domain,
        "network":config.network,"sequence":record.sequence.to_string(),"policy":record.policy.to_string(),
        "acceptedAt":record.accepted_at.to_string()}),
    )
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Attachment {
    algorithm: Classical,
    #[serde(with = "hex::serde")]
    signature: Vec<u8>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WalletRequest {
    #[serde(with = "hex::serde")]
    pin: Pin,
    now: String,
    expected: Expected,
    signatures: Vec<Attachment>,
}

fn wallet(meta: &[u8], raw: &[u8], state: &[u8], finish: bool) -> Result<Value> {
    let req: WalletRequest = decode(meta)?;
    let cp = checkpoint(state, req.pin)?;
    let review: Review = decode(raw)?;
    let e = req.expected;
    let (spec, terms) = e.resolve()?;
    if review.tenant != e.tenant
        || review.approver != e.approver
        || review.request != e.request
        || req.signatures.len() > 2
    {
        return Err(REJECTED);
    }
    let encoded = serde_json::to_vec(&review.proof).map_err(|_| REJECTED)?;
    checked::proof(&encoded).map_err(|_| REJECTED)?;
    let now = UnixSeconds(decimal(&req.now)?);
    let mut plan = review.plan(&cp, &spec, &terms, now).map_err(|_| REJECTED)?;
    for slot in req.signatures {
        plan.attach(slot.algorithm, &slot.signature, now)
            .map_err(|_| REJECTED)?;
    }
    if finish {
        let signed = plan.complete(now).map_err(|_| REJECTED)?;
        let data = serde_json::to_string(signed.proof()).map_err(|_| REJECTED)?;
        checked::proof(data.as_bytes()).map_err(|_| REJECTED)?;
        return Ok(json!({"proof":data}));
    }
    let slots: Vec<_> = plan
        .slots()
        .iter()
        .map(|s| {
            json!({
                "algorithm":s.algorithm,"keyId":hex::encode(s.key_id),"attached":s.attached
            })
        })
        .collect();
    let config = &cp.anchor().config;
    Ok(json!({
        "message":hex::encode(plan.message()),
        "display":{"tenant":e.tenant,"approver":e.approver,"request":e.request,
        "operation":terms.operation,"resource":terms.resource,"effect":terms.effect,
        "revision":e.revision,"profile":terms.profile,"fields":terms.fields,
        "schemaVersion":spec.schema_version,"schemaDigest":hex::encode(spec.digest().map_err(|_| REJECTED)?),
        "definition":spec,"identity":config.identity,"domain":config.domain,"network":config.network,
        "pin":hex::encode(req.pin),"policy":config.version.to_string(),"sequence":cp.sequence().to_string(),
        "expiresAt":plan.expiry().0.to_string(),"issuedAt":review.proof.issued_at.to_string(),
        "messageDigest":hex::encode(plan.digest()),"slots":slots}
    }))
}

fn dispatch(mode: u32, input: &[u8], meta_len: usize, data_len: usize) -> Result<Value> {
    if meta_len > MAX_JSON || data_len > if mode == 4 { MAX_EVIDENCE } else { MAX_JSON } {
        return Err(REJECTED);
    }
    let (meta, rest) = input.split_at_checked(meta_len).ok_or(REJECTED)?;
    let (data, other) = rest.split_at_checked(data_len).ok_or(REJECTED)?;
    if other.len() > MAX_JSON {
        return Err(REJECTED);
    }
    match mode {
        1 => proof(meta, data, other),
        2 | 3 => wallet(meta, data, other, mode == 3),
        4 => receipt(meta, data, other),
        _ => Err(REJECTED),
    }
}
