#!/usr/bin/env python3
"""Compare already completed, full-budget deterministic frontend runs, read-only.

Checks the published mapping bytes and receipts, actual solver settings, source
and topology identities, target capacities, timing guidance and search controls.
Supply independently executed runs. Copies of a run cannot establish repeatability.
This comparison does not authenticate logs or establish identical installations.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


BLOCK = 1024 * 1024
STATUS_FIELDS = (
    "source_sha256", "native_inventory_sha256", "topology_source_sha256", "topology_sha256",
    "frontend_sha256", "engine_manifest_sha256", "fpga_count", "iterations_requested",
    "starts_per_iteration", "refine_passes", "preferred_native_balance",
    "effective_solver_epsilon", "effective_logical_balance", "hard_native_clb_lut_caps",
    "timing_guidance", "quality_guard_policy", "selection_policy_version",
)
VERSION_LINE = "Partitioner backend verified: Mt-KaHyPar v1.6.2"
BANNER = re.compile(r"^\s*(Preset|Objective|seed|Number of Threads):\s*(\S+)\s*$")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()


def equal_bytes(first, other):
    with first.open("rb") as left, other.open("rb") as right:
        while True:
            block = left.read(BLOCK)
            if block != right.read(BLOCK):
                return False
            if not block:
                return True


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def solver_starts(path):
    """One block per invocation, delimited by the Java launcher's version check."""
    current = None
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            if line.startswith("Partitioner backend verified:"):
                if line.strip() != VERSION_LINE:
                    raise ValueError(f"{path}: unexpected solver version: {line.strip()}")
                if current is not None:
                    yield current
                current = {}
                continue
            match = BANNER.match(line)
            if match:
                name, value = match.groups()
                if current is None or name in current:
                    raise ValueError(f"{path}: misplaced or repeated solver banner {name}")
                current[name] = value
    if current is not None:
        yield current


def source_settings(run, status):
    path = run / "source_pair_provenance.json"
    pair = status["source_pair_association"]
    if sha256(path) != status["source_pair_provenance_sha256"] or read_json(path) != pair:
        raise ValueError("source-pair provenance differs from its acceptance record")
    source, checkpoint = status["source_sha256"], status["checkpoint_sha256"]
    if (pair["checkpoint_sha256"] != checkpoint
            or pair["native_primitives_sha256"] != status["native_inventory_sha256"]):
        raise ValueError("source-pair checkpoint or inventory hash mismatch")
    if pair["mode"] == "supplied_manifest_legacy":
        receipt = run / "inputs" / "source_pair_receipt.json"
        if pair["input_edif_sha256"] != source or sha256(receipt) != pair["receipt_snapshot_sha256"]:
            raise ValueError("supplied EDIF/checkpoint pair differs from its recorded receipt")
        return {"mode": pair["mode"], "checkpoint": checkpoint}

    if pair["mode"] != "automatic_native_export" or pair["source_input_sha256"] != source:
        raise ValueError("unexpected source preparation mode or original input hash")
    meta = read_json(run / "source" / "metadata.json")
    if (meta["status"] != "PASS" or meta["ready"] is not True or meta["source_sha256"] != source
            or meta["checkpoint_sha256"] != checkpoint or meta["edif_sha256"] != pair["input_edif_sha256"]
            or meta["native_primitives_sha256"] != status["native_inventory_sha256"]):
        raise ValueError("native preparation metadata does not match the source-pair receipt")
    identity = {k: meta[k] for k in ("part", "declared_edif_part", "requested_part", "top",
                                     "vivado_version", "helper_sha256", "exporter_sha256", "transformations")}
    if Path(status["source_input"]).suffix.lower() == ".dcp":
        if source != checkpoint:
            raise ValueError("DCP input hash differs from the checkpoint hash")
        identity.update(mode="input DCP", checkpoint=checkpoint)
    else:
        if (pair["input_edif_sha256"] != source
                or sha256(run / "source" / "source.dcp") != checkpoint):
            raise ValueError("original EDIF or generated source.dcp differs from its receipt")
        identity.update(mode="imported EDIF")
    return identity


def timing_sample(run, status):
    if status["timing_guidance"] != "sampled_source_STA":
        return None
    path = run / "inputs" / "timing_paths.tsv"
    if sha256(path) != status["timing_paths_sha256"]:
        raise ValueError("timing_paths.tsv differs from the recorded input")
    # Vivado recreates one member of an automatically prepared EDIF/DCP pair.
    # Check both binding lines against this run, then compare everything else.
    digest = hashlib.sha256()
    expected = {"input_sha256": status["source_pair_association"]["input_edif_sha256"],
                "checkpoint_sha256": status["checkpoint_sha256"]}
    found = {}
    with path.open("rb") as stream:
        for line in stream:
            match = re.fullmatch(rb"#(input_sha256|checkpoint_sha256)=([a-fA-F0-9]{64})", line.strip())
            if match:
                key, value = (field.decode("ascii") for field in match.groups())
                if key in found:
                    raise ValueError(f"duplicate timing file binding {key}")
                found[key] = value.lower()
            else:
                digest.update(line)
    if found != expected:
        raise ValueError("timing sample is not bound to both source-pair identities")
    return digest.hexdigest()


