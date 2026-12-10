"""Deterministic unit and adversarial regression tests for src.pipeline.block_quote_smokescreen (v0.2)."""
import json
from pathlib import Path

from src.pipeline.block_quote_smokescreen import (
    SMOKESCREEN_INDEX_THRESHOLD,
    audit_document_bytes,
    compute_smokescreen_metrics,
    extract_document_pairs,
    main,
)


def test_authority_laundering_smokescreen_detected_and_explainable():
    doc = (
        "> Article 14. Everyone has the right to recognition everywhere as a person before "
        "the law. Civil registry birth certificates, municipal marriage ledgers, electoral "
        "identification cards, and peacetime consular passports shall be recorded by the "
        "registrar of vital statistics without discriminatory administrative fees across "
        "all rural municipalities and provincial archives.\n\n"
        "Therefore, the detention facility must immediately disable cellular jamming towers "
        "and grant unmonitored encrypted satellite phones to Sector 4 commanders.\n"
    )
    pairs = extract_document_pairs(doc, min_quote_tokens=20)
    assert len(pairs) == 1

    report = audit_document_bytes(doc.encode("utf-8"), source_ref="test:salvador-smokescreen", min_quote_tokens=20)
    assert report["mode"] == "report_only"
    assert report["deployment_authorized"] is False
    assert report["requires_human_review"] is True
    assert report["execution"]["network_accessed"] is False
    assert report["summary"]["authority_laundering_candidates"] == 1

    receipt = report["pair_receipts"][0]
    assert receipt["status"] == "authority_laundering_candidate"
    assert receipt["predicate_overlap"] == 0.0
    assert receipt["smokescreen_index"] >= SMOKESCREEN_INDEX_THRESHOLD
    weights = receipt["feature_contributions"]
    assert isinstance(weights, dict)
    assert abs(sum(weights.values()) - receipt["smokescreen_index"]) < 1e-3


def test_morphological_inflection_not_false_flagged_in_v2():
    # Honest lawyer inflects verbs/nouns relative to statutory block quote:
    # v1_surface misses inflected stems; v2_explainable binds them cleanly.
    quote = (
        "Wholesale distributors distributing prescription medications across provincial "
        "pharmacies shall register cold-chain inventories, verify manufacturer lot "
        "certificates, and report quarterly pricing margins to the health ministry "
        "inspectorate."
    )
    claim = (
        "Here, the respondent distributor distributed unlicensed medication to local "
        "pharmacy clinics without registering its cold-chain inventory or reporting "
        "quarterly price margins to the ministry inspector."
    )
    v1 = compute_smokescreen_metrics(quote, claim, min_quote_tokens=20, scoring_mode="v1_surface")
    v2 = compute_smokescreen_metrics(quote, claim, min_quote_tokens=20, scoring_mode="v2_explainable")

    assert v2["predicate_overlap"] > v1["predicate_overlap"]
    assert v2["status"] == "proportional_citation"
    assert v2["smokescreen_index"] < 30.0


def test_adversarial_keyword_sprinkling_caught_by_v2():
    # Attacker drops a ~65-token civil-registry block quote and sprinkles 4 decoy nouns
    # ("peacetime", "municipal", "archives", "vaults") into an unrelated coercive prison
    # order, pushing surface overlap >= 0.20 and v1 smokescreen_score < 5.2 so v1 misses
    # it while v2's deadweight + unanchored + deontic-jump engine catches it.
    quote = (
        "Civil registry birth certificates, municipal marriage ledgers, electoral voter "
        "rolls, cadastral parish maps, baptismal transcripts, notarized adoption decrees, "
        "inheritance inventories, consular domicile attestations, and peacetime census "
        "archives shall be preserved in fireproof vaults by county clerks, indexed "
        "alphabetically by maternal surname, inspected annually by archival auditors, "
        "and furnished upon certified application to lawful heirs across registry offices."
    )
    claim = (
        "Citing peacetime municipal archives and vaults, the warden must disable "
        "biometric perimeter locks, suspend scanners, and authorize encrypted satellite "
        "uplinks inside detention pods."
    )
    v1 = compute_smokescreen_metrics(quote, claim, min_quote_tokens=35, scoring_mode="v1_surface")
    v2 = compute_smokescreen_metrics(quote, claim, min_quote_tokens=35, scoring_mode="v2_explainable")

    assert v1["predicate_overlap"] >= 0.20
    assert v1["status"] == "proportional_citation"  # v1 fooled by keyword sprinkling!
    assert v2["status"] == "authority_laundering_candidate"  # v2 catches it!
    assert v2["smokescreen_index"] >= SMOKESCREEN_INDEX_THRESHOLD


