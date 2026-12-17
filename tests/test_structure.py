"""Structural classification of BPMN changes (SEQ/XOR/AND/OR/NFC/SKIP/REDO/SWI/NP x I/U/D)."""
from impact_retrieval.bpmn import BpmnElement, BpmnModel, diff_models
from impact_retrieval.bpmn.structure import classify_changes, summary


def model(nodes: dict[str, str], flows: list[tuple], names: dict[str, str] | None = None) -> BpmnModel:
    """nodes: id -> type; flows: (id, source, target[, condition])."""
    names = names or {}
    els = {i: BpmnElement(id=i, type=t, name=names.get(i, i if t.endswith("Task") else ""))
           for i, t in nodes.items()}
    for f in flows:
        fid, s, t, *cond = f
        els[fid] = BpmnElement(id=fid, type="sequenceFlow", source=s, target=t,
                               condition=cond[0] if cond else "")
    return BpmnModel(dict(sorted(els.items())))


def labels(old: BpmnModel, new: BpmnModel) -> list[str]:
    return summary(classify_changes(diff_models(old, new), old, new))


def without(m: BpmnModel, *ids: str) -> BpmnModel:
    return BpmnModel({k: v for k, v in m.elements.items() if k not in ids})


# start -> A -> G1 (split) -> [B | C] -> G2 (join) -> D -> end
def block(gateway: str = "exclusiveGateway") -> BpmnModel:
    return model(
        {"s": "startEvent", "A": "userTask", "G1": gateway, "B": "userTask", "C": "userTask",
         "G2": gateway, "D": "userTask", "e": "endEvent"},
        [("f1", "s", "A"), ("f2", "A", "G1"), ("f3", "G1", "B"), ("f4", "G1", "C"),
         ("f5", "B", "G2"), ("f6", "C", "G2"), ("f7", "G2", "D"), ("f8", "D", "e")])


def renamed(m: BpmnModel, node: str) -> BpmnModel:
    els = dict(m.elements)
    el = els[node]
    els[node] = BpmnElement(id=el.id, type=el.type, name=el.name + " v2")
    return BpmnModel(els)


def test_sequence_update_and_delete():
    m = block()
    assert labels(m, renamed(m, "D")) == ["SEQ-U"]
    old = model({"s": "startEvent", "A": "userTask", "X": "userTask", "e": "endEvent"},
                [("f1", "s", "A"), ("f2", "A", "X"), ("f3", "X", "e")])
    new = model({"s": "startEvent", "A": "userTask", "e": "endEvent"},
                [("f1", "s", "A"), ("f9", "A", "e")])
    assert labels(old, new) == ["SEQ-D"]


def test_gateway_relation_of_branch():
    assert labels(block("exclusiveGateway"), renamed(block("exclusiveGateway"), "B")) == ["XOR-U"]
    assert labels(block("parallelGateway"), renamed(block("parallelGateway"), "B")) == ["AND-U"]
    assert labels(block("inclusiveGateway"), renamed(block("inclusiveGateway"), "C")) == ["OR-U"]


def test_insert_into_branch():
    old = block("parallelGateway")
    new = model({**{e.id: e.type for e in old if not e.is_flow}, "N": "userTask"},
                [(e.id, e.source, e.target) for e in old if e.is_flow and e.id != "f5"]
                + [("f10", "B", "N"), ("f11", "N", "G2")])
    assert labels(old, new) == ["AND-I"]


def test_middle_of_long_branch_is_sequence():
    old = model({"G1": "exclusiveGateway", "B1": "userTask", "B2": "userTask", "B3": "userTask",
                 "C": "userTask", "G2": "exclusiveGateway"},
                [("a", "G1", "B1"), ("b", "B1", "B2"), ("c", "B2", "B3"), ("d", "B3", "G2"),
                 ("e", "G1", "C"), ("f", "C", "G2")])
    assert labels(old, renamed(old, "B2")) == ["SEQ-U"]
    assert labels(old, renamed(old, "B3")) == ["XOR-U"]


def test_skip_path_insert_and_delete():
    old = block()
    new = model({e.id: e.type for e in old if not e.is_flow},
                [(e.id, e.source, e.target) for e in old if e.is_flow] + [("skip", "G1", "G2")])
    assert labels(old, new) == ["SKIP-I"]
    assert labels(new, old) == ["SKIP-D"]


def test_activity_with_empty_sibling_branch_is_skip():
    m = model({"G1": "exclusiveGateway", "B": "userTask", "G2": "exclusiveGateway"},
              [("a", "G1", "B"), ("b", "B", "G2"), ("skip", "G1", "G2")])
    assert labels(m, renamed(m, "B")) == ["SKIP-U"]


def test_redo_loop_back():
    # s -> J -> W -> S -> (ok) end ; S -> R -> J   (R is on the loop-back path)
    old = model({"s": "startEvent", "J": "exclusiveGateway", "W": "userTask", "S": "exclusiveGateway",
                 "R": "userTask", "e": "endEvent"},
                [("a", "s", "J"), ("b", "J", "W"), ("c", "W", "S"), ("d", "S", "e"),
                 ("r1", "S", "R"), ("r2", "R", "J")])
    assert labels(old, renamed(old, "R")) == ["REDO-U"]
    # a bare loop-back flow S -> J added
    old2 = without(old, "R", "r1", "r2")
    new2 = model({e.id: e.type for e in old2 if not e.is_flow},
                 [(e.id, e.source, e.target) for e in old2 if e.is_flow] + [("back", "S", "J")])
    assert labels(old2, new2) == ["REDO-I"]


