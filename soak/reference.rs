//! Optional generator for the public synthetic transition vector.
//! Build as an example of the original 0.3 application host with feature app.
//! Disposable credentials stay in memory. Only public verification data leaves.
use ark30_adaptive::{
    Classical, Config, Issuer, PROTOCOL, Profile, Rule, UPGRADE,
    app::{ActionSpec, Actor, DurableIssuer, Host, Memory, Outcome, Role, Terms, UnixSeconds},
    host::MemoryStore,
};
use ed25519_dalek::{Signer, SigningKey};
use std::{env, fs::File, io::Write};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let dest = env::args_os().nth(1).ok_or("expected new file path")?;
    let wallet = SigningKey::from_bytes(&ark30_crypto::random_array()?);
    let public = wallet.verifying_key().to_bytes().to_vec();
    let spec = ActionSpec::preview();
    let policy = |version, profile| Config {
        protocol: PROTOCOL.into(),
        domain: "preview.example".into(),
        network: "local".into(),
        identity: "transition-test".into(),
        version,
        classical_algorithm: Some(Classical::Ed25519),
        account_requirements: vec![],
        operation_accounts: Default::default(),
        max_age_seconds: 60,
        operations: vec![
            Rule {
                operation: spec.operation.clone(),
                profile,
                step_up: vec![],
            },
            Rule {
                operation: UPGRADE.into(),
                profile: Profile::Root,
                step_up: vec![],
            },
        ],
    };
    let (genesis, mut governance) = Issuer::enroll(policy(1, Profile::Classical), public.clone())?;
    let pin = genesis.fingerprint()?;
    let profile = Profile::HybridStandard;
    let (next, mut keys) = Issuer::enroll(policy(2, profile), public)?;
    // The online issuer must never contain governance keys.
    let _offline = keys.separate_root().ok_or("missing Root inventory")?;
    let next_pin = next.fingerprint()?;
    let mut issuer = DurableIssuer::create(MemoryStore::new(), &next, &keys, false, b"fixture")?;
    let actor = |principal: &str, role| Actor {
        tenant: "sandbox".into(),
        principal: principal.into(),
        role,
    };
    let governor = actor("governor", Role::Governor);
    let proposer = actor("agent-7", Role::Proposer);
    let approver = actor("maintainer", Role::Approver);
    let auditor = actor("auditor", Role::Auditor);
    let db = Memory::default();
    let host = Host::install(db.clone(), "sandbox", genesis, pin, vec![spec.clone()])?;
    let now = UnixSeconds(1_800_000_000);
    let before = host.checkpoint(&auditor)?;
    let (change, _) = before.prepare(UPGRADE, &next_pin, None, now.0, Some(&mut governance))?;
    assert_eq!(change.profile, Profile::Root);
    assert!(host.preflight(&proposer, &next, next_pin).is_err());
    let report = host.preflight(&governor, &next, next_pin)?;
    assert!(report.blockers.is_empty());
    host.upgrade(&governor, next, next_pin, &change, &report.position, || now)?;

    let terms = Terms {
        operation: spec.operation.clone(),
        schema_version: 1,
        resource: "814".into(),
        revision: 1,
        effect: "job-814".into(),
        profile,
        fields: [
            ("project".into(), "docs".into()),
            ("artifact".into(), "ab".repeat(32)),
            ("environment".into(), "preview".into()),
            ("requestedBy".into(), "agent-7".into()),
        ]
        .into(),
    };
    let active = host.checkpoint(&auditor)?;
    let effect = host.register(&proposer, terms.clone())?;
    let req = "req-814";
    let review = host.prepare_with_issuer(&approver, &effect, req, now, &mut issuer)?;
    let mut plan = review.plan(&active, &spec, &terms, now)?;
    let signature = wallet.sign(plan.message()).to_bytes();
    plan.attach(Classical::Ed25519, &signature, now)?;
    let proof = plan.complete(now)?.proof().clone();
    assert!(host.accept(&proposer, req, &proof, || now).is_err());
    let outcome = host.accept(&approver, req, &proof, || now)?;
    assert!(matches!(outcome, Outcome::Accepted(_)));
    let receipt = outcome.receipt();
    assert_eq!((receipt.sequence, receipt.policy), (2, 2));
    let position = host.position(&auditor)?;
    drop(host);
    let reopened = Host::open_at(db, "sandbox", pin, vec![spec], &position)?;
    let retry = reopened.accept(&approver, req, &proof, || now)?;
    assert_eq!(retry, Outcome::AlreadyAccepted(receipt.clone()));
    let evidence = reopened.evidence(&auditor, req)?;
    assert_eq!(evidence.transitions.len(), 1);
    assert_eq!(evidence.verify(receipt, pin)?, terms);
    let after = reopened.checkpoint(&auditor)?;
    assert_eq!(after.sequence(), 2);
    let data = serde_json::json!({
        "genesis": hex::encode(pin), "active": hex::encode(next_pin),
        "now": now.0, "before": before, "checkpoint": active, "after": serde_json::to_string(&after)?,
        "review": review, "message": hex::encode(plan.message()),
        "signature": hex::encode(signature), "proof": serde_json::to_string(&proof)?,
        "receipt": receipt, "evidence": evidence,
    });
    writeln!(File::create_new(dest)?, "{data}")?;
    Ok(())
}
