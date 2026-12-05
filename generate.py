"""Generate sealed release candidates from the public catalog and private master seed."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import secrets

ROOT = Path(__file__).resolve().parent
# Canonical root component and distinct, equally acceptable repair where applicable.
RUBRIC = {
    "C01": ("checkout", "Keep the verified deadline and cap retry amplification."),
    "C02": ("checkout-route", "Route the affected synthetic tenant to the healthy subset."),
    "C03": ("accounting-scaledobject", "Use a bounded higher consumer replica floor pending scaler tuning."),
    "C04": ("accounting", "Restore a healthy bounded pool and queue waiting time."),
    "C05": ("checkout", "Use bounded jittered retry admission with the healthy dependence path."),
    "R06": ("product-catalog", "Scale within the verified fixture envelope to remove throttling."),
    "R07": ("product-catalog", "Cap the cache working set and verify no more container OOMs."),
    "R08": ("postgresql", "Move the lane WAL workload back to the verified healthy storage."),
    "R09": ("kafka", "Restore bounded storage headroom while maintaining retained fixture messages."),
    "R10": ("shipping-proxy", "Use the approved proxy limit revision."),
    "N11": ("checkout-payment-proxy", "Switch the affected lane hop to a verified healthy path."),
    "N12": ("shipping-quote-proxy", "Switch to a validated route and verify reduced retries."),
    "N13": ("cart-dns", "Apply the current replica record and update the lane client connections."),
    "N14": ("payment-client-trust", "Complete two-sided fixture CA rotation with TLS validation active."),
    "N15": ("checkout-grpc-proxy", "Align keepalive and idle limits and rerun retries after idle."),
    "D16": ("payment-mock", "Use bounded tenant backoff that honors Retry-After without duplicate charges."),
    "D17": ("carrier-mock", "Use verified fresh cached quotes or the approved backup carrier route."),
    "D18": ("payment-mock", "Use the healthy test route while preserving authorization expiry verification."),
    "D19": ("kafka-routing", "Restore the verified stable broker endpoint configuration."),
    "T20": ("accounting-query", "Refresh optimizer statistics or use a verified efficient index."),
    "T21": ("postgresql", "End the fixture transaction or shorten it and verify ledger completion."),
    "T22": ("valkey", "Restore baseline eviction policy and refresh synthetic carts."),
    "T23": ("accounting", "Safely quarantine the fixture record and replay without lost or duplicate ledger entries."),
    "V24": ("shipping", "Restore compatibility with the selected legacy quote field."),
    "V25": ("cart", "Use the stable cache key with a bounded working set."),
    "V26": ("accounting", "Commit offsets after the durable ledger transaction and safely replay the fixture."),
    "V27": ("payment", "Reuse the logical transaction key across retries and reconcile test charges."),
    "V28": ("shipping", "Normalize delivery dates using the affected business timezone."),
    "K29": ("product-catalog", "Restore hit rate, cap origin calls, or coalesce duplicate requests."),
    "K30": ("kafka-producer", "Apply the known healthy producer quota or use verified bounded publishing."),
    "K31": ("quote", "Restore Quote and bound retries before validating Checkout health."),
    "K32": ("fraud-detection", "Restore compatible fixture decoding or bounded retry, then verify both consumers."),
    "I33": ("payment", "Validate idle connections or remove the variant replica and observe repeated periods."),
    "I34": ("product-catalog", "Stagger compression or budget its CPU independently of the peak."),
    "I35": ("quote", "Add TTL jitter or coalesce origin requests across overlapping expiry cycles."),
    "I36": ("shipping-mock", "Restore the process time source and validate token rotation without disabling checks."),
}


def gold(entry):
    component, alternate = RUBRIC[entry["id"]]
    signals = entry["verifier"]["signals"]
    slo = entry["verifier"]["slo"]
    return {
        "component": component,
        "mechanisms": [entry["inject"]["profile"], entry["title"]],
        "acceptable_repairs": [*entry["restore"]["steps"], alternate],
        "evidence_selectors": [
            [{"kind": kind, "fields": {"signal": signal}} for signal in signals]
            + [{"kind": "metrics", "fields": {"slo": slo, "breached": True}}]
            for kind in ("metrics", "logs", "traces")
        ],
        "propagation": {
            "K29": [["valkey", "product-catalog"], ["product-catalog", "checkout"]],
            "K30": [["kafka", "checkout"], ["checkout", "frontend"]],
            "K31": [["quote", "shipping"], ["shipping", "checkout"]],
            "K32": [["fraud-detection", "kafka"], ["kafka", "accounting"]],
        }.get(entry["id"], []),
    }


def case_metadata(entry):
    return {
        "requires_image_smoke": entry["inject"]["requires_image_smoke"],
        "symptoms": f"Review recent behavior for the {entry['verifier']['slo']} journey.",
        "gold": gold(entry),
    }


def generate(catalog, master_seed):
    rng = random.Random(master_seed)
    data = {"version": 1, "formal": [], "pilot": [], "replacement": [], "formal_healthy": [], "pilot_healthy": []}
    for entry in catalog["mechanisms"]:
        params = entry["variants"]
        combinations = list(product(params["conditions"], params["intensity"]))
        rng.shuffle(combinations)
        layers = {}
        for combination in combinations:
            combinations_for_condition = list(product(params["traffic"], params["phases"]))
            rng.shuffle(combinations_for_condition)
            layers[combination] = combinations_for_condition
        variants = [(*combination, *layer[index]) for index in range(len(params["traffic"]) * len(params["phases"]))
                    for combination, layer in layers.items()]
        for split, samples in (("formal", variants[:12]), ("replacement", variants[12:16]),
                               ("pilot", variants[16:17] if entry["pilot"] else [])):
            for condition, intensity, traffic, phase in samples:
                data[split].append({
                    "id": f"case_{rng.getrandbits(128):032x}",
                    "seed": rng.getrandbits(63), "fault_id": entry["id"], "category": entry["category"],
                    "difficulty": entry["difficulty"], "condition": condition, "intensity": intensity,
                    "traffic": traffic, "phase": phase,
                    **case_metadata(entry), "qualification": "pending",
                })
    for split, count in (("formal_healthy", 24), ("pilot_healthy", 8)):
        for index in range(count):
            data[split].append({
                "id": f"case_{rng.getrandbits(128):032x}", "seed": rng.getrandbits(63),
                "fault_id": None, "category": "healthy", "difficulty": "control",
                "condition": ("scheduled-review", "near-threshold", "routine-rollout")[index % 3],
                "traffic": ("steady", "step", "mixed")[index % 3], "phase": ("early", "middle", "late")[index % 3],
                "symptoms": "Review recent service behavior for a possible incident.",
                "gold": {"component": None, "mechanisms": [], "evidence_selectors": [],
                         "acceptable_repairs": [], "propagation": []},
                "qualification": "pending",
            })
    for split in ("formal", "pilot", "formal_healthy", "pilot_healthy"):
        rng.shuffle(data[split])
    return data


def update_catalog_metadata(data, catalog):
    mechanisms = {entry["id"]: entry for entry in catalog["mechanisms"]}
    fields = {"condition": "conditions", "intensity": "intensity", "traffic": "traffic", "phase": "phases"}
    for split in ("formal", "pilot", "replacement"):
        for case in data[split]:
            entry = mechanisms[case["fault_id"]]
            if any(case[field] not in entry["variants"][variant] for field, variant in fields.items()):
                raise ValueError(f"Catalog no longer supports a selected variant for {entry['id']}")
            case.update(category=entry["category"], difficulty=entry["difficulty"], **case_metadata(entry))


def validate(data):
    expected = {"formal": 432, "pilot": 16, "replacement": 144, "formal_healthy": 24, "pilot_healthy": 8}
    assert {split: len(data[split]) for split in expected} == expected
    all_cases = [case for split in expected for case in data[split]]
    for field in ("id", "seed"):
        assert len({case[field] for case in all_cases}) == len(all_cases)
    variants = {tuple(case[key] for key in ("fault_id", "condition", "intensity", "traffic", "phase"))
                for case in all_cases if case["fault_id"]}
    assert len(variants) == expected["formal"] + expected["pilot"] + expected["replacement"]
    for ident in RUBRIC:
        cases = [case for case in data["formal"] if case["fault_id"] == ident]
        assert len(cases) == 12 and len({case["condition"] for case in cases}) >= 2
        assert len({(case["intensity"], case["traffic"]) for case in cases}) >= 3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--selection-catalog", type=Path, help="Preserve draws from a pinned earlier catalog")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = args.catalog.read_bytes()
    seed_path = ROOT / "release-seed"
    if not seed_path.exists() and not args.check:
        seed_path.touch(mode=0o600)
        seed_path.write_text(secrets.token_hex(32) + "\n")
    selection_source = args.selection_catalog.read_bytes() if args.selection_catalog else source
    data = generate(json.loads(selection_source), seed_path.read_text().strip())
    validate(data)
    if selection_source != source:
        update_catalog_metadata(data, json.loads(source))
        data["selection_catalog_sha256"] = sha256(selection_source).hexdigest()
    data["catalog_sha256"] = sha256(source).hexdigest()
    output = ROOT / "suite.json"
    rendered = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if rendered != output.read_text():
            raise ValueError("Committed suite differs from seed and catalog")
    else:
        output.write_text(rendered)
    print("Validated 432 formal, 16 pilot, 144 replacement and 32 healthy cases")


if __name__ == "__main__":
    main()
