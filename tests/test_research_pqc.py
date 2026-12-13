
import pytest

from src.research.pqc import (
    NIST_PQC_STANDARDS,
    assess_quantum_risk,
)


def test_nist_standards_are_available():
    assert NIST_PQC_STANDARDS["ML-KEM"]["standard"] == "FIPS 203"
    assert NIST_PQC_STANDARDS["ML-DSA"]["standard"] == "FIPS 204"
    assert NIST_PQC_STANDARDS["SLH-DSA"]["standard"] == "FIPS 205"


def test_vulnerable_signature_is_detected():
    result = assess_quantum_risk(
        network="Bitcoin",
        signature_algorithm="secp256k1",
    )

    assert result["signature_classification"] == "quantum_vulnerable"
    assert result["risk_score"] > 0


def test_post_quantum_signature_is_recognized():
    result = assess_quantum_risk(
        network="Test Network",
        signature_algorithm="ML-DSA",
    )

    assert result["signature_classification"] == "post_quantum"


def test_unknown_evidence_does_not_mean_safe():
    result = assess_quantum_risk(network="Unknown Network")

    assert result["risk_score"] > 0
    assert result["signature_classification"] == "unknown"
    assert result["evidence_confidence"] == 0


def test_completed_migration_reduces_migration_risk():
    completed = assess_quantum_risk(
        network="Network A",
        migration_status="completed",
    )
    pending = assess_quantum_risk(
        network="Network A",
        migration_status="not_started",
    )

    assert (
        completed["components"]["migration_readiness"]["score"]
        <
        pending["components"]["migration_readiness"]["score"]
    )


def test_exposed_public_key_increases_risk():
    exposed = assess_quantum_risk(
        network="Network A",
        public_key_exposed=True,
    )
    not_exposed = assess_quantum_risk(
        network="Network A",
        public_key_exposed=False,
    )

    assert exposed["risk_score"] > not_exposed["risk_score"]


def test_risk_score_is_within_valid_range():
    result = assess_quantum_risk(
        network="Bitcoin",
        signature_algorithm="ECDSA",
        public_key_exposed=True,
        migration_status="not_started",
        crypto_inventory_complete=False,
    )

    assert 0 <= result["risk_score"] <= 100
    assert result["risk_level"] in {
        "low",
        "moderate",
        "high",
        "critical",
    }


def test_invalid_network_and_migration_status():
    with pytest.raises(ValueError):
        assess_quantum_risk(network=" ")

    with pytest.raises(ValueError):
        assess_quantum_risk(
            network="Bitcoin",
            migration_status="invalid",
        )
