"""Reviewer-facing forms (CSV) and their validation.

What the reviewer sees (working design): name, club and position only. Never statistics, minutes,
ranks, distances, list labels or which configuration produced a candidate.

Order of use: screening → nominations (validated, then locked) → rating packet (issued only after the
nomination lock verifies; no key file is written) → ratings (validated, then locked) → unblinding by
deterministic rebuild from the frozen inputs, which must reproduce the issued packet byte for byte.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.evaluation import lists as L
from analysis.evaluation import locks

FAMILIARITY = ("well", "somewhat", "not_enough")
CONFIDENCE = ("high", "medium", "low")
SEED_KEY_SHUFFLE, SEED_KEY_SHUFFLE_REPEAT = 58, 59
PACKET_COLUMNS = ["item", "query_ref", "query_name", "query_club", "query_position",
                  "candidate_name", "candidate_club", "candidate_position", "rating", "unknown", "unsure"]
_FIXED = PACKET_COLUMNS[:8]


class FormError(ValueError):
    """A filled form does not match what was issued, or contains invalid entries (all are listed)."""


def csv_text(frame: pd.DataFrame) -> str:
    return frame.to_csv(index=False, lineterminator="\n")


def read_form(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _people(frozen) -> pd.DataFrame:
    return frozen.people.set_index("player_id")


def _same_fixed(filled: pd.DataFrame, issued: pd.DataFrame, columns: list[str], errors: list[str]) -> None:
    if list(filled.columns) != list(issued.columns) or len(filled) != len(issued):
        errors.append("columns or rows differ from the issued form")
        return
    a = filled[columns].astype(str).reset_index(drop=True)
    b = issued[columns].astype(str).replace("nan", "").reset_index(drop=True)
    if not a.equals(b):
        errors.append("fixed (pre-filled) columns were changed")


# --- screening -----------------------------------------------------------------------------------

def screening_form(frozen, needed: list[int]) -> pd.DataFrame:
    p = _people(frozen)
    return pd.DataFrame({"screen_no": range(1, len(needed) + 1), "name": [p.at[q, "name"] for q in needed],
                         "club": [p.at[q, "club"] for q in needed], "position": [p.at[q, "position"] for q in needed],
                         "able_to_assess": ""})


def parse_screening(filled: pd.DataFrame, frozen, needed: list[int]) -> dict[int, bool]:
    issued = screening_form(frozen, needed).astype(str)
    errors: list[str] = []
    _same_fixed(filled, issued, ["screen_no", "name", "club", "position"], errors)
    answers = filled["able_to_assess"].str.strip().str.lower() if not errors else pd.Series(dtype=str)
    bad = sorted(set(answers) - {"yes", "no", ""})
    if bad:
        errors.append(f"able_to_assess must be yes, no or blank (found {bad})")
    if errors:
        raise FormError("; ".join(errors))
    return {q: a == "yes" for q, a in zip(needed, answers) if a}


# --- expert nominations (stage A) ----------------------------------------------------------------

def roster(frozen, position: str) -> pd.DataFrame:
    """The position's eligible pool, alphabetical, with opaque roster codes (no statistics)."""
    ids = frozen.pool(position).index
    r = frozen.people.set_index("player_id").loc[ids, ["name", "club"]].reset_index()
    r = r.sort_values(["name", "club", "player_id"], kind="stable").reset_index(drop=True)
    r.insert(0, "roster_code", [f"{position}-{i + 1:03d}" for i in range(len(r))])
    return r


def nomination_template(frozen, ref_map: dict[str, tuple[int, bool]], config) -> pd.DataFrame:
    p = _people(frozen)
    rows = []
    for ref, (q, repeat) in sorted(ref_map.items()):
        if repeat:
            continue
        for no in range(1, config.max_nominations + 1):
            rows.append({"query_ref": ref, "query_name": p.at[q, "name"], "query_club": p.at[q, "club"],
                         "query_position": p.at[q, "position"], "nomination_no": no, "familiarity": "",
                         "roster_code": "", "out_of_pool_name": "", "rationale": "", "confidence": ""})
    return pd.DataFrame(rows)


