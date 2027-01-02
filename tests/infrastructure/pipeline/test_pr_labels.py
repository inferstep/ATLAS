"""The size label and the risk label of a pull request are what the rules and the settings say."""
import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    # A module with a dataclass must be findable by its name while it is loaded.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


rules = load("pr_labels", "scripts/bot/pr_labels.py")
bot = load("atlas_bot_for_labels", "scripts/bot/atlas_bot.py")
integrity = load("integrity_check_for_labels", "scripts/ci/integrity_check.py")
SETTINGS = bot.load_config()["pull_requests"]
# Settings made for the tests, so that a test of a rule holds when the real numbers move.
MADE = {"sizes": {"S": 0, "M": 10, "L": 40, "XL": 100}, "high_risk_from": "L", "risk_label": "risk:high",
        "not_counted": {"go.sum": "lock files", "locks/ci.txt": "lock files", "checks/": "tests", "_check.go": "tests",
                        ".note": "documents"},
        "core_paths": {"core/loop.go": "the loop", "core/guard_*": "the guards", "flows/": "the workflows",
                       "core/gate.go": "the guards"},
        "model_text_paths": {"svc/plan.py": "a prompt of the service", "svc/stages/": "a prompt of the service",
                             "svc/send.py": "the request of the service"}}


def changed(path, added=1, removed=0):
    return {"filename": path, "additions": added, "deletions": removed}


@pytest.mark.parametrize("lines, size", [(0, "S"), (9, "S"), (10, "M"), (39, "M"), (40, "L"), (99, "L"), (100, "XL"), (5000, "XL")])
def test_the_size_is_the_largest_one_whose_first_number_is_not_above_the_changed_lines(lines, size):
    assert rules.size_of(lines, MADE) == size
    assert rules.labels_for([changed("docs/a.md", lines)], False, MADE).size == f"size/{size}"


def test_added_and_removed_lines_of_every_file_count_and_the_files_a_tool_writes_do_not():
    files = [changed("a.py", 3, 4), changed("b/c.go", 1, 1), changed("go.sum", 500, 500), changed("services/proxy/go.sum", 70, 0),
             changed("locks/ci.txt", 0, 900), changed("locks/ci.txt.md", 2, 0), changed("picture.png", None, None)]
    assert rules.counted_lines(files, MADE) == 3 + 4 + 1 + 1 + 2
    assert rules.labels_for(files, False, MADE) == rules.Labels("size/M", 11, ())


@pytest.mark.parametrize("path", ["checks/a.py", "deep/er/checks/a/b.py", "core/loop_check.go", "a.note", "docs/b.note", "x/go.sum"])
def test_the_lines_of_a_test_a_document_and_a_lock_file_do_not_count(path):
    # An entry of the settings is the end of a path, or a folder at any depth with all that is in it.
    assert not rules.counts(path, MADE)
    assert rules.labels_for([changed(path, 5000, 5000), changed("a.py", 3)], False, MADE) == rules.Labels("size/S", 3, ())


@pytest.mark.parametrize("path", ["mychecks/a.py", "checks.py", "a/checks", "core/loop_check.go.py", "a.notes", "note", "go.sum.py",
                                  "core/check.go"])
def test_a_path_that_only_looks_like_one_that_does_not_count_counts(path):
    assert rules.counts(path, MADE)
    assert rules.counted_lines([changed(path, 4, 1)], MADE) == 5


def test_with_no_such_setting_every_file_counts():
    assert rules.counted_lines([changed("checks/a.py", 2), changed("go.sum", 3)], {**MADE, "not_counted": {}}) == 5


def test_each_label_says_what_it_is_computed_from_in_its_description():
    assert rules.descriptions(MADE) == {
        "size/S": "Under 10 changed lines, without lock files, tests and documents",
        "size/M": "10 to 39 changed lines, without lock files, tests and documents",
        "size/L": "40 to 99 changed lines, without lock files, tests and documents",
        "size/XL": "100 or more changed lines, without lock files, tests and documents",
        "risk:high": "A core path, a model text file, 40 or more counted lines, or a first pull request"}
    plain = rules.descriptions({**MADE, "not_counted": {}, "sizes": {"S": 0, "M": 1000}, "high_risk_from": "M", "model_text_paths": {}})
    assert plain["size/S"] == "Under 1,000 changed lines"
    assert plain["size/M"] == "1,000 or more changed lines"
    # With no list of such files the description does not speak of one.
    assert plain["risk:high"] == "A core path, 1,000 or more counted lines, or a first pull request"


