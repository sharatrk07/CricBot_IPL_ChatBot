"""Static checks that tie actions, domain.yml and the real Firestore schema together."""
import inspect
from pathlib import Path

import pytest
import yaml
from rasa_sdk import Action

from actions import actions as actions_module
from actions import base, team_actions

ROOT = Path(__file__).resolve().parent.parent
MODULES = (actions_module, team_actions)


def all_action_classes():
    found = {}
    for mod in MODULES:
        for _, cls in inspect.getmembers(mod, inspect.isclass):
            if issubclass(cls, Action) and cls.__module__ == mod.__name__ and not cls.__name__.startswith("_"):
                found[cls().name()] = cls
    return found


def test_every_action_declared_in_domain_is_implemented():
    domain = yaml.safe_load((ROOT / "domain.yml").read_text())
    declared = {a for a in domain["actions"] if a.startswith("action_") or a.startswith("Action_")}
    implemented = set(all_action_classes())
    missing = {a for a in declared if a.lower() not in implemented}
    assert not missing, "declared in domain.yml but not implemented: %s" % sorted(missing)


def test_every_rule_and_story_action_exists():
    domain = yaml.safe_load((ROOT / "domain.yml").read_text())
    known = set(domain["actions"]) | set(domain.get("responses", {}))
    used = set()
    for name in ("rules", "stories"):
        data = yaml.safe_load((ROOT / "data" / ("%s.yml" % name)).read_text())
        for item in data.get(name, []):
            used |= {s["action"] for s in item["steps"] if "action" in s}
    unknown = {a for a in used if a not in known and a not in {"action_listen", "action_restart"}}
    assert not unknown, "used in rules/stories but not in domain.yml: %s" % sorted(unknown)


def test_collections_and_formatters_match_the_real_schema(firestore_sample):
    problems = []
    for name, cls in all_action_classes().items():
        if not issubclass(cls, base.FirebaseAction) or not cls().collection_name():
            continue
        collection = cls().collection_name()
        if collection not in firestore_sample:
            problems.append("%s -> unknown collection %s" % (name, collection))
            continue
        for row in firestore_sample[collection]:
            row = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items()}
            try:
                cls().format_response(row)
            except Exception as exc:  # noqa: BLE001 - report every offender
                problems.append("%s on %s: %s %s" % (name, collection, type(exc).__name__, exc))
                break
    assert not problems, "\n".join(problems)


def test_sort_keys_point_at_real_columns(firestore_sample):
    bad = []
    for collection, (column, _) in base.SORT_KEYS.items():
        rows = firestore_sample.get(collection)
        if rows is None:
            bad.append("%s: unknown collection" % collection)
        elif column not in {k.strip() for k in rows[0]}:
            bad.append("%s: no column %s" % (collection, column))
    assert not bad, "\n".join(bad)