def validate_nominations(filled: pd.DataFrame, frozen, ref_map: dict, config) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (nominations, familiarity). Raises FormError listing every problem."""
    issued = nomination_template(frozen, ref_map, config).astype(str)
    errors: list[str] = []
    _same_fixed(filled, issued, ["query_ref", "query_name", "query_club", "query_position", "nomination_no"], errors)
    if errors:
        raise FormError("; ".join(errors))
    f = filled.apply(lambda c: c.str.strip())
    codes = {pos: dict(zip(r["roster_code"], r["player_id"])) for pos in POSITIONS for r in [roster(frozen, pos)]}
    noms, fam = [], []
    for ref, rows in f.groupby("query_ref", sort=True):
        q = ref_map[ref][0]
        values = sorted(set(rows["familiarity"].str.lower()) - {""})
        if len(values) != 1 or values[0] not in FAMILIARITY:
            errors.append(f"{ref}: familiarity must be one of {FAMILIARITY}, given once (found {values})")
        else:
            fam.append({"query_ref": ref, "query_id": q, "familiarity": values[0]})
        seen = set()
        for _, r in rows.iterrows():
            filled_cells = [r["roster_code"], r["out_of_pool_name"], r["rationale"], r["confidence"]]
            if not any(filled_cells):
                continue
            where = f"{ref} nomination {r['nomination_no']}"
            if bool(r["roster_code"]) == bool(r["out_of_pool_name"]):
                errors.append(f"{where}: give exactly one of roster_code or out_of_pool_name")
                continue
            if not r["rationale"]:
                errors.append(f"{where}: a short rationale is required")
            if r["confidence"].lower() not in CONFIDENCE:
                errors.append(f"{where}: confidence must be one of {CONFIDENCE}")
            nominee = None
            if r["roster_code"]:
                nominee = codes[r["query_position"]].get(r["roster_code"])
                if nominee is None:
                    errors.append(f"{where}: {r['roster_code']} is not in the {r['query_position']} roster")
                    continue
                if nominee == q:
                    errors.append(f"{where}: a player cannot be nominated as comparable to themselves")
                    continue
            key = nominee if nominee is not None else r["out_of_pool_name"].casefold()
            if key in seen:
                errors.append(f"{where}: duplicate nomination")
                continue
            seen.add(key)
            noms.append({"query_ref": ref, "query_id": q, "nomination_no": int(r["nomination_no"]),
                         "nominee_id": nominee, "out_of_pool_name": r["out_of_pool_name"],
                         "rationale": r["rationale"], "confidence": r["confidence"].lower()})
    if errors:
        raise FormError("; ".join(errors))
    nominations = pd.DataFrame(noms, columns=["query_ref", "query_id", "nomination_no", "nominee_id",
                                              "out_of_pool_name", "rationale", "confidence"])
    nominations["nominee_id"] = nominations["nominee_id"].astype("Int64")
    return nominations, pd.DataFrame(fam, columns=["query_ref", "query_id", "familiarity"])


# --- rating packet (stage B) ---------------------------------------------------------------------

def build_packet(frozen, all_lists: dict, ref_map: dict[str, tuple[int, bool]], config) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(display, keyed). `display` is what the reviewer gets; `keyed` adds internal keys and is never
    written before the ratings are locked (it is rebuilt at unblinding)."""
    p = _people(frozen)
    display, keyed = [], []
    item = 0
    for ref, (q, repeat) in sorted(ref_map.items()):
        position = p.at[q, "position"]
        candidates = L.union(all_lists[position][q])
        key = SEED_KEY_SHUFFLE_REPEAT if repeat else SEED_KEY_SHUFFLE
        order = np.random.default_rng(np.random.SeedSequence([config.seed, key, q])).permutation(candidates)
        for c in order:
            item += 1
            c = int(c)
            display.append({"item": item, "query_ref": ref, "query_name": p.at[q, "name"], "query_club": p.at[q, "club"],
                            "query_position": position, "candidate_name": p.at[c, "name"],
                            "candidate_club": p.at[c, "club"], "candidate_position": p.at[c, "position"],
                            "rating": "", "unknown": "", "unsure": ""})
            keyed.append({"item": item, "query_ref": ref, "query_id": q, "position": position,
                          "candidate_id": c, "repeat": repeat})
    return pd.DataFrame(display, columns=PACKET_COLUMNS), pd.DataFrame(keyed)