def inspect(run):
    state = read_json(run / "STATUS.json")
    if (state["status"] not in ("PASS", "CAP_VALIDATED_WITH_LIMITATIONS")
            or state["native_cap_check"] != "PASS" or state["mapping_contract"]["status"] != "PASS"):
        raise ValueError("requires a completed frontend run with native cap and mapping checks")
    if state["fpga_count"] < 2 or state["native_backend_invoked"] is not True:
        raise ValueError("requires a multi-FPGA run that invoked the external solver")
    if state["partition_preset_requested"] != "deterministic" or state["backend_version"] != "1.6.2":
        raise ValueError("requires the deterministic Mt-KaHyPar v1.6.2 preset")

    rounds = state["iterations_requested"]
    starts = state["starts_per_iteration"]
    if (min(rounds, starts) < 1 or state["iterations_attempted"] != rounds
            or state["iterations_effective"] != rounds
            or [c["iteration"] for c in state["candidates"]] != list(range(rounds))):
        raise ValueError("missing candidate history or an incomplete requested iteration budget")
    mapping_hash = sha256(run / "mapping.txt")
    selected = state["selected_iteration"]
    if not 0 <= selected < rounds:
        raise ValueError("invalid selected iteration")
    if any(mapping_hash != value for value in (state["accepted_mapping_sha256"],
            state["mapping_contract"]["mapping_sha256"], state["candidates"][selected]["mapping_sha256"])):
        raise ValueError("mapping.txt bytes disagree with a published acceptance hash")

    settings = {field: state[field] for field in STATUS_FIELDS}
    for field, value in settings.items():
        if field.endswith("_sha256") and not re.fullmatch("[a-f0-9]{64}", value):
            raise ValueError(f"invalid hash in {field}")
    if sha256(run / "system.graph") != state["topology_sha256"]:
        raise ValueError("system.graph differs from the recorded topology")
    settings["source_preparation"] = source_settings(run, state)
    settings["target_devices"] = state["target_capacity"]["devices"]
    settings["timing_sample"] = timing_sample(run, state)
    snapshots = {name.replace("\\", "/"): value for name, value in state["input_snapshot_sha256"].items()}
    for name in ("inputs/weight_model.txt", "inputs/logical_resource_capacities.txt"):
        settings[name] = snapshots.get(name)
        if (run / name).exists() or name in snapshots:
            if sha256(run / name) != settings[name]:
                raise ValueError(f"{name} differs from the recorded input")

    provenance = run / "run_provenance.json"
    if sha256(provenance) != state["selected_report_sha256"]["run_provenance.json"]:
        raise ValueError("run_provenance.json differs from the selected report hash")
    args = read_json(provenance)["args"]
    settings["leaf_lut_limit"] = args[2]
    for flag in ("--seed", "--threads", "--cut_budget", "--snake_weight", "--timing_weight",
                 "--extra_delay_ns", "--capture_cohorts"):
        settings[flag] = args[args.index(flag) + 1] if flag in args else None
    settings["--verbose_mapping"] = "--verbose_mapping" in args
    threads = int(settings["--threads"])
    first_seed = int(settings["--seed"]) - selected * starts
    settings["--seed"] = first_seed
    if threads < 1:
        raise ValueError("invalid recorded thread count")
    for index in range(rounds):
        path = run / f"candidate_{index:02d}" / "partition.log"
        count = 0
        for banner in solver_starts(path):
            seed = first_seed + index * starts + count
            expected = {"Preset": "deterministic", "Objective": "steiner_tree",
                        "seed": str(seed), "Number of Threads": str(threads)}
            if banner != expected:
                raise ValueError(f"{path}: expected {expected}, found {banner}")
            count += 1
        if count != starts:
            raise ValueError(f"{path}: verified {count} starts, expected {starts}")
    return settings, mapping_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", metavar="RUN", nargs="+", type=Path)
    runs = [p.resolve() for p in parser.parse_args().runs]
    if len(runs) < 2 or len(set(runs)) != len(runs):
        parser.error("provide at least two distinct run directories, each used once")
    for index, run in enumerate(runs):
        try:
            settings, fingerprint = inspect(run)
            if index == 0:
                reference = settings
            else:
                changed = [k for k in reference if reference[k] != settings[k]]
                if changed:
                    raise ValueError("settings or inputs differ: " + ", ".join(changed))
                if not equal_bytes(runs[0] / "mapping.txt", run / "mapping.txt"):
                    raise ValueError("published mapping bytes differ from the first run")
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            print(f"FAIL {run}: {error}", file=sys.stderr)
            return 1
        print(f"{run}: {fingerprint}")
    print(f"PASS: {len(runs)} byte-identical mapping.txt files; "
          f"{reference['iterations_requested']} rounds x {reference['starts_per_iteration']} "
          f"deterministic starts per run, initial seed {reference['--seed']}, "
          f"{reference['--threads']} solver thread(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