def test_a_change_with_no_reason_is_not_high_risk():
    labels = rules.labels_for([changed("docs/a.md", 37), changed("core/loop_test.go"), changed("core/gates.go")], False, MADE)
    assert labels.lines == 39
    assert labels.reasons == ()
    assert not labels.high_risk


@pytest.mark.parametrize("path, what", [
    ("core/loop.go", "the loop"),
    ("core/guard_file.go", "the guards"),
    ("core/guard_file_test.go", "the guards"),
    ("flows/test.yml", "the workflows"),
    ("flows/deep/er/action.yml", "the workflows"),
    ("svc/plan.py", "a prompt of the service"),
    ("svc/stages/a.py", "a prompt of the service"),
    ("svc/stages/deep/er/b.py", "a prompt of the service"),
    ("svc/send.py", "the request of the service"),
])
def test_a_change_to_a_core_path_or_to_a_file_with_text_that_the_model_reads_is_high_risk_and_says_which(path, what):
    labels = rules.labels_for([changed("docs/a.md"), changed(path)], False, MADE)
    assert labels.reasons == (f"it changes {what} ({path})",)
    assert labels.high_risk


@pytest.mark.parametrize("path", [
    "core/loop.go.md", "other/core/loop.go", "core/guards.go", "Core/loop.go", "docs/flows/x.yml", "flows", "core/gates.go",
    "core/gate.go.bak", "core/guard",
    "svc/plan.py.md", "other/svc/plan.py", "svc/planning.py", "svc/stage/a.py", "svc/stages", "Svc/plan.py", "svc/stages.py",
    "svc/send.py.bak", "svc/other.py", "checks/svc/plan.py"])
def test_a_path_that_only_looks_like_a_core_path_or_a_file_with_text_for_the_model_is_not_one(path):
    assert rules.labels_for([changed(path)], False, MADE).reasons == ()


def test_each_core_part_is_named_once_with_its_first_file_and_in_the_order_of_the_settings():
    files = [changed("flows/b.yml"), changed("core/gate.go"), changed("core/guard_b.go"), changed("core/guard_a.go"),
             changed("flows/a.yml"), changed("core/loop.go")]
    assert rules.labels_for(files, False, MADE).reasons == (
        "it changes the loop (core/loop.go)", "it changes the guards (core/guard_b.go)",
        "it changes the workflows (flows/b.yml)")


def test_the_core_parts_come_first_and_each_kind_of_text_for_the_model_is_named_once_with_its_first_file():
    files = [changed("svc/stages/b.py"), changed("svc/send.py"), changed("svc/plan.py"), changed("core/loop.go"), changed("svc/stages/a.py")]
    assert rules.labels_for(files, False, MADE).reasons == (
        "it changes the loop (core/loop.go)", "it changes a prompt of the service (svc/plan.py)",
        "it changes the request of the service (svc/send.py)")
    # Without the list, such a file is a file like any other.
    assert rules.labels_for(files[:3], False, {**MADE, "model_text_paths": None}).reasons == ()


@pytest.mark.parametrize("lines, high", [(39, False), (40, True), (41, True), (100, True)])
def test_a_change_of_the_size_named_in_the_settings_or_larger_is_high_risk(lines, high):
    labels = rules.labels_for([changed("docs/a.md", lines)], False, MADE)
    assert labels.reasons == ((f"it has {lines} counted lines (40 or more)",) if high else ())


def test_the_first_pull_request_of_an_author_is_high_risk():
    assert rules.labels_for([changed("docs/a.md")], True, MADE).reasons == ("it is the author's first pull request here",)


def test_every_reason_that_holds_is_given():
    labels = rules.labels_for([changed("core/loop.go", 50)], True, MADE)
    assert labels == rules.Labels("size/L", 50, (
        "it changes the loop (core/loop.go)", "it has 50 counted lines (40 or more)",
        "it is the author's first pull request here"))


