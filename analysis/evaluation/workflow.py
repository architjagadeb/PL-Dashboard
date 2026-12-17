"""Phase 5.4 real-data workflow: one function per stage, each behind explicit approval at the command line.

Workspace layout (default data/analysis/evaluation/dataset-N/, git-ignored, BR-11):
  frozen/       FROZEN.json + inputs             (freeze)
  screening/    round-NN.csv/.json, decisions.csv (screening_form, screening_record)
  selection/    refs.json, selection.csv, replacements.csv, refs.lock (select)
  nominations/  template.csv, roster-*.csv, nominations.csv, nominations.lock (nomination_form, nominations_lock)
  packet/       packet.csv, PACKET.json          (packet)
  ratings/      ratings.csv, ratings.lock        (ratings_lock)
  results/      aggregate and per-reference tables + manifest (analyse)

Every stage, before doing anything:
  1. refuses a workspace that git could commit (inside the repository and not ignored);
  2. reads the frozen inputs through their hash lock and checks dataset version, season and pool level
     against the configuration (frozen.read_checked);
  3. checks the configuration is the one recorded at the freeze (no silent change of seed, K, sets…);
  4. verifies every earlier lock in the chain (selection → nominations → packet → ratings).
Nothing is ever overwritten: every stage refuses if its output already exists.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

from analysis.eda.report import write as write_outputs
from analysis.evaluation import analysis, forms, locks, queries
from analysis.evaluation import frozen as F

CONFIG_RECORD = "CONFIG.json"
CONFIG_LOCK = "CONFIG.lock"


class WorkflowError(Exception):
    """A stage was run out of order, or its prerequisites do not verify."""


# --- guards --------------------------------------------------------------------------------------

def ensure_private(path: Path) -> None:
    """Refuse a path git could commit: inside a repository it must be git-ignored."""
    path = Path(path).resolve()
    probe = path
    while not probe.exists():
        probe = probe.parent
    top = subprocess.run(["git", "-C", str(probe), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        return                                    # not inside any repository: nothing can commit it
    ignored = subprocess.run(["git", "-C", top.stdout.strip(), "check-ignore", "-q", str(path / "probe")])
    if ignored.returncode != 0:
        raise WorkflowError(f"{path} is inside the repository and not git-ignored: review material "
                            "must never be committable (BR-11)")


def _config_digest(config) -> str:
    return hashlib.sha256(json.dumps(config.as_dict(), sort_keys=True).encode()).hexdigest()


def _now() -> str:
    return dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _fresh(directory: Path, *names: str) -> None:
    for n in names:
        if (directory / n).exists():
            raise WorkflowError(f"{directory / n} already exists: stages never overwrite their output")


def context(workspace: Path, config):
    """The checks every stage after the freeze starts with. Returns (frozen inputs, chain record)."""
    ensure_private(workspace)
    fz = F.read_checked(workspace / "frozen", config)
    locks.verify(workspace / "frozen" / CONFIG_RECORD, workspace / "frozen" / CONFIG_LOCK)
    record = json.loads((workspace / "frozen" / CONFIG_RECORD).read_text(encoding="utf-8"))
    if record["config_digest"] != _config_digest(config):
        raise WorkflowError("the configuration differs from the one recorded at the freeze")
    if record["frozen_digest"] != F.digest(workspace / "frozen"):
        raise WorkflowError("the frozen inputs differ from the ones recorded at the freeze")
    return fz, {"frozen_digest": record["frozen_digest"], "config_digest": record["config_digest"]}


def _refs(workspace: Path) -> dict[str, tuple[int, bool]]:
    s = workspace / "selection"
    locks.verify(s / "refs.json", s / "refs.lock")
    return {ref: (int(q), bool(rep)) for ref, (q, rep) in json.loads((s / "refs.json").read_text())["refs"].items()}


# --- stages --------------------------------------------------------------------------------------

def freeze(database: Path, workspace: Path, config) -> dict:
    """Read the current dataset once (it must be config.dataset_version) into hashed frozen inputs.
    Creates player-identifiable files (names, clubs, internal keys)."""
    ensure_private(workspace)
    target = workspace / "frozen"
    fz = F.freeze_from_db(database, config)          # refuses unless the current dataset is the requested one
    F.write(fz, target)                              # refuses an existing or non-empty freeze directory
    record = {"frozen_digest": F.digest(target), "config_digest": _config_digest(config),
              "config": config.as_dict(), "dataset": fz.dataset, "frozen_at_utc": _now()}
    _write_json(target / CONFIG_RECORD, record)
    locks.lock(target / CONFIG_RECORD, target / CONFIG_LOCK, purpose="evaluation configuration")
    F.read_checked(target, config)
    return record


def lock_config(workspace: Path, config) -> dict:
    """Add the CONFIG.json lock to a freeze made before the lock existed. Changes nothing else: it
    refuses unless the record matches the freeze on disk and the configuration given here."""
    ensure_private(workspace)
    target = workspace / "frozen"
    F.read_checked(target, config)
    record = json.loads((target / CONFIG_RECORD).read_text(encoding="utf-8"))
    if record["frozen_digest"] != F.digest(target) or record["config_digest"] != _config_digest(config):
        raise WorkflowError("CONFIG.json does not match the frozen inputs and this configuration")
    if record["config"] != json.loads(json.dumps(config.as_dict())):    # compared as stored (JSON)
        raise WorkflowError("CONFIG.json's recorded configuration differs from its digest's configuration")
    return locks.lock(target / CONFIG_RECORD, target / CONFIG_LOCK, purpose="evaluation configuration")


def _decisions(workspace: Path) -> dict[int, bool]:
    path = workspace / "screening" / "decisions.csv"
    if not path.exists():
        return {}
    d = pd.read_csv(path)
    return {int(q): bool(a) for q, a in zip(d["player_id"], d["able_to_assess"])}


def screening_form(workspace: Path, config) -> Path | None:
    """Write the next screening round for the players the selection needs; None when screening is done.
    Exposes names (no model output)."""
    fz, chain = context(workspace, config)
    _, needed, _ = queries.resolve(queries.queues(fz, config), _decisions(workspace), config)
    if not needed:
        return None
    d = workspace / "screening"
    d.mkdir(parents=True, exist_ok=True)
    rounds = sorted(d.glob("round-*.json"))
    for r in rounds:
        if not (d / (r.stem + ".recorded")).exists():
            raise WorkflowError(f"{r.stem} has not been recorded yet")
    name = f"round-{len(rounds) + 1:02d}"
    _fresh(d, f"{name}.csv", f"{name}.json")
    forms.screening_form(fz, needed).to_csv(d / f"{name}.csv", index=False, lineterminator="\n")
    _write_json(d / f"{name}.json", {**chain, "needed": needed, "issued_at_utc": _now()})
    return d / f"{name}.csv"


def screening_record(workspace: Path, config, filled: Path) -> dict[int, bool]:
    """Validate a filled screening round and append its decisions (recorded decisions are final)."""
    fz, chain = context(workspace, config)
    d = workspace / "screening"
    pending = [r for r in sorted(d.glob("round-*.json")) if not (d / (r.stem + ".recorded")).exists()]
    if len(pending) != 1:
        raise WorkflowError("no screening round is waiting to be recorded")
    meta = json.loads(pending[0].read_text())
    if {k: meta[k] for k in chain} != chain:
        raise WorkflowError("this screening round was issued for different frozen inputs or configuration")
    ensure_private(Path(filled).resolve().parent)   # a filled form must not sit where git could commit it
    new = forms.parse_screening(forms.read_form(filled), fz, meta["needed"])
    if not new:
        raise WorkflowError("the filled round contains no decisions")
    old = _decisions(workspace)
    if set(old) & set(new):
        raise WorkflowError("a recorded screening decision cannot be changed")
    rows = pd.DataFrame([{"round": pending[0].stem, "player_id": q, "able_to_assess": a} for q, a in new.items()])
    path = d / "decisions.csv"
    rows.to_csv(path, mode="a", header=not path.exists(), index=False, lineterminator="\n")
    shutil.copyfile(filled, d / f"{pending[0].stem}.filled.csv")
    (d / f"{pending[0].stem}.recorded").write_text(_now() + "\n")
    return new


def select(workspace: Path, config) -> dict:
    """Finalise the 16 query players, the repeats and their references, then lock them."""
    fz, chain = context(workspace, config)
    selected, needed, log = queries.resolve(queries.queues(fz, config), _decisions(workspace), config)
    if needed:
        raise WorkflowError(f"screening is incomplete: {len(needed)} decision(s) still needed")
    d = workspace / "selection"
    d.mkdir(parents=True, exist_ok=True)
    _fresh(d, "refs.json", "refs.lock")
    refs = queries.refs(selected, queries.repeats(selected, config), config)
    selected.to_csv(d / "selection.csv", index=False, lineterminator="\n")
    log.to_csv(d / "replacements.csv", index=False, lineterminator="\n")
    _write_json(d / "refs.json", {**chain, "refs": {r: [q, rep] for r, (q, rep) in refs.items()}})
    return locks.lock(d / "refs.json", d / "refs.lock", purpose="query selection")


def nomination_form(workspace: Path, config) -> Path:
    """Write the nomination template and rosters. Exposes names (no model output)."""
    fz, chain = context(workspace, config)
    refs = _refs(workspace)
    d = workspace / "nominations"
    d.mkdir(parents=True, exist_ok=True)
    _fresh(d, "template.csv")
    for position in sorted({fz.people.set_index("player_id").at[q, "position"] for q, _ in refs.values()}):
        forms.roster(fz, position)[["roster_code", "name", "club"]].to_csv(
            d / f"roster-{position}.csv", index=False, lineterminator="\n")
    forms.nomination_template(fz, refs, config).to_csv(d / "template.csv", index=False, lineterminator="\n")
    return d / "template.csv"


def nominations_lock(workspace: Path, config, filled: Path) -> dict:
    """Validate the filled nominations, store them and lock them. No model output exists before this."""
    fz, chain = context(workspace, config)
    refs = _refs(workspace)
    d = workspace / "nominations"
    _fresh(d, "nominations.csv", "nominations.lock")
    if (workspace / "packet").exists():
        raise WorkflowError("a packet directory exists before the nominations lock")
    ensure_private(Path(filled).resolve().parent)   # a filled form must not sit where git could commit it
    forms.validate_nominations(forms.read_form(filled), fz, refs, config)
    shutil.copyfile(filled, d / "nominations.csv")
    return locks.lock(d / "nominations.csv", d / "nominations.lock", purpose="independent expert nominations")


def packet(workspace: Path, config) -> Path:
    """Issue the blinded rating packet. Exposes model-generated recommendations (blinded)."""
    fz, chain = context(workspace, config)
    refs = _refs(workspace)
    n = workspace / "nominations"
    chain = {**chain, "refs_lock": locks.verify(workspace / "selection" / "refs.json", workspace / "selection" / "refs.lock")["sha256"],
             "nominations_lock": locks.verify(n / "nominations.csv", n / "nominations.lock")["sha256"]}
    forms.issue_packet(workspace / "packet", fz, config, refs, n / "nominations.csv", n / "nominations.lock", chain)
    return workspace / "packet" / "packet.csv"


def ratings_lock(workspace: Path, config, filled: Path) -> dict:
    """Validate the completed ratings against the issued packet, store and lock them (before unblinding)."""
    context(workspace, config)
    p = workspace / "packet"
    if not (p / "PACKET.json").exists():
        raise WorkflowError("no packet has been issued")
    d = workspace / "ratings"
    d.mkdir(parents=True, exist_ok=True)
    _fresh(d, "ratings.csv", "ratings.lock")
    ensure_private(Path(filled).resolve().parent)   # a filled form must not sit where git could commit it
    forms.validate_ratings(forms.read_form(filled), forms.read_form(p / "packet.csv"))
    shutil.copyfile(filled, d / "ratings.csv")
    return locks.lock(d / "ratings.csv", d / "ratings.lock", purpose="blinded ratings")


def analyse(workspace: Path, config) -> dict:
    """Unblind (rebuild must match the issued packet) and run the pre-registered analysis. Outputs use
    opaque references only, but they are per-query results of a real review: they stay git-ignored."""
    fz, chain = context(workspace, config)
    refs = _refs(workspace)
    record = json.loads((workspace / "packet" / "PACKET.json").read_text())
    if {k: record["chain"].get(k) for k in chain} != chain:
        raise WorkflowError("the packet was issued for different frozen inputs or configuration")
    n, r = workspace / "nominations", workspace / "ratings"
    _fresh(workspace, "results")
    keyed, all_lists, rated = analysis.unblind(workspace / "packet", fz, config, refs,
                                               (n / "nominations.csv", n / "nominations.lock"),
                                               (r / "ratings.csv", r / "ratings.lock"))
    noms, fam = forms.validate_nominations(forms.read_form(n / "nominations.csv"), fz, refs, config)
    outputs = analysis.run(keyed, rated, all_lists, noms, fam, fz, config)
    return write_outputs(outputs, workspace / "results", dataset=fz.dataset, requested_version=config.dataset_version,
                         config=config.as_dict(), tasks=["analysis"], started_at=_now(),
                         analysis="Phase 5.4 AC-122 review analysis (pre-registered working design)")
