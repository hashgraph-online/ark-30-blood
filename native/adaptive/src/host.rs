//! Public wallet interfaces and encoding shared with the 0.3 authority.
pub use crate::checked;
/// Public signing slots. Plan construction also verifies all issuer signatures.
pub mod signing {
    include!("signing.rs");
}
mod terms;
pub use terms::Invoice;
pub(crate) use terms::label;

include!("errors.rs");