@pytest.mark.parametrize("have, size, high, add, remove", [
    pytest.param(set(), "M", False, ["size/M"], [], id="no label yet"),
    pytest.param(set(), "M", True, ["risk:high", "size/M"], [], id="no label yet, high risk"),
    pytest.param({"size/M"}, "M", False, [], [], id="the right size"),
    pytest.param({"size/M", "risk:high"}, "M", True, [], [], id="the right size and the risk label"),
    pytest.param({"size/S"}, "M", False, ["size/M"], ["size/S"], id="another size"),
    pytest.param({"size/S", "size/XL", "size/M"}, "M", False, [], ["size/S", "size/XL"], id="the right size and two others"),
    pytest.param({"size/M", "risk:high"}, "M", False, [], ["risk:high"], id="no longer high risk"),
    pytest.param({"size/M"}, "M", True, ["risk:high"], [], id="now high risk"),
    pytest.param({"area/proxy", "status/ready", "risk:low", "sizes", "resize/M"}, "S", False, ["size/S"], [],
                 id="other labels and labels that only look like ours stay"),
    pytest.param({"area/proxy", "size/L", "risk:high"}, "S", False, ["size/S"], ["risk:high", "size/L"],
                 id="another label stays and ours change"),
])
def test_only_the_size_labels_and_the_risk_label_are_added_and_removed(have, size, high, add, remove):
    wanted = rules.Labels(f"size/{size}", 0, ("a reason",) if high else ())
    assert rules.label_changes(have, wanted, MADE) == (add, remove)


# --- the settings of this repository -------------------------------------------------------------------------

def test_the_sizes_start_at_zero_and_go_up_and_the_high_risk_size_is_one_of_them():
    sizes = SETTINGS["sizes"]
    assert list(sizes) == ["S", "M", "L", "XL"]
    assert sizes["S"] == 0, sizes
    assert list(sizes.values()) == sorted(set(sizes.values())), sizes
    assert SETTINGS["high_risk_from"] in sizes
    assert SETTINGS["risk_label"] == "risk:high"


def test_the_high_risk_size_and_the_files_that_do_not_count_are_the_integrity_checks_own():
    assert SETTINGS["sizes"][SETTINGS["high_risk_from"]] == integrity.LARGE_CHANGE_LINES, (
        "the bot calls a pull request large from another number of lines than the integrity check does. Fix: give "
        "`sizes` in .github/atlas-bot.yml and LARGE_CHANGE_LINES in scripts/ci/integrity_check.py the same number.")
    lock_files = sorted(entry for entry, kind in SETTINGS["not_counted"].items() if kind == "lock files")
    assert lock_files == sorted(integrity.LOCK_FILES), (
        "the bot and the integrity check take other files for lock files. Fix: give the lock files of `not_counted` "
        "in .github/atlas-bot.yml and LOCK_FILES in scripts/ci/integrity_check.py the same files.")
    assert list(dict.fromkeys(SETTINGS["not_counted"].values())) == ["lock files", "tests", "documents"]


def test_every_core_path_of_the_settings_names_a_file_that_is_there():
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    gone = [entry for entry in SETTINGS["core_paths"] if not any(rules.is_under(path, entry) for path in tracked)]
    assert not gone, (
        f"{gone} in `core_paths` of .github/atlas-bot.yml name no file of the repository, so a change to what they "
        "meant is no longer marked high risk. Fix: give each the path that the file or folder has now.")
    assert set(SETTINGS["core_paths"].values()) == {"the endpoint", "the guards"}


def test_every_executor_module_of_the_sandbox_is_named_as_a_guard() -> None:
    shared_copies = {"services/sandbox/private_values.py", "services/sandbox/structured_log.py"}
    modules = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "services" / "sandbox").glob("*.py"))]
    executor_modules = [path for path in modules if path not in shared_copies]
    assert len(executor_modules) >= 6, executor_modules
    missing = [
        path for path in executor_modules
        if rules.labels_for([changed(path, 2, 1)], False, SETTINGS)
        != rules.Labels("size/S", 3, (f"it changes the guards ({path})",))
    ]
    assert not missing, (
        f"{missing} in services/sandbox/ are not named as `the guards` in `core_paths` of .github/atlas-bot.yml, so a "
        "pull request that changes only them is not marked high risk. Fix: add each to `core_paths` with `the guards`.")


ENDPOINT_TEXT = "services/proxy/internal/modeltext/modeltext.go"


