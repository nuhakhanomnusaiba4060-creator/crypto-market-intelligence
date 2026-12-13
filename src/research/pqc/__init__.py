
"""Post-quantum cryptography and quantum exposure assessment.

This module provides a transparent, evidence-driven assessment.
It does not claim that a blockchain is quantum-safe without evidence.
"""

from __future__ import annotations

from typing import Any


NIST_PQC_STANDARDS = {
    "ML-KEM": {
        "standard": "FIPS 203",
        "purpose": "Post-quantum key encapsulation",
    },
    "ML-DSA": {
        "standard": "FIPS 204",
        "purpose": "Post-quantum digital signatures",
    },
    "SLH-DSA": {
        "standard": "FIPS 205",
        "purpose": "Stateless hash-based digital signatures",
    },
}

QUANTUM_VULNERABLE_ALGORITHMS = {
    "ecdsa",
    "secp256k1",
    "ed25519",
    "ed448",
    "schnorr",
    "rsa",
    "dsa",
}

POST_QUANTUM_ALGORITHMS = {
    "ml-dsa",
    "slh-dsa",
    "falcon",
    "mldsa",
}

MIGRATION_RISK = {
    "completed": 0.0,
    "in_progress": 10.0,
    "planning": 18.0,
    "not_started": 25.0,
    "unknown": 15.0,
}


def _normalize_algorithm(value: str | None) -> str | None:
    """Normalize a cryptographic algorithm name."""

    if not value or not isinstance(value, str):
        return None

    return value.strip().lower().replace("_", "-")


def _classify_signature(
    algorithm: str | None,
) -> tuple[float, str, str]:
    """Return risk score, classification and explanation."""

    normalized = _normalize_algorithm(algorithm)

    if normalized is None:
        return (
            15.0,
            "unknown",
            "Signature algorithm has not been verified.",
        )

    if normalized in POST_QUANTUM_ALGORITHMS:
        return (
            0.0,
            "post_quantum",
            "Algorithm belongs to a recognized post-quantum family.",
        )

    if normalized in QUANTUM_VULNERABLE_ALGORITHMS:
        return (
            30.0,
            "quantum_vulnerable",
            "Algorithm relies on cryptography vulnerable to "
            "sufficiently capable quantum computers.",
        )

    return (
        15.0,
        "unverified",
        "Algorithm is not classified by this assessment engine.",
    )


def _risk_level(score: float) -> str:
    """Convert a numeric risk score into a risk level."""

    if score >= 75:
        return "critical"

    if score >= 55:
        return "high"

    if score >= 30:
        return "moderate"

    return "low"


def assess_quantum_risk(
    network: str,
    signature_algorithm: str | None = None,
    public_key_exposed: bool | None = None,
    migration_status: str = "unknown",
    crypto_inventory_complete: bool | None = None,
) -> dict[str, Any]:
    """Assess a blockchain network's quantum-related exposure.

    Inputs must come from verified research or documented evidence.

    Args:
        network: Blockchain or network name.
        signature_algorithm: Verified signature algorithm.
        public_key_exposed: Whether relevant public keys are exposed.
        migration_status: completed, in_progress, planning,
            not_started or unknown.
        crypto_inventory_complete: Whether a complete cryptographic
            inventory has been verified.

    Returns:
        A structured assessment with score, risk level,
        evidence confidence and recommendations.
    """

    if not isinstance(network, str) or not network.strip():
        raise ValueError("network must be a non-empty string")

    valid_migration_statuses = set(MIGRATION_RISK)

    if migration_status not in valid_migration_statuses:
        raise ValueError(
            f"migration_status must be one of "
            f"{sorted(valid_migration_statuses)}"
        )

    signature_score, signature_class, signature_note = (
        _classify_signature(signature_algorithm)
    )

    if public_key_exposed is True:
        exposure_score = 25.0
        exposure_note = "Relevant public-key exposure is reported."
    elif public_key_exposed is False:
        exposure_score = 0.0
        exposure_note = "Relevant public-key exposure was not identified."
    else:
        exposure_score = 12.5
        exposure_note = "Public-key exposure status is unknown."

    migration_score = MIGRATION_RISK[migration_status]

    if crypto_inventory_complete is True:
        inventory_score = 0.0
        inventory_note = "Cryptographic inventory is reported complete."
    elif crypto_inventory_complete is False:
        inventory_score = 10.0
        inventory_note = "Cryptographic inventory is incomplete."
    else:
        inventory_score = 5.0
        inventory_note = "Cryptographic inventory status is unknown."

    components = {
        "signature_vulnerability": {
            "score": signature_score,
            "maximum": 30,
            "classification": signature_class,
            "details": signature_note,
        },
        "public_key_exposure": {
            "score": exposure_score,
            "maximum": 25,
            "details": exposure_note,
        },
        "migration_readiness": {
            "score": migration_score,
            "maximum": 25,
            "status": migration_status,
        },
        "cryptographic_inventory": {
            "score": inventory_score,
            "maximum": 10,
            "details": inventory_note,
        },
        "quantum_threat_uncertainty": {
            "score": 5.0,
            "maximum": 10,
            "details": (
                "Future quantum capability remains uncertain. "
                "This is a long-term threat assessment, not a claim "
                "that current quantum computers can break blockchain "
                "cryptography."
            ),
        },
    }

    total_score = round(
        sum(item["score"] for item in components.values()),
        2,
    )

    total_score = min(100.0, max(0.0, total_score))

    known_evidence = sum(
        (
            signature_algorithm is not None,
            public_key_exposed is not None,
            migration_status != "unknown",
            crypto_inventory_complete is not None,
        )
    )

    evidence_confidence = round((known_evidence / 4) * 100, 2)

    recommendations = []

    if signature_class == "quantum_vulnerable":
        recommendations.append(
            "Document the vulnerable signature scheme and "
            "evaluate a post-quantum migration strategy."
        )

    if public_key_exposed is not False:
        recommendations.append(
            "Investigate public-key exposure and address reuse "
            "across relevant network transactions."
        )

    if migration_status != "completed":
        recommendations.append(
            "Publish a measurable post-quantum migration roadmap."
        )

    if crypto_inventory_complete is not True:
        recommendations.append(
            "Complete an inventory of cryptographic algorithms, "
            "wallets, signatures and key-management systems."
        )

    if not recommendations:
        recommendations.append(
            "Continue monitoring cryptographic standards and "
            "verify migration implementation independently."
        )

    return {
        "network": network.strip(),
        "assessment": "quantum_exposure",
        "risk_score": total_score,
        "risk_level": _risk_level(total_score),
        "evidence_confidence": evidence_confidence,
        "signature_algorithm": signature_algorithm,
        "signature_classification": signature_class,
        "migration_status": migration_status,
        "components": components,
        "recommendations": recommendations,
        "nist_pqc_standards": NIST_PQC_STANDARDS,
        "limitations": [
            "This is a research assessment, not a security audit.",
            "Unknown evidence is not treated as proof of safety.",
            "A post-quantum algorithm does not automatically make "
            "an entire blockchain quantum-safe.",
            "Quantum risk does not mean that current quantum "
            "computers can break blockchain cryptography.",
        ],
    }