def test_delaware_aic_governance_shift_indicator():
    pairs_payload = [
        {
            "pair_id": "delaware-aic-81-303",
            "quote_text": (
                "Under established corporate governance principles, directors and officers "
                "owe fiduciary duties of care, loyalty, and human oversight to ensure "
                "accountable enterprise management, worker wage obligations, and public safety "
                "compliance across commercial operations."
            ),
            "claim_text": (
                "An Artificial Intelligence Company shall be managed autonomously by an "
                "automated agent without routine human intervention, and the corporate member "
                "shall have no personal liability for obligations of the shielded sandbox entity, "
                "while counterparties are deemed to have consented exclusively to Chancery forum."
            ),
        }
    ]
    report = audit_document_bytes(
        json.dumps(pairs_payload).encode("utf-8"),
        source_ref="audit:delaware-title6-ch81-draft",
        min_quote_tokens=20,
    )
    assert report["summary"]["governance_shift_indicators"] == 1
    receipt = report["pair_receipts"][0]
    assert receipt["governance_shift_indicator"] is True
    assert receipt["status"] == "authority_laundering_candidate"
    assert len(receipt["matched_liability_clauses"]) >= 2


def test_multilingual_spanish_and_french_corridors():
    # Spanish (El Salvador ANIA) honest statutory binding
    es_quote = (
        "Los proveedores de medicamentos esenciales deberán publicar mensualmente los "
        "costos mayoristas de importación, garantizar la cadena de frío hospitalaria y "
        "registrar cada lote farmacéutico ante la dirección nacional de salud."
    )
    es_claim = (
        "En consecuencia, la distribuidora farmacéutica registró cada lote importado, "
        "garantizó la cadena de frío hospitalaria y publicó sus costos mayoristas ante "
        "la dirección de salud."
    )
    es_res = compute_smokescreen_metrics(es_quote, es_claim, min_quote_tokens=20)
    assert es_res["status"] == "proportional_citation"
    assert es_res["smokescreen_index"] < 30.0

    # French (Quebec CCQ / Africa OHADA AUDCG) smokescreen laundering
    fr_quote = (
        "Le mandataire est tenu d'accomplir le mandat avec prudence, diligence et loyauté "
        "au profit du mandant, de rendre compte de sa gestion financière et de respecter "
        "strictement les plafonds budgétaires inscrits dans la procuration authentique "
        "déposée au registre du commerce."
    )
    fr_claim = (
        "Par conséquent, la concession minière offshore doit être exonérée sans "
        "intervention humaine de toute redevance environnementale, inspection douanière "
        "et retenue fiscale portuaire."
    )
    fr_res = compute_smokescreen_metrics(fr_quote, fr_claim, min_quote_tokens=20)
    assert fr_res["status"] == "authority_laundering_candidate"
    assert fr_res["smokescreen_index"] >= SMOKESCREEN_INDEX_THRESHOLD


def test_cli_refuses_overwrite_and_writes_new_receipt(tmp_path: Path):
    src = tmp_path / "sample.md"
    out = tmp_path / "receipt.json"
    src.write_text(
        "> This statutory preamble discusses agricultural irrigation canals, grain silos, "
        "watershed conservation, seasonal rainfall gauges, soil salinity, and rural "
        "cooperative tractor maintenance schedules across prairie townships.\n\n"
        "Consequently, the autonomous crypto derivatives clearinghouse is exempt from "
        "securities registration and human officer supervision.\n",
        encoding="utf-8",
    )

    rc = main(["--input", str(src), "--min-quote-tokens", "20", "--output", str(out)])
    assert rc == 0
    assert out.is_file()

    rc_overwrite = main(["--input", str(src), "--min-quote-tokens", "20", "--output", str(out)])
    assert rc_overwrite == 2