def test_switch_between_branches():
    # outer XOR O1/O2 with an inner XOR block in each branch; a flow from the inner split of
    # the first branch to the inner join of the second branch switches branches
    old = model({"O1": "exclusiveGateway", "I1": "exclusiveGateway", "B": "userTask", "C": "userTask",
                 "J1": "exclusiveGateway", "I2": "exclusiveGateway", "D": "userTask", "E": "userTask",
                 "J2": "exclusiveGateway", "O2": "exclusiveGateway"},
                [("a", "O1", "I1"), ("b", "I1", "B"), ("c", "I1", "C"), ("d", "B", "J1"), ("e", "C", "J1"),
                 ("f", "J1", "O2"), ("g", "O1", "I2"), ("h", "I2", "D"), ("i", "I2", "E"), ("j", "D", "J2"),
                 ("k", "E", "J2"), ("l", "J2", "O2")])
    new = model({e.id: e.type for e in old if not e.is_flow},
                [(e.id, e.source, e.target) for e in old if e.is_flow] + [("sw", "I1", "J2")])
    assert labels(old, new) == ["SWI-I"]
    assert labels(new, old) == ["SWI-D"]


def test_parallel_nested_in_exclusive_is_np():
    old = model({"X1": "exclusiveGateway", "P1": "parallelGateway", "B": "userTask", "C": "userTask",
                 "P2": "parallelGateway", "Z": "userTask", "X2": "exclusiveGateway"},
                [("a", "X1", "P1"), ("b", "P1", "B"), ("c", "P1", "C"), ("d", "B", "P2"),
                 ("e", "C", "P2"), ("f", "P2", "X2"), ("g", "X1", "Z"), ("h", "Z", "X2")])
    assert labels(old, renamed(old, "B")) == ["NP-AND-U"]


def test_parallel_after_an_activity_is_plain_and():
    # X1 -> Z0 -> P1: an activity separates the two splits, so no invisible task is needed
    old = model({"X1": "exclusiveGateway", "Z0": "userTask", "P1": "parallelGateway", "B": "userTask",
                 "C": "userTask", "P2": "parallelGateway", "Z": "userTask", "X2": "exclusiveGateway"},
                [("a", "X1", "Z0"), ("a2", "Z0", "P1"), ("b", "P1", "B"), ("c", "P1", "C"), ("d", "B", "P2"),
                 ("e", "C", "P2"), ("f", "P2", "X2"), ("g", "X1", "Z"), ("h", "Z", "X2")])
    assert labels(old, renamed(old, "B")) == ["AND-U"]


def test_switch_to_a_merge_on_a_sibling_branch():
    # outer XOR O1 with two plain branches; a new split in the first branch jumps to a new
    # merge in the second branch
    old = model({"O1": "exclusiveGateway", "A": "userTask", "B": "userTask", "C": "userTask",
                 "D": "userTask", "O2": "exclusiveGateway"},
                [("a", "O1", "A"), ("b", "A", "B"), ("c", "B", "O2"), ("d", "O1", "C"), ("e", "C", "D"),
                 ("f", "D", "O2")])
    new = model({"O1": "exclusiveGateway", "A": "userTask", "S": "exclusiveGateway", "B": "userTask",
                 "C": "userTask", "M": "exclusiveGateway", "D": "userTask", "O2": "exclusiveGateway"},
                [("a", "O1", "A"), ("b", "A", "S"), ("b2", "S", "B"), ("sw", "S", "M"), ("c", "B", "O2"),
                 ("d", "O1", "C"), ("e", "C", "M"), ("e2", "M", "D"), ("f", "D", "O2")])
    assert "SWI-I" in labels(old, new)
    assert summary(classify_changes(diff_models(old, new), old, new))[0] == "SWI-I"


def test_condition_depending_on_earlier_choice_is_nfc():
    nodes = {"G1": "exclusiveGateway", "A": "userTask", "B": "userTask", "G2": "exclusiveGateway",
             "W": "userTask", "G3": "exclusiveGateway", "C": "userTask", "D": "userTask"}
    flows = [("a", "G1", "A", "backorder = true"), ("b", "G1", "B", "backorder = false"),
             ("c", "A", "G2"), ("d", "B", "G2"), ("e", "G2", "W"), ("f", "W", "G3"),
             ("g", "G3", "C", "stockAvailable = true"), ("h", "G3", "D")]
    old = model(nodes, flows)
    new = model(nodes, flows[:6] + [("g", "G3", "C", "stockAvailable = true or backorder = true"), ("h", "G3", "D")])
    assert labels(old, new) == ["NFC-U", "XOR-U"]


def test_deterministic_and_ignores_non_control_flow():
    m = block()
    lane_only = BpmnModel({**m.elements, "L": BpmnElement(id="L", type="lane", name="Clerk")})
    assert labels(m, lane_only) == []
    assert labels(m, renamed(m, "B")) == labels(m, renamed(m, "B"))