def issue_packet(directory: Path, frozen, config, ref_map: dict, nominations_path: Path,
                 nominations_lock: Path, chain: dict | None = None) -> pd.DataFrame:
    """Write packet.csv and PACKET.json, only if the expert nominations are locked and unchanged."""
    locks.verify(nominations_path, nominations_lock)
    directory = Path(directory)
    if (directory / "PACKET.json").exists():
        raise locks.LockError("a rating packet was already issued; it cannot be replaced")
    display, _ = build_packet(frozen, L.build_all(frozen, config), ref_map, config)
    directory.mkdir(parents=True, exist_ok=True)
    text = csv_text(display)
    (directory / "packet.csv").write_text(text, encoding="utf-8")
    record = {"packet_sha256": locks.sha256_text(text), "items": len(display),
              "refs": {ref: bool(rep) for ref, (_, rep) in sorted(ref_map.items())}, "config": config.as_dict(),
              "chain": chain or {}}
    (directory / "PACKET.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return display


def validate_ratings(filled: pd.DataFrame, issued: pd.DataFrame) -> pd.DataFrame:
    """Returns item, rating (float, NaN when unknown), unknown, unsure. Raises FormError if invalid."""
    errors: list[str] = []
    _same_fixed(filled, issued.astype(str), _FIXED, errors)
    if errors:
        raise FormError("; ".join(errors))
    f = filled.apply(lambda c: c.str.strip())
    for col in ("unknown", "unsure"):
        bad = sorted(set(f[col].str.lower()) - {"", "y"})
        if bad:
            errors.append(f"{col} must be y or blank (found {bad})")
    rating, unknown = f["rating"], f["unknown"].str.lower() == "y"
    bad = sorted(set(rating) - {"", "0", "1", "2", "3"})
    if bad:
        errors.append(f"rating must be 0, 1, 2, 3 or blank (found {bad})")
    missing = f.loc[(rating == "") & ~unknown, "item"].tolist()
    if missing:
        errors.append(f"items without a rating or 'unknown': {missing[:20]}{' …' if len(missing) > 20 else ''}")
    both = f.loc[(rating != "") & unknown, "item"].tolist()
    if both:
        errors.append(f"items both rated and marked unknown: {both[:20]}")
    if errors:
        raise FormError("; ".join(errors))
    return pd.DataFrame({"item": f["item"].astype(int), "rating": pd.to_numeric(rating.replace("", np.nan)),
                         "unknown": unknown, "unsure": f["unsure"].str.lower() == "y"})


def rebuild_for_unblinding(directory: Path, frozen, config, ref_map: dict) -> tuple[pd.DataFrame, dict]:
    """Rebuild the packet from the frozen inputs; it must match the issued packet exactly."""
    directory = Path(directory)
    record = json.loads((directory / "PACKET.json").read_text(encoding="utf-8"))
    all_lists = L.build_all(frozen, config)
    display, keyed = build_packet(frozen, all_lists, ref_map, config)
    text = csv_text(display)
    if locks.sha256_text(text) != record["packet_sha256"] or locks.sha256_file(directory / "packet.csv") != record["packet_sha256"]:
        raise locks.LockError("the rebuilt packet does not match the issued packet: unblinding refused")
    return keyed, all_lists
