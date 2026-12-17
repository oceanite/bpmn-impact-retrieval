"""Classify each BPMN change by its structural position (SEQ/XOR/AND/OR/NFC/SKIP/REDO/SWI/NP).

Labels follow the structural change taxonomy used in the paper: a relation or condition
code plus the kind of change, ``-I`` (insert), ``-U`` (update) or ``-D`` (delete), e.g.
``XOR-U`` or ``SKIP-I``. Only control flow along sequence flows is considered.

Rules (deterministic, graph-only, no names are read):

* **Activity** (task, call activity, sub-process): walk back along its branch through
  single-entry/single-exit nodes until a gateway or start is reached.

  - a converging gateway, a start event or nothing  -> ``SEQ``
  - an activity in the middle of a longer branch    -> ``SEQ``
  - a diverging gateway G, with the activity right after G or right before the join
    that closes its branch                          -> the gateway relation of G
    (exclusive / event-based -> ``XOR``, parallel -> ``AND``, inclusive -> ``OR``,
    complex -> ``XOR``); if G is parallel/inclusive and follows an exclusive split
    directly, with no activity between the two splits (the stacked case that needs an
    invisible non-prime task), the label is ``NP-AND`` / ``NP-OR``
  - if the branch is the loop-back path of a cycle (from a split after the repeated part
    to a join before it) -> ``REDO``
  - if the same split also has an empty branch to the join the activity's branch ends in,
    the activity can be skipped -> ``SKIP``

* **Sequence flow** without activities of its own, from a diverging gateway S to a
  converging gateway J (judged on the model without that flow):

  - J lies upstream of S (it can reach S)               -> ``REDO``
  - J is the join every branch of S leads to             -> ``SKIP``
  - J closes the block of another split, or lies on another branch of a split that
    encloses S (S and J cannot reach each other)          -> ``SWI``

  any other changed sequence flow is ``SEQ``, or the relation of the split it leaves.

* A changed **condition** that names a variable also tested by an earlier gateway's
  condition (the choice depends on a previous choice) adds ``NFC``.

Gateways, events, lanes, processes and non-sequence flows produce no label of their own.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .diff import BpmnDiff, ChangeType, ElementChange
from .model import BpmnModel

_KIND = {ChangeType.ADDED: "I", ChangeType.REMOVED: "D", ChangeType.MODIFIED: "U"}
_RELATION = {"exclusiveGateway": "XOR", "eventBasedGateway": "XOR", "complexGateway": "XOR",
             "parallelGateway": "AND", "inclusiveGateway": "OR"}
_ACTIVITY_TYPES = frozenset({"task", "callActivity", "subProcess", "transaction", "adHocSubProcess"})
_VAR = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_KEYWORDS = frozenset({"and", "or", "not", "true", "false", "null", "none"})


@dataclass(frozen=True)
class StructuralChange:
    element_id: str
    element_type: str
    name: str
    category: str      # e.g. "XOR", "SKIP", "NP-AND"
    kind: str          # "I", "U" or "D"

    @property
    def label(self) -> str:
        return f"{self.category}-{self.kind}"

    def to_dict(self) -> dict:
        return {"element_id": self.element_id, "element_type": self.element_type,
                "name": self.name, "category": self.category, "kind": self.kind,
                "label": self.label}


class _Graph:
    """Sequence-flow graph of one model.

    Gateway roles (split / join) always use every flow. Flows in ``exclude`` are left out of
    the traversals (``reaches``, ``join_of``), so a changed flow can be judged against the
    block structure that exists without it.
    """

    def __init__(self, model: BpmnModel, exclude: frozenset[str] = frozenset()):
        self.model = model
        self.out: dict[str, list[str]] = {}
        self.inc: dict[str, list[str]] = {}
        self.nav: dict[str, list[str]] = {}      # outgoing edges without the excluded flows
        for el in model:
            if el.type == "sequenceFlow" and el.source and el.target:
                self.out.setdefault(el.source, []).append(el.target)
                self.inc.setdefault(el.target, []).append(el.source)
                if el.id not in exclude:
                    self.nav.setdefault(el.source, []).append(el.target)
        for d in (self.out, self.inc, self.nav):
            for k in d:
                d[k].sort()

    def type_of(self, node: str) -> str:
        el = self.model.get(node)
        return el.type if el else ""

    def is_gateway(self, node: str) -> bool:
        return self.type_of(node).endswith("Gateway")

    def is_split(self, node: str) -> bool:
        return self.is_gateway(node) and len(self.out.get(node, ())) > 1

    def is_join(self, node: str) -> bool:
        return self.is_gateway(node) and len(self.inc.get(node, ())) > 1

    def reaches(self, start: str, goal: str) -> bool:
        seen, stack = set(), [start]
        while stack:
            n = stack.pop()
            if n == goal:
                return True
            if n in seen:
                continue
            seen.add(n)
            stack.extend(self.nav.get(n, ()))
        return False

    def walk(self, node: str, back: bool) -> str | None:
        """First gateway (or dead end) met walking along the branch of ``node``."""
        edges = self.inc if back else self.out
        seen = {node}
        cur = node
        while True:
            nxt = edges.get(cur, ())
            if len(nxt) != 1:
                return None
            cur = nxt[0]
            if cur in seen:
                return None
            seen.add(cur)
            if self.is_gateway(cur):
                return cur

    def join_of(self, split: str) -> str | None:
        """Nearest join reachable from every outgoing branch of ``split`` (excluding loops back)."""
        branches = self.nav.get(split, ())
        if not branches:
            return None
        reach: list[dict[str, int]] = []
        for b in branches:
            dist, frontier, d = {}, [b], 0
            while frontier and d < 200:
                nxt = []
                for n in frontier:
                    if n in dist or n == split:
                        continue
                    dist[n] = d
                    nxt.extend(self.nav.get(n, ()))
                frontier, d = nxt, d + 1
            reach.append(dist)
        common = [n for n in reach[0] if all(n in r for r in reach[1:]) and self.is_join(n)]
        return min(common, key=lambda n: (max(r[n] for r in reach), n)) if common else None


def _relation(g: _Graph, split: str) -> str:
    rel = _RELATION.get(g.type_of(split), "XOR")
    if rel in ("AND", "OR"):
        preds = g.inc.get(split, ())
        if len(preds) == 1 and g.is_split(preds[0]) and _RELATION.get(g.type_of(preds[0])) == "XOR":
            return f"NP-{rel}"
    return rel


def _branch_kind(g: _Graph, split: str, join: str) -> str:
    """How a branch from ``split`` that ends in ``join`` relates to the block of ``split``.

    ``CLOSE``: join is where all branches of split meet (an ordinary branch);
    ``BACK``: join lies upstream of split (a loop-back path);
    ``CROSS``: join closes the block of another split (a switch between branches);
    ``OTHER``: anything else (e.g. a merge that only opens a loop).
    """
    if g.join_of(split) == join:
        return "CLOSE"
    if g.reaches(join, split):
        return "BACK"
    splits = [n for n in sorted(g.out) if n != split and g.is_split(n)]
    closes_other = any(not g.reaches(join, o) and g.join_of(o) == join for o in splits)
    # join on a sibling branch of an enclosing split: neither end reaches the other, and the
    # split keeps a forward exit of its own without this flow (otherwise the flow is simply
    # how its branch, e.g. a loop, leaves towards the enclosing join)
    own = g.join_of(split)
    sibling = (own is not None and not g.reaches(own, split) and not g.reaches(split, join)
               and any(g.reaches(o, split) and g.reaches(o, join) for o in splits))
    return "CROSS" if closes_other or sibling else "OTHER"


def _flow_category(g: _Graph, source: str | None, target: str | None) -> str:
    """``g`` should exclude the flow being judged from its traversals."""
    if not source or not target:
        return "SEQ"
    if g.is_split(source) and g.is_join(target):
        kind = _branch_kind(g, source, target)
        if kind != "OTHER":
            return {"CLOSE": "SKIP", "BACK": "REDO", "CROSS": "SWI"}[kind]
    if g.is_split(source):
        return _relation(g, source)
    return "SEQ"


def _activity_category(g: _Graph, node: str) -> str:
    split = g.walk(node, back=True)
    if split is None or not g.is_split(split):
        return "SEQ"
    join = g.walk(node, back=False)
    after_split = split in g.inc.get(node, ())
    before_join = join is not None and join in g.out.get(node, ())
    if join is not None and g.is_join(join):
        kind = _branch_kind(g, split, join)
        if kind == "BACK":
            return "REDO"
        if kind == "CLOSE" and after_split and before_join and join in g.out.get(split, ()):
            return "SKIP"      # one-activity branch with an empty sibling branch: it can be skipped
    if after_split or (before_join and g.is_join(join)):
        return _relation(g, split)
    return "SEQ"               # inside a longer branch: in sequence with its neighbours


def _variables(cond: str) -> set[str]:
    return {v for v in _VAR.findall(cond or "") if v.lower() not in _KEYWORDS and not v.isdigit()
            and not v.isupper()}


def _is_nfc(g: _Graph, flow_source: str | None, cond: str) -> bool:
    """The condition tests a variable that an upstream gateway's outgoing condition also tests."""
    names = _variables(cond)
    if not names or not flow_source:
        return False
    for el in g.model:
        if el.type != "sequenceFlow" or not el.condition or el.source == flow_source:
            continue
        if el.source and g.is_split(el.source) and g.reaches(el.source, flow_source) \
                and not g.reaches(flow_source, el.source) and names & _variables(el.condition):
            return True
    return False