def files_with_text_for_the_model():
    """The files of v3-service, without its tests, that hold a prompt: a text that starts with "You are a", or the
    marks of a ChatML prompt."""
    found = []
    for path in sorted((ROOT / "services" / "v3-service").rglob("*.py")):
        if "tests" in path.parts:
            continue
        texts = [node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                 if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        if any(re.match(r"\s*You are an? ", text) or "<|im_start|>" in text for text in texts):
            found.append(path.relative_to(ROOT).as_posix())
    return found


def test_the_list_of_files_with_text_for_the_model_is_the_endpoints_file_each_such_file_of_v3_service_and_no_other():
    listed, found = sorted(set(SETTINGS["model_text_paths"]) - {ENDPOINT_TEXT}), files_with_text_for_the_model()
    assert ENDPOINT_TEXT in SETTINGS["model_text_paths"]
    assert (ROOT / ENDPOINT_TEXT).is_file()
    assert len(found) >= 3, f"only {found} were found; the reading of this test no longer finds the prompts of v3-service"
    assert listed == found, (
        f"`model_text_paths` of .github/atlas-bot.yml and the files of v3-service that hold a prompt are not the same. "
        f"Only on the list: {sorted(set(listed) - set(found))}. Only in v3-service: {sorted(set(found) - set(listed))}. A "
        "change to a prompt of v3-service is seen by no recording, so the label `risk:high` is what names it. Fix: "
        "give the list each such file, with what it is, and take out a file that holds no prompt any more.")
    assert set(SETTINGS["model_text_paths"].values()) == {
        "the text that the endpoint writes for the model", "a prompt of v3-service", "the request that v3-service sends to the model"}
    assert not set(SETTINGS["model_text_paths"]) & set(SETTINGS["core_paths"])


def test_a_change_to_a_prompt_of_v3_service_in_this_repository_is_high_risk_and_another_file_of_it_is_not():
    prompt = rules.labels_for([changed("services/v3-service/stages/llm_client.py", 2, 1)], False, SETTINGS)
    assert prompt == rules.Labels("size/S", 3, ("it changes a prompt of v3-service (services/v3-service/stages/llm_client.py)",))
    request = rules.labels_for([changed("services/v3-service/adapters.py", 2, 1), changed("services/v3-service/planning.py", 1)], False, SETTINGS)
    assert request.reasons == ("it changes a prompt of v3-service (services/v3-service/planning.py)",
                               "it changes the request that v3-service sends to the model (services/v3-service/adapters.py)")
    for path in ("services/v3-service/main.py", "services/v3-service/symbols.py", "tests/v3-service/test_planning.py",
                 "services/v3-service/stages/__init__.py", "services/v3-service/planning.md"):
        assert rules.labels_for([changed(path, 2, 1)], False, SETTINGS).reasons == (), path


def test_a_small_change_to_the_text_that_the_endpoint_writes_for_the_model_is_high_risk_and_names_the_file():
    labels = rules.labels_for([changed("services/proxy/internal/modeltext/modeltext.go", 1, 1)], False, SETTINGS)
    assert labels == rules.Labels("size/S", 2, (
        "it changes the text that the endpoint writes for the model (services/proxy/internal/modeltext/modeltext.go)",))
    for path in ("services/proxy/internal/modeltext/modeltext_test.go", "services/proxy/internal/openai/request.go"):
        assert rules.labels_for([changed(path, 1, 1)], False, SETTINGS).reasons == (), path


def test_a_change_to_a_workflow_is_not_high_risk_by_the_label_and_the_integrity_check_names_it():
    # The label means a change that can alter what the product does. A change that can alter what the checks accept
    # has its own line on the pull request, from the integrity check.
    for path in (".github/workflows/test.yml", ".github/actions/upload-coverage/action.yml"):
        assert rules.labels_for([changed(path, 30, 5)], False, SETTINGS) == rules.Labels("size/S", 35, ())
    assert ".github/workflows/" in integrity.GATE_FILES


@pytest.mark.parametrize("path", ["tests/infrastructure/test_x.py", "tests/v3-service/test_y.py", "clients/extensions/vscode/test/z.test.ts",
                                  "services/proxy/internal/openai/request_test.go", "docs/SETUP.md", "docs/images/a.svg", "README.md", "services/proxy/go.sum"])
def test_the_tests_the_documents_and_the_lock_files_of_this_repository_do_not_count(path):
    assert rules.labels_for([changed(path, 700, 600), changed("atlas/env.py", 5, 1)], False, SETTINGS) == rules.Labels("size/S", 6, ())


def test_every_description_of_a_label_has_at_most_the_100_characters_that_github_takes():
    # GitHub's page for a label's description: "Must be 100 characters or fewer". The label script stops at a longer one.
    script = (ROOT / "scripts" / "setup" / "labels.sh").read_text(encoding="utf-8")
    listed = re.findall(r'^    "([^"|]+)\|[0-9a-f]{6}\|([^"]*)"$', script, re.M)
    assert len(listed) >= 25, f"only {len(listed)} labels were read from scripts/setup/labels.sh; the form of its list has changed"
    computed = list(rules.descriptions(SETTINGS).items())
    too_long = {label: len(said) for label, said in listed + computed if len(said) > 100}
    assert not too_long, (
        f"these labels have a description of more than 100 characters, which GitHub refuses (label: length): {too_long}. "
        "For a size label or the risk label the text is computed from `pull_requests` in .github/atlas-bot.yml: a longer "
        "word there makes it longer. Fix: shorten the description, or the word in the settings.")


def test_the_label_script_gives_each_label_the_description_that_the_settings_give():
    script = (ROOT / "scripts" / "setup" / "labels.sh").read_text(encoding="utf-8")
    for label, said in rules.descriptions(SETTINGS).items():
        assert re.search(rf'^    "{re.escape(label)}\|[0-9a-f]{{6}}\|{re.escape(said)}"$', script, re.M), (
            f"scripts/setup/labels.sh does not give `{label}` the description \"{said}\", which is what "
            ".github/atlas-bot.yml says the label is computed from. Fix: write that text in the label's line of the "
            "script, and run the script.")


def test_a_change_to_the_endpoint_of_this_repository_is_high_risk_and_a_small_change_to_the_docs_is_not():
    endpoint = rules.labels_for([changed("services/proxy/internal/endpoint/chat.go", 3, 1)], False, SETTINGS)
    assert endpoint == rules.Labels("size/S", 4, ("it changes the endpoint (services/proxy/internal/endpoint/chat.go)",))
    assert rules.labels_for([changed("docs/SETUP.md", 60, 20), changed("services/proxy/internal/openai/request_test.go", 10)], False, SETTINGS) == (
        rules.Labels("size/S", 0, ()))
    lock = rules.labels_for([changed(".github/requirements/ci.txt", 900, 800), changed("pyproject.toml", 2, 2)], False, SETTINGS)
    assert lock == rules.Labels("size/S", 4, ())


@pytest.mark.parametrize("path", [
    "services/proxy/internal/endpoint/mask.go",
    "services/proxy/internal/gates/form.go",
    "services/proxy/cmd/atlas-endpoint/main.go",
])
def test_a_small_change_to_a_product_file_of_the_endpoint_is_high_risk(path):
    labels = rules.labels_for([changed(path, 2, 1)], False, SETTINGS)
    assert labels == rules.Labels("size/S", 3, (f"it changes the endpoint ({path})",))


@pytest.mark.parametrize("path", [
    "services/proxy/internal/endpoint/mask_test.go",
    "services/proxy/internal/gates/form_test.go",
    "services/proxy/cmd/atlas-endpoint/main_test.go",
])
def test_a_change_to_only_a_test_file_of_the_endpoint_is_not_high_risk(path):
    assert rules.labels_for([changed(path, 2, 1)], False, SETTINGS) == rules.Labels("size/S", 0, ())


def test_contributing_states_the_sizes_and_the_reasons_as_the_settings_have_them():
    guide = " ".join((ROOT / ".github" / "CONTRIBUTING.md").read_text(encoding="utf-8").split())
    sizes = SETTINGS["sizes"]
    assert f"under {sizes['M']}, from {sizes['M']}, from {sizes['L']}, from {sizes['XL']:,}" in guide, (
        "CONTRIBUTING gives other sizes than `sizes` in .github/atlas-bot.yml. Fix: give both the same numbers.")
    assert f"it has {sizes[SETTINGS['high_risk_from']]} counted lines or more" in guide
    assert "The lines of lock files, tests and documents do not count" in guide
    assert "`size/S`, `size/M`, `size/L`, `size/XL`" in guide
    assert f"`{SETTINGS['risk_label']}`" in guide
    for what in set(SETTINGS["core_paths"].values()):
        assert what in guide, f"CONTRIBUTING does not name `{what}` as a core path"
    assert ("or it changes a model text file: the file with the text that the endpoint writes for the model, "
            "or a file of v3-service that holds a prompt or shapes the request to the model;") in guide
    assert "no recorded reply shows how the model reacts to another text" in guide
    assert ("A pull request that changes the words of a model text shows the result of a smoke run with a real model "
            "before it merges.") in guide


def test_the_pull_request_template_asks_about_ai_tools_and_about_every_line():
    template = (ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
    assert "- [ ] AI tools helped write this change" in template
    assert "- [ ] I can explain every line of this change" in template
