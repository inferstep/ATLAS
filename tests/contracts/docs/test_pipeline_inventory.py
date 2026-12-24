"""The pipeline inventory names each switch of the endpoint, with the position that the endpoint command gives it."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PAGE = "docs/reports/4.0/pipeline-inventory.md"
STRUCT = "services/proxy/internal/endpoint/chat.go"
COMMAND = "services/proxy/cmd/atlas-endpoint/main.go"


def rows():
    """Each row of the table: (mechanism, switch, state, state by ADR 0027, measured alone, in the combined configuration)."""
    table = (ROOT / PAGE).read_text(encoding="utf-8").split("\n## The table\n", 1)[-1]
    lines = [[cell.strip() for cell in line.strip("|").split("|")] for line in table.splitlines() if line.startswith("|")][2:]
    assert lines, f"no row was read from {PAGE}. Fix: keep the table under the heading `## The table`."
    for cells in lines:
        assert len(cells) == 9, f"the row `{cells[0]}` of {PAGE} has {len(cells)} cells and not 9. Fix: write the missing cell."
    return [(cells[0], cells[2].strip("`"), cells[3], cells[4], cells[7], cells[8]) for cells in lines]


def test_each_switch_of_the_endpoint_has_a_row_with_its_position():
    struct = re.search(r"^type ChatCompletions struct \{\n(.*?)^\}", (ROOT / STRUCT).read_text(encoding="utf-8"), re.M | re.S)
    switches = re.findall(r"^\t(\w+) +bool\b", struct.group(1), re.M) if struct else []
    assert switches, f"no switch was read from {STRUCT}. Fix: change this test to the new form of the struct ChatCompletions."

    command = (ROOT / COMMAND).read_text(encoding="utf-8")
    handler = re.search(r"^\treturn endpoint\.ChatCompletions\{\n(.*?)^\t\}", command, re.M | re.S)
    assert handler, f"no handler was read from {COMMAND}. Fix: change this test to the new form of the handler."
    defaults = dict(re.findall(r'setting\("(ATLAS_CANDIDATES|ATLAS_EVIDENCE_CHAIN)", "(true|false)"\)', command))
    assert len(defaults) == 2, f"only the defaults {defaults} were read from {COMMAND}. Fix: change this test to its new form."
    by_setting = {"candidates.on": defaults["ATLAS_CANDIDATES"], "evidenceChain": defaults["ATLAS_EVIDENCE_CHAIN"]}

    method = re.search(r'setting\("ATLAS_CONTEXT_METHOD", "(off|layer1|full)"\)', command)
    assert method, f"no default of ATLAS_CONTEXT_METHOD was read from {COMMAND}. Fix: change this test to its new form."
    in_layer1 = re.findall(r'^\thandler\.(\w+) = method != "off"$', command, re.M)
    only_in_full = re.findall(r'^\thandler\.(\w+) = method == "full"$', command, re.M)
    assert in_layer1, f"no switch of layer1 was read from {COMMAND}. Fix: change this test to its new form."
    assert only_in_full, f"no switch of full alone was read from {COMMAND}. Fix: change this test to its new form."

    position = dict.fromkeys(switches, "off")  # A field that the handler does not set is false in Go.
    for name, value in re.findall(r"^\t\t(\w+): +(.+?),", handler.group(1), re.M):
        if name in position:
            value = by_setting.get(value, value)
            assert value in ("true", "false"), f"{COMMAND} sets {name} to `{value}`. Fix: teach this test to read that position."
            position[name] = "on" if value == "true" else "off"
    for name in in_layer1:
        position[name] = "off" if method[1] == "off" else "on"
    for name in only_in_full:
        position[name] = "on" if method[1] == "full" else "off"

    named = [(mechanism, switch, state) for mechanism, switch, state, _by_adr_0027, _alone, _combined in rows() if switch != "none"]
    missing = sorted(set(switches) - {switch for _mechanism, switch, _state in named})
    assert not missing, f"the switches {missing} of {STRUCT} have no row. Fix: add a row for each one to {PAGE}."
    for mechanism, switch, state in named:
        assert switch in position, f"the row `{mechanism}` names the switch {switch}, which {STRUCT} does not have. Fix: correct the row in {PAGE}."
        assert state == position[switch], (
            f"the row `{mechanism}` has the state `{state}`, and {COMMAND} has the switch {switch} {position[switch]}. Fix: correct the row in {PAGE}.")


def test_each_row_has_a_known_state_and_is_in_the_combined_configuration_only_when_it_is_on():
    for mechanism, _switch, state, by_adr_0027, alone, combined in rows():
        assert state in ("on", "off", "deleted", "not built"), f"the row `{mechanism}` has the unknown state `{state}`. Fix: correct it in {PAGE}."
        eligible = "no change" if state == "on" else f"{state}, eligible for an integrated test"
        assert by_adr_0027 in ("no change", eligible), (
            f"the row `{mechanism}` has `{by_adr_0027}` for the state by ADR 0027. Fix: write `no change` or `{eligible}` in {PAGE}.")
        assert alone in ("yes", "no"), f"the row `{mechanism}` has `{alone}` for measured alone. Fix: write yes or no in {PAGE}."
        assert combined == ("yes" if state == "on" else "no"), (
            f"the row `{mechanism}` has the state `{state}` and `{combined}` in the last column. Fix: write yes only for the state on in {PAGE}.")