def classify_changes(diff: BpmnDiff, old: BpmnModel, new: BpmnModel) -> list[StructuralChange]:
    """One label per changed activity or sequence flow, in diff order (deterministic)."""
    graphs = {"old": _Graph(old), "new": _Graph(new)}
    out: list[StructuralChange] = []
    for change in diff:
        el = change.element
        is_act = el.type in _ACTIVITY_TYPES or el.type.endswith("Task")
        if not (is_act or el.type == "sequenceFlow"):
            continue
        g = graphs["old" if change.change_type is ChangeType.REMOVED else "new"]
        if is_act:
            cat = _activity_category(g, el.id)
        else:
            # gateway roles come from the full graph; the block a flow belongs to is judged
            # on the graph without that flow
            m = old if change.change_type is ChangeType.REMOVED else new
            cat = _flow_category(_Graph(m, frozenset({el.id})), el.source, el.target)
            if cat == "SEQ" and change.old is not None and change.change_type is ChangeType.MODIFIED:
                cat = _flow_category(_Graph(old, frozenset({el.id})), change.old.source, change.old.target)
        # NFC is the more specific reading of a flow whose condition depends on an earlier
        # choice, so it is listed before the flow's position label
        if el.type == "sequenceFlow" and _condition_changed(change) and _is_nfc(g, el.source, el.condition):
            out.append(StructuralChange(el.id, el.type, el.name, "NFC", _KIND[change.change_type]))
        out.append(StructuralChange(el.id, el.type, el.name, cat, _KIND[change.change_type]))
    return out


def _condition_changed(change: ElementChange) -> bool:
    if change.change_type is not ChangeType.MODIFIED:
        return bool(change.element.condition)
    return "condition" in change.changed_fields


def summary(changes: list[StructuralChange]) -> list[str]:
    """Distinct labels of a change set, e.g. ``["SEQ-U", "XOR-D"]``.

    When activities changed, plain SEQ/XOR flows rewired around them are a consequence of
    that change and are left out; flows that are structural cases of their own (SKIP, REDO,
    SWI paths and NFC conditions) are always kept. A change made of flows alone keeps them all.
    """
    if not any(c.element_type != "sequenceFlow" for c in changes):
        # flows only: the structural cases come first, then plain position labels
        keep = sorted(changes, key=lambda c: c.category not in ("NFC", "SKIP", "REDO", "SWI"))
    else:
        keep = [c for c in changes if c.element_type != "sequenceFlow"
                or c.category in ("SKIP", "REDO", "SWI", "NFC")]
    return list(dict.fromkeys(c.label for c in keep))
