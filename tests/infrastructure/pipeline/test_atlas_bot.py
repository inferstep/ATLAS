"""atlas-bot decisions, against a fake GitHub.

The bot's GitHub calls go through one small API class; FakeAPI keeps issues,
comments and board cards in memory, so every rule in .github/atlas-bot.yml
(claim limits, reminder and release days, label mirroring, area labels,
welcomes, RFC links) is checked without the network.
"""

import ast
import base64
import datetime as dt
import glob
import importlib.util
import os
import re

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_spec = importlib.util.spec_from_file_location("atlas_bot", os.path.join(ROOT, "scripts", "bot", "atlas_bot.py"))
bot_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bot_mod)

NOW = dt.datetime(2026, 10, 1, 12, 0, tzinfo=dt.timezone.utc)
BOT = "inferstep-atlas-bot[bot]"


def stamp(days_ago: float) -> str:
    return (NOW - dt.timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeAPI:
    def __init__(self):
        self.issues = {}      # number -> {state, assignees, labels, type, title}
        self.cards = {}       # number -> {id, status, shepherd}
        self.threads = {}     # number -> [comment]
        self.counts = {}      # search query -> count
        self.results = {}     # search query -> [issue]
        self.pulls = []       # open PRs
        self.configs = {"d" * 40: bot_mod.load_config()}
        self.files = {}       # PR number -> [path]
        self.linked = {}      # issue number -> [PR author]
        self.assigned = {}    # (issue number, login) -> when they were last assigned
        self.commits = []     # commits on dev: {sha, message}
        self.merged = []      # PRs merged into dev: {number, body}
        self.assignable = True
        self.log = []
        self.asked = []       # every search, in order

    def issue(self, n):
        if n not in self.issues:
            raise RuntimeError(f"GET /issues/{n}: HTTP 404")
        i = self.issues[n]
        return {"number": n, **i, "assignees": [{"login": x} for x in i["assignees"]]}

    def comments(self, n):
        return list(self.threads.get(n, []))

    def comment(self, n, body):
        self.log.append(("comment", n, body))
        self.threads.setdefault(n, []).append(
            {"user": {"login": BOT, "type": "Bot"}, "body": body, "created_at": stamp(0)})

    def assign(self, n, login):
        self.log.append(("assign", n, login))
        if self.assignable:
            self.issues[n]["assignees"].append(login)
        return self.assignable

    def unassign(self, n, login):
        self.log.append(("unassign", n, login))
        self.issues[n]["assignees"].remove(login)

    def add_labels(self, n, labels):
        self.log.append(("add_labels", n, tuple(labels)))

    def remove_label(self, n, label):
        self.log.append(("remove_label", n, label))

    def search_count(self, q):
        self.asked.append(q)
        return self.counts.get(q, 0)

    def search(self, q):
        return self.results.get(q, [])

    def open_pulls(self):
        return self.pulls

    def config_at(self, commit):
        return self.configs[commit]

    def pull_changes(self, n):
        # A file is a path with one added line, or (path, lines added, lines removed).
        changed = [entry if isinstance(entry, tuple) else (entry, 1, 0) for entry in self.files.get(n, [])]
        return [{"filename": path, "additions": added, "deletions": removed} for path, added, removed in changed]

    def branch_commits(self, branch, since):
        assert branch == "dev"
        return self.commits

    def merged_pulls(self, branch, since_day):
        assert branch == "dev"
        return self.merged

    def close_issue(self, n):
        self.log.append(("close", n, None))
        self.issues[n]["state"] = "closed"

    def linked_open_pr_authors(self, n):
        return self.linked.get(n, [])

    def assigned_at(self, n, login):
        return self.assigned.get((n, login))

    def item(self, cfg, n):
        return self.cards.get(n)

    def set_status(self, cfg, item_id, status):
        self.log.append(("status", item_id, status))
        for card in self.cards.values():
            if card["id"] == item_id:
                card["status"] = status

    def items(self, cfg):
        for n, card in self.cards.items():
            i = self.issues[n]
            yield {"number": n, "state": i["state"], "status": card["status"],
                   "labels": list(i["labels"]), "assignees": list(i["assignees"])}

    def said(self, n):
        return [b for (kind, num, b) in self.log if kind == "comment" and num == n]


@pytest.fixture
def cfg():
    return bot_mod.load_config()


@pytest.fixture
def api():
    a = FakeAPI()
    a.issues[7] = {"state": "open", "assignees": [], "labels": [], "type": None, "title": "t"}
    a.cards[7] = {"id": "ITEM7", "status": "Ready", "shepherd": "@maint"}
    # The token of the test sees the merged pull requests of the repository, as a token with the right does.
    a.counts["is:pr is:merged"] = 40
    return a


def run(api, cfg, now=NOW):
    return bot_mod.Bot(api, cfg, now)


def claim_event(api, n, body, user="alice", assoc="NONE", pr=False):
    issue = {"number": n, "state": api.issues[n]["state"],
             "assignees": [{"login": x} for x in api.issues[n]["assignees"]]}
    if pr:
        issue["pull_request"] = {}
    return {"issue": issue, "comment": {"body": body, "user": {"login": user, "type": "User"},
                                        "author_association": assoc}}


# --- settings ---------------------------------------------------------------


def test_config_reads_the_repo_settings(cfg):
    assert cfg["claims"] == {"ping_after_days": 10, "release_after_days": 14,
                             "max_open": 2, "max_open_first_timer": 1}
    assert cfg["project"] == {"owner": "inferstep", "number": 1}
    assert cfg["bot"]["login"] == BOT
    assert cfg["links"]["start_here"].startswith("https://github.com/orgs/inferstep/projects/1/")
    assert cfg["areas"]["services/proxy/"] == "area/proxy"
    assert cfg["areas"][".github/"] == "area/ci"


def test_every_area_label_is_one_the_label_script_creates(cfg):
    with open(os.path.join(ROOT, "scripts", "setup", "labels.sh"), encoding="utf-8") as fh:
        script = fh.read()
    for label in set(cfg["areas"].values()):
        assert f'"{label}|' in script, label


@pytest.mark.parametrize("bot_settings, author, mine", [
    pytest.param({"login": BOT}, {"login": BOT, "type": "Bot"}, True, id="login-set-the-bot"),
    pytest.param({"login": BOT}, {"login": "another-app[bot]", "type": "Bot"}, False, id="login-set-another-bot-pasted-the-mark"),
    pytest.param({}, {"login": "an-app[bot]", "type": "Bot"}, True, id="no-login-an-author-of-type-bot"),
    pytest.param({}, {"login": "mallory", "type": "User"}, False, id="no-login-a-person-pasted-the-mark"),
])
def test_a_comment_is_the_bots_by_the_set_login_and_with_no_login_by_the_author_type_bot(api, cfg, bot_settings, author, mine):
    cfg["bot"] = bot_settings
    # Each comment holds a claim mark, as a pasted one would: only its author makes it the bot's.
    comment = {"user": author, "body": bot_mod.marker("claim", "alice")}
    assert run(api, cfg)._mine(comment) is mine


# --- /claim -----------------------------------------------------------------


@pytest.mark.parametrize("body", ["I'll /claim this", "", "   ", "> /claim please", "hello\n/claim please", "claim", "/ claim",
                                  "`/claim` is the command", "please /unclaim"])
def test_a_first_line_that_does_not_start_with_a_command_is_nothing_for_the_bot(api, cfg, body):
    run(api, cfg).claim(claim_event(api, 7, body))
    assert api.log == []


@pytest.mark.parametrize("body", ["/claim", "/claim   ", "/claim\t", "\n\n/claim\nand some words below", "/claim\r\nwords below"])
def test_the_command_alone_on_the_first_line_claims_and_gets_no_answer_about_its_form(api, cfg, body):
    api.counts["is:pr is:merged author:alice"] = 1
    run(api, cfg).claim(claim_event(api, 7, body))
    assert ("assign", 7, "alice") in api.log
    assert ("status", "ITEM7", "In Progress") in api.log
    (reply,) = api.said(7)
    assert bot_mod.marker("claim", "alice") in reply
    assert "@maint" in reply
    assert "Closes #7" in reply
    assert "not-alone" not in reply


@pytest.mark.parametrize("body, command", [
    ("/claim — taking this one. I did the ja SETUP + TROUBLESHOOTING resyncs", "/claim"),
    ("/claim please", "/claim"), ("/Claim", "/claim"), ("/CLAIM", "/claim"), ("/claim.", "/claim"), ("/claimed", "/claim"),
    ("/claim\tnow", "/claim"), ("/claim this\n/claim", "/claim"), ("/unclaim please", "/unclaim"), ("/Unclaim", "/unclaim"),
    ("/unclaim, sorry", "/unclaim"),
])
def test_a_first_line_that_starts_with_a_command_and_is_not_the_command_alone_gets_one_answer_and_no_action(api, cfg, body, command):
    api.counts["is:pr is:merged author:alice"] = 1
    api.issues[7]["assignees"] = ["alice"] if command == "/unclaim" else []
    run(api, cfg).claim(claim_event(api, 7, body))
    assert [kind for kind, _n, _what in api.log] == ["comment"]
    assert api.issues[7]["assignees"] == (["alice"] if command == "/unclaim" else [])
    assert api.cards[7]["status"] == "Ready"
    (answer,) = api.said(7)
    assert answer == (f"<!-- atlas-bot:not-alone-{command[1:]} @alice -->\n@alice your comment did nothing: its first line starts with "
                      f"`{command}` and is not `{command}` alone. The command works only by itself on the first line, in small "
                      f"letters. Comment `{command}` again that way, and put any other words on the lines below it.")


def test_the_answer_holds_none_of_the_words_of_the_comment(api, cfg):
    run(api, cfg).claim(claim_event(api, 7, "/claim @bob look at #12 ``` and a [link](https://example.invalid)\n@carol"))
    (answer,) = api.said(7)
    for part in ("@bob", "@carol", "#12", "```", "example.invalid", "look"):
        assert part not in answer, part
    assert answer.count("@") == 2


@pytest.mark.parametrize("body, pr, author", [
    pytest.param("/claim", True, {"login": "alice", "type": "User"}, id="the-command-on-a-pull-request"),
    pytest.param("/claim please", True, {"login": "alice", "type": "User"}, id="more-words-on-a-pull-request"),
    pytest.param("/claim please", False, {"login": "alice", "type": "Bot"}, id="more-words-by-a-bot"),
    pytest.param("/claim please", False, None, id="more-words-by-an-author-github-no-longer-names"),
])
def test_a_comment_on_a_pull_request_or_by_a_bot_or_an_unnamed_author_is_nothing_for_the_bot(api, cfg, body, pr, author):
    event = claim_event(api, 7, body, pr=pr)
    event["comment"]["user"] = author
    run(api, cfg).claim(event)
    assert api.log == []


def test_the_same_person_gets_the_answer_once_a_day_for_the_same_command(api, cfg):
    run(api, cfg).claim(claim_event(api, 7, "/claim please"))
    run(api, cfg).claim(claim_event(api, 7, "/claim — again, with other words"))
    assert len(api.said(7)) == 1
    # The same person the next day, another person, and the other command: each is answered.
    run(api, cfg, NOW + dt.timedelta(hours=25)).claim(claim_event(api, 7, "/claim please"))
    assert len(api.said(7)) == 2
    run(api, cfg).claim(claim_event(api, 7, "/claim please", user="bob"))
    assert len(api.said(7)) == 3
    assert "@bob your comment did nothing" in api.said(7)[-1]
    run(api, cfg).claim(claim_event(api, 7, "/unclaim please", user="bob"))
    assert len(api.said(7)) == 4
    assert "`/unclaim`" in api.said(7)[-1]


@pytest.mark.parametrize("author, days_ago", [
    pytest.param({"login": BOT, "type": "Bot"}, 1, id="the-bot-answered-a-day-ago-to-the-minute"),
    pytest.param({"login": "alice", "type": "User"}, 0, id="the-person-pasted-the-mark-today"),
])
def test_an_answer_of_a_day_ago_or_a_pasted_mark_does_not_keep_the_bot_from_answering(api, cfg, author, days_ago):
    api.threads[7] = [{"user": author, "body": bot_mod.marker("not-alone-claim", "alice"), "created_at": stamp(days_ago)}]
    run(api, cfg).claim(claim_event(api, 7, "/claim please"))
    assert len(api.said(7)) == 1


def test_after_the_answer_the_command_alone_claims(api, cfg):
    api.counts["is:pr is:merged author:alice"] = 1
    run(api, cfg).claim(claim_event(api, 7, "/claim please"))
    assert not [x for x in api.log if x[0] == "assign"]
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert ("assign", 7, "alice") in api.log
    assert bot_mod.marker("claim", "alice") in api.said(7)[-1]


def test_the_guide_says_what_the_bot_does_with_more_words_on_the_line():
    with open(os.path.join(ROOT, ".github", "CONTRIBUTING.md"), encoding="utf-8") as fh:
        guide = fh.read()
    assert "Comment `/claim` (alone, as the first line) on a Ready issue." in guide
    assert "With more words on that line the bot claims nothing and tells you so" in guide


def test_the_workflow_starts_for_every_comment_that_the_bot_answers():
    with open(os.path.join(ROOT, ".github", "workflows", "bot-claim.yml"), encoding="utf-8") as fh:
        workflow = fh.read()
    # The workflow starts for a text that starts with a command, in any letter case. The script answers the same texts.
    assert "startsWith(github.event.comment.body, '/claim') || startsWith(github.event.comment.body, '/unclaim')" in workflow
    assert "!github.event.issue.pull_request" in workflow
    for first in ("/claim", "/Claim x", "/UNCLAIM now", "/claimed"):
        assert bot_mod.STARTS_LIKE_A_COMMAND.match(first), first
    for first in ("claim", " /claim", "x /claim", "/clam"):
        assert not bot_mod.STARTS_LIKE_A_COMMAND.match(first), first


@pytest.mark.parametrize("status", ["Triage", "Backlog", "In Progress", None])
def test_only_ready_issues_can_be_claimed(api, cfg, status):
    api.cards[7]["status"] = status
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert not [x for x in api.log if x[0] in ("assign", "status")]
    assert "only issues marked Ready" in api.said(7)[-1]


def test_an_issue_off_the_board_cannot_be_claimed(api, cfg):
    del api.cards[7]
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert "isn't on the board" in api.said(7)[-1]


@pytest.mark.parametrize("merged,open_claims,allowed", [(0, 0, True), (0, 1, False), (3, 1, True), (3, 2, False)])
def test_claim_limits(api, cfg, merged, open_claims, allowed):
    api.counts["is:pr is:merged author:alice"] = merged
    api.counts["is:issue is:open assignee:alice"] = open_claims
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert (("assign", 7, "alice") in api.log) is allowed


def test_a_person_with_no_merged_pull_request_is_new_when_the_token_sees_pull_requests(api, cfg, capsys):
    api.counts["is:issue is:open assignee:alice"] = 1
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert not [x for x in api.log if x[0] == "assign"]
    assert api.said(7)[-1] == ("@alice you can hold 1 open claim before your first merged pull request, and you have 1. "
                               "Finish or `/unclaim` one first.")
    assert capsys.readouterr().out == ""


def test_when_the_token_sees_no_pull_request_at_all_a_count_of_zero_does_not_make_a_person_new(api, cfg, capsys):
    # As with a token that may not read pull requests: every search for them gives 0.
    api.counts["is:pr is:merged"] = 0
    api.counts["is:issue is:open assignee:alice"] = 1
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert ("assign", 7, "alice") in api.log
    said = capsys.readouterr().out
    assert "this token sees no merged pull request of the repository, so it cannot tell whether alice is new" in said
    assert "the wider claim limit is taken" in said
    assert "Fix: give the token of this job the right to read pull requests (`permission-pull-requests: read`" in said


def test_when_the_bot_cannot_tell_the_wide_limit_still_holds_and_its_answer_does_not_call_the_person_new(api, cfg, capsys):
    api.counts["is:pr is:merged"] = 0
    api.counts["is:issue is:open assignee:alice"] = 2
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert not [x for x in api.log if x[0] == "assign"]
    assert api.said(7)[-1] == "@alice you can hold 2 open claims, and you have 2. Finish or `/unclaim` one first."


def test_the_repository_is_asked_for_its_pull_requests_only_when_the_persons_count_is_zero(api, cfg):
    api.counts["is:pr is:merged author:alice"] = 3
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert api.asked == ["is:issue is:open assignee:alice", "is:pr is:merged author:alice"]
    api.asked.clear()
    api.issues[7]["assignees"] = []
    api.cards[7]["status"] = "Ready"
    run(api, cfg).claim(claim_event(api, 7, "/claim", user="bob"))
    assert api.asked == ["is:issue is:open assignee:bob", "is:pr is:merged author:bob", "is:pr is:merged"]


def test_maintainers_skip_the_limits(api, cfg):
    api.counts["is:issue is:open assignee:isaac"] = 9
    run(api, cfg).claim(claim_event(api, 7, "/claim", user="isaac", assoc="OWNER"))
    assert ("assign", 7, "isaac") in api.log


def test_a_failed_assignment_does_not_move_the_card(api, cfg):
    api.assignable = False
    run(api, cfg).claim(claim_event(api, 7, "/claim"))
    assert not [x for x in api.log if x[0] == "status"]
    assert "wouldn't assign" in api.said(7)[-1]


def test_unclaim_returns_the_issue_to_ready(api, cfg):
    api.issues[7]["assignees"] = ["alice"]
    api.cards[7]["status"] = "In Progress"
    run(api, cfg).claim(claim_event(api, 7, "/unclaim"))
    assert ("unassign", 7, "alice") in api.log
    assert ("status", "ITEM7", "Ready") in api.log


def test_one_claimant_per_issue_read_from_the_current_issue_not_the_event_copy(api, cfg):
    event = claim_event(api, 7, "/claim")  # made while unassigned
    api.issues[7]["assignees"] = ["bob"]   # bob's /claim ran first
    run(api, cfg).claim(event)
    assert not [x for x in api.log if x[0] == "assign"]
    assert "already claimed by @bob" in api.said(7)[-1]


def test_unclaim_by_someone_else_changes_nothing(api, cfg):
    api.issues[7]["assignees"] = ["alice"]
    run(api, cfg).claim(claim_event(api, 7, "/unclaim", user="mallory"))
    assert not [x for x in api.log if x[0] in ("unassign", "status")]


# --- stale claims -----------------------------------------------------------


def claimed(api, days_ago):
    api.issues[7]["assignees"] = ["alice"]
    api.cards[7]["status"] = "In Progress"
    api.threads[7] = [{"user": {"login": BOT, "type": "Bot"}, "body": bot_mod.marker("claim", "alice"), "created_at": stamp(days_ago)}]


def test_contributing_states_the_periods_of_the_settings(cfg):
    with open(os.path.join(ROOT, ".github", "CONTRIBUTING.md"), encoding="utf-8") as fh:
        text = " ".join(fh.read().split())
    assert f"Open a pull request within **{cfg['claims']['ping_after_days']} days**" in text
    assert f"After **{cfg['claims']['release_after_days']} days** without one, the claim is released" in text


@pytest.mark.parametrize("days,action", [(9, None), (10, "ping"), (13, "ping"), (14, "release"), (30, "release")])
def test_reminder_then_release(api, cfg, days, action):
    claimed(api, days)
    run(api, cfg).stale()
    said = " ".join(api.said(7))
    assert (bot_mod.marker("ping", "alice") in said) is (action == "ping")
    assert (("unassign", 7, "alice") in api.log) is (action == "release")
    if action == "release":
        assert ("status", "ITEM7", "Ready") in api.log


def test_one_reminder_per_claim(api, cfg):
    claimed(api, 10)
    run(api, cfg).stale()
    run(api, cfg).stale()
    assert len([b for b in api.said(7) if bot_mod.marker("ping", "alice") in b]) == 1


def test_a_linked_pull_request_keeps_the_claim(api, cfg):
    claimed(api, 30)
    api.linked[7] = ["alice"]
    run(api, cfg).stale()
    assert api.log == []


@pytest.mark.parametrize("author,text,kept", [
    ("alice", "Closes #7", True),              # PR into dev: GitHub makes no link, the mention counts
    ("alice", "Refs #7", True),                # the issue stays open after the merge; the claim is still worked on
    ("alice", "Fixes #7", True),
    ("alice", "Resolves #7", True),
    ("alice", "docs: resync (issue #7)", True),
    ("bob", "Closes #7", False),               # someone else's PR does not keep alice's claim
    ("alice", "Closes #70", False),            # another issue
    ("alice", "see inferstep/ATLAS#7", False),  # a qualified ref is not taken for this repo's #7
])
def test_an_open_pull_request_that_names_the_issue_keeps_the_claim(api, cfg, author, text, kept):
    claimed(api, 30)
    api.pulls = [{"number": 246, "title": "docs(zh-cn): resync", "body": text, "labels": [],
                  "author_association": "CONTRIBUTOR", "created_at": stamp(2),
                  "user": {"login": author, "type": "User"}}]
    run(api, cfg).stale()
    assert (("unassign", 7, "alice") in api.log) is (not kept)


def test_a_claim_with_a_draft_pull_request_into_dev_gets_no_reminder_and_no_release(api, cfg):
    # The claim, a draft pull request into dev 13 hours later, and the daily run 15 days after the claim.
    claimed(api, 15)
    api.pulls = [{"number": 272, "title": "docs(zh-cn): translate the page", "body": "Closes #7", "labels": [],
                  "draft": True, "base": {"ref": "dev"}, "author_association": "CONTRIBUTOR",
                  "created_at": stamp(15 - 13 / 24), "user": {"login": "alice", "type": "User"}}]
    run(api, cfg).stale()
    assert api.log == []
    api.pulls = []
    run(api, cfg).stale()
    assert ("unassign", 7, "alice") in api.log


@pytest.mark.parametrize("assigned_days_ago,action", [(3, None), (9, None), (10, "ping"), (13, "ping"), (14, "release")])
def test_a_hand_assignment_after_the_claim_starts_the_count_again(api, cfg, assigned_days_ago, action):
    # Claimed 30 days ago and reminded on day 10; a maintainer assigned the claimant again later.
    claimed(api, 30)
    api.threads[7].append({"user": {"login": BOT, "type": "Bot"}, "body": bot_mod.marker("ping", "alice"),
                           "created_at": stamp(20)})
    api.assigned[(7, "alice")] = stamp(assigned_days_ago)
    run(api, cfg).stale()
    said = " ".join(api.said(7))
    assert (bot_mod.marker("ping", "alice") in said) is (action == "ping")
    assert (("unassign", 7, "alice") in api.log) is (action == "release")


def test_an_assignment_older_than_the_claim_does_not_move_the_count_back(api, cfg):
    claimed(api, 10)
    api.assigned[(7, "alice")] = stamp(40)
    run(api, cfg).stale()
    assert bot_mod.marker("ping", "alice") in " ".join(api.said(7))


def test_the_events_are_not_asked_for_a_claim_that_is_young_or_has_a_pull_request(api, cfg):
    asked = []
    api.assigned_at = lambda n, login: asked.append((n, login))
    claimed(api, 9)
    run(api, cfg).stale()
    claimed(api, 30)
    api.pulls = [{"number": 9, "title": "t", "body": "Refs #7", "labels": [], "user": {"login": "alice", "type": "User"}}]
    run(api, cfg).stale()
    assert asked == []
    assert api.log == []


class Recorded(bot_mod.API):
    """The real API class with the network replaced: it records each path and answers from a table."""

    def __init__(self, answers):
        super().__init__("token", "inferstep/ATLAS")
        self.answers, self.paths = answers, []

    def _call(self, method, path, body=None, mutate=None):
        self.paths.append((method, path))
        answer = self.answers.get(path, self.answers.get(path.split("?")[0], []))
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_only_open_pull_requests_are_asked_for():
    api = Recorded({"/repos/inferstep/ATLAS/pulls": [{"number": 272}]})
    assert api.open_pulls() == [{"number": 272}]
    assert api.paths == [("GET", "/repos/inferstep/ATLAS/pulls?state=open&per_page=100&page=1")]


def test_the_newest_assignment_of_that_person_is_read_from_the_issues_events():
    events = [{"event": "assigned", "assignee": {"login": "alice"}, "created_at": "2026-09-29T08:00:00Z"},
              {"event": "unassigned", "assignee": {"login": "alice"}, "created_at": "2026-10-06T06:00:00Z"},
              {"event": "assigned", "assignee": {"login": "alice"}, "created_at": "2026-10-06T15:00:00Z"},
              {"event": "unassigned", "assignee": {"login": "alice"}, "created_at": "2026-10-07T08:00:00Z"},
              {"event": "assigned", "assignee": {"login": "bob"}, "created_at": "2026-10-07T09:00:00Z"},
              {"event": "labeled", "created_at": "2026-10-07T10:00:00Z"}]
    api = Recorded({"/repos/inferstep/ATLAS/issues/253/events": events})
    assert api.assigned_at(253, "alice") == "2026-10-06T15:00:00Z"
    assert api.assigned_at(253, "carol") is None
    assert api.paths[0] == ("GET", "/repos/inferstep/ATLAS/issues/253/events?per_page=100&page=1")


@pytest.mark.parametrize("thread", [
    pytest.param([], id="assigned-by-hand"),
    pytest.param([{"user": {"login": "mallory", "type": "User"}, "body": bot_mod.marker("claim", "alice"), "created_at": stamp(30)}],
                 id="a-claim-mark-that-another-person-wrote"),
    pytest.param([{"user": {"login": BOT, "type": "Bot"}, "body": bot_mod.marker("not-alone-claim", "alice"), "created_at": stamp(40)},
                  {"user": {"login": BOT, "type": "Bot"}, "body": bot_mod.marker("not-alone-unclaim", "alice"), "created_at": stamp(40)}],
                 id="only-the-bot-answers-about-the-form-of-a-command"),
])
def test_an_assignment_with_no_claim_of_the_bot_is_never_released(api, cfg, thread):
    api.issues[7]["assignees"] = ["alice"]
    api.cards[7]["status"] = "In Progress"
    api.threads[7] = thread
    run(api, cfg).stale()
    assert api.log == []


# --- hourly sync ------------------------------------------------------------


def test_ready_and_blocked_are_mirrored_to_labels(api, cfg):
    api.issues[8] = {"state": "open", "assignees": [], "labels": ["status/ready"], "type": None, "title": "t"}
    api.cards[8] = {"id": "ITEM8", "status": "Blocked", "shepherd": ""}
    api.issues[9] = {"state": "closed", "assignees": [], "labels": ["status/blocked"], "type": None, "title": "t"}
    api.cards[9] = {"id": "ITEM9", "status": "Blocked", "shepherd": ""}
    run(api, cfg).sync()
    assert ("add_labels", 7, ("status/ready",)) in api.log
    assert ("add_labels", 8, ("status/blocked",)) in api.log
    assert ("remove_label", 8, "status/ready") in api.log
    assert ("remove_label", 9, "status/blocked") in api.log


def test_area_labels_from_changed_paths(api, cfg):
    api.cards.clear()
    api.pulls = [{"number": 40, "labels": [{"name": "area/tui"}], "author_association": "CONTRIBUTOR",
                  "created_at": stamp(1), "user": {"login": "bob"}, "base": {"sha": "d" * 40}}]
    api.files[40] = ["services/proxy/internal/turnpolicy/intent.go", "clients/tui/main.go", "docs/SETUP.md", "deploy/compose/docker-compose.rocm.yml"]
    run(api, cfg).sync()
    assert api.log[0] == ("add_labels", 40, ("area/docs", "area/install", "area/proxy"))


# --- the size label and the risk label of a pull request ---------------------------------------------------------


def pull(number, login="bob", assoc="CONTRIBUTOR", labels=(), user_type="User"):
    return {"number": number, "labels": [{"name": name} for name in labels], "author_association": assoc,
            "created_at": stamp(30), "user": {"login": login, "type": user_type}, "base": {"sha": "d" * 40}}


def label_calls(api, number):
    return [entry for entry in api.log if entry[0] in ("add_labels", "remove_label") and entry[1] == number]


def test_labels_use_each_target_commit_once_and_never_the_contribution_head(api, cfg, monkeypatch):
    api.cards.clear()
    with open(bot_mod.CONFIG_PATH, encoding="utf-8") as fh:
        dev_text = fh.read()
    main_text = dev_text.replace("services/proxy/internal/turnpolicy/*", "proxy/agent.go")
    main_text = main_text.replace("services/proxy/", "proxy/")
    dev_commit, main_commit = "d" * 40, "a" * 40
    config_path = "/repos/inferstep/ATLAS/contents/.github/atlas-bot.yml"
    recorded = Recorded({
        f"{config_path}?ref={dev_commit}": {
            "encoding": "base64", "content": base64.b64encode(dev_text.encode()).decode()},
        f"{config_path}?ref={main_commit}": {
            "encoding": "base64", "content": base64.b64encode(main_text.encode()).decode()},
    })
    monkeypatch.setattr(api, "config_at", recorded.config_at)
    api.pulls = [pull(61), pull(62), pull(63)]
    api.pulls[0]["base"] = {"ref": "dev", "sha": dev_commit}
    api.pulls[1]["base"] = {"ref": "main", "sha": main_commit}
    for pr in api.pulls:
        pr["head"] = {"ref": "dev", "sha": "f" * 40, "repo": {"full_name": "contributor/ATLAS"}}
    api.files = {61: [("services/proxy/internal/turnpolicy/intent.go", 2, 1)], 62: [("proxy/agent.go", 2, 1)],
                 63: [("services/proxy/utility.go", 60, 0)]}
    api.counts["is:pr is:merged author:bob"] = 2
    cfg.update(bot_mod.parse_config(main_text))
    # Local size settings must not replace target settings either.
    cfg["pull_requests"]["sizes"]["M"] = 1

    run(api, cfg).sync()

    assert label_calls(api, 61) == [
        ("add_labels", 61, ("area/proxy",)), ("add_labels", 61, ("risk:high", "size/S"))]
    assert label_calls(api, 62) == [
        ("add_labels", 62, ("area/proxy",)), ("add_labels", 62, ("risk:high", "size/S"))]
    assert label_calls(api, 63) == [
        ("add_labels", 63, ("area/proxy",)), ("add_labels", 63, ("size/S",))]
    assert recorded.paths == [
        ("GET", f"{config_path}?ref={dev_commit}"), ("GET", f"{config_path}?ref={main_commit}")]


@pytest.mark.parametrize("answer, reason", [
    pytest.param(RuntimeError("HTTP 404"), "HTTP 404", id="read-failure"),
    pytest.param({"encoding": "base64", "content": base64.b64encode(b"not a mapping").decode()},
                 "cannot read line", id="invalid-settings"),
    pytest.param({"encoding": "none", "content": ""}, "expected base64", id="missing-file-content"),
])
def test_a_target_settings_failure_is_reported_after_the_other_sync_work_finishes(
    api, cfg, monkeypatch, answer, reason,
):
    api.cards.clear()
    commit, dev_commit = "a" * 40, "d" * 40
    api.pulls = [pull(64, assoc="FIRST_TIME_CONTRIBUTOR"), pull(66), pull(65)]
    api.pulls[0]["base"] = {"ref": "main", "sha": commit}
    api.pulls[0]["created_at"] = stamp(1)
    api.pulls[2]["base"] = {"ref": "main", "sha": commit}
    api.files = {64: [("services/proxy/internal/turnpolicy/intent.go", 2, 1)],
                 65: [("services/proxy/internal/turnpolicy/intent.go", 2, 1)],
                 66: [("services/proxy/internal/turnpolicy/intent.go", 2, 1)]}
    api.counts["is:pr is:merged author:bob"] = 2
    api.commits = [{"sha": "c" * 40, "message": "Closes #7"}]
    path = "/repos/inferstep/ATLAS/contents/.github/atlas-bot.yml"
    with open(bot_mod.CONFIG_PATH, encoding="utf-8") as fh:
        dev_text = fh.read()
    recorded = Recorded({
        f"{path}?ref={commit}": answer,
        f"{path}?ref={dev_commit}": {
            "encoding": "base64", "content": base64.b64encode(dev_text.encode()).decode()},
    })
    monkeypatch.setattr(api, "config_at", recorded.config_at)

    with pytest.raises(RuntimeError, match=reason) as error:
        run(api, cfg).sync()

    report = str(error.value)
    assert f"Pull request #64: Cannot read .github/atlas-bot.yml at inferstep/ATLAS@{commit}:" in report
    assert f"Pull request #65: Cannot read .github/atlas-bot.yml at inferstep/ATLAS@{commit}:" in report
    assert recorded.paths == [("GET", f"{path}?ref={commit}"), ("GET", f"{path}?ref={dev_commit}")]
    assert label_calls(api, 64) == []
    assert label_calls(api, 65) == []
    assert label_calls(api, 66) == [
        ("add_labels", 66, ("area/proxy",)), ("add_labels", 66, ("risk:high", "size/S"))]
    assert api.issues[7]["state"] == "closed"
    assert "first pull request" in api.said(64)[0]


@pytest.mark.parametrize("files, labels", [
    pytest.param([("services/proxy/x.go", 99, 0)], ("size/S",), id="99-lines-are-S"),
    pytest.param([("services/proxy/x.go", 60, 40)], ("size/M",), id="100-added-and-removed-lines-are-M"),
    pytest.param([("services/proxy/x.go", 1, 0), ("go.sum", 5000, 5000)], ("size/S",), id="a-lock-file-does-not-count"),
    pytest.param([("services/proxy/x.go", 9, 0), ("services/proxy/x_test.go", 900, 0), ("docs/a.md", 900, 0)], ("size/S",),
                 id="tests-and-documents-do-not-count-and-are-not-high-risk"),
    pytest.param([(".github/workflows/test.yml", 30, 30)], ("size/S",), id="a-workflow-is-not-high-risk"),
    pytest.param([("services/proxy/internal/turnpolicy/intent.go", 2, 1)], ("risk:high", "size/S"), id="a-core-path-is-high-risk"),
    pytest.param([("services/proxy/x.go", 300, 100)], ("risk:high", "size/L"), id="400-lines-are-L-and-high-risk"),
])
def test_the_size_label_and_the_risk_label_follow_the_changed_lines_and_paths(api, cfg, files, labels):
    api.cards.clear()
    # The pull request has its area labels already, so the bot sets only the size label and the risk label.
    api.pulls = [pull(51, labels=["area/proxy", "area/ci", "area/docs"])]
    api.files[51] = files
    api.counts["is:pr is:merged author:bob"] = 1
    run(api, cfg).sync()
    assert label_calls(api, 51) == [("add_labels", 51, labels)]


@pytest.mark.parametrize("assoc, user_type, merged, high", [
    ("NONE", "User", 0, True), ("FIRST_TIME_CONTRIBUTOR", "User", 0, True), ("CONTRIBUTOR", "User", 0, True),
    ("NONE", "User", 1, False), ("CONTRIBUTOR", "User", 4, False),
    ("OWNER", "User", 0, False), ("MEMBER", "User", 0, False), ("NONE", "Bot", 0, False),
])
def test_a_pull_request_of_an_author_with_no_merged_one_gets_the_risk_label(api, cfg, assoc, user_type, merged, high):
    api.cards.clear()
    api.pulls = [pull(53, login="ann", assoc=assoc, labels=["area/docs"], user_type=user_type)]
    api.files[53] = [("docs/a.md", 3, 0)]
    api.counts["is:pr is:merged author:ann"] = merged
    run(api, cfg).sync()
    assert label_calls(api, 53) == [("add_labels", 53, ("risk:high", "size/S") if high else ("size/S",))]


def test_labels_that_no_longer_hold_are_taken_off_and_the_right_ones_are_left_alone(api, cfg):
    api.cards.clear()
    api.pulls = [pull(54, labels=["area/docs", "size/L", "risk:high", "status/ready"]),
                 pull(55, labels=["area/proxy", "size/S", "risk:high"])]
    api.files[54] = [("docs/a.md", 10, 0)]
    api.files[55] = [("services/proxy/internal/turnpolicy/intent.go", 10, 0)]
    api.counts["is:pr is:merged author:bob"] = 2
    run(api, cfg).sync()
    assert label_calls(api, 54) == [("add_labels", 54, ("size/S",)), ("remove_label", 54, "risk:high"), ("remove_label", 54, "size/L")]
    assert label_calls(api, 55) == []


def test_without_the_settings_of_the_labels_the_bot_sets_none(api, cfg):
    api.cards.clear()
    api.pulls = [pull(56, labels=["area/proxy"])]
    api.files[56] = [("services/proxy/internal/turnpolicy/intent.go", 900, 0)]
    del api.configs["d" * 40]["pull_requests"]
    run(api, cfg).sync()
    assert label_calls(api, 56) == []


def test_first_pull_requests_are_welcomed_once(api, cfg):
    api.cards.clear()
    api.pulls = [{"number": 41, "labels": [], "author_association": "FIRST_TIME_CONTRIBUTOR",
                  "created_at": stamp(1), "user": {"login": "newbie"}, "base": {"sha": "d" * 40}},
                 {"number": 42, "labels": [], "author_association": "FIRST_TIME_CONTRIBUTOR",
                  "created_at": stamp(30), "user": {"login": "old"}, "base": {"sha": "d" * 40}}]
    run(api, cfg).sync()
    run(api, cfg).sync()
    assert len(api.said(41)) == 1
    assert "first pull request" in api.said(41)[0]
    assert api.said(42) == []


@pytest.mark.parametrize("assoc,prs,user_type,welcomed", [
    ("NONE", 1, "User", True),          # first PR, association not reported as first-time
    ("CONTRIBUTOR", 1, "User", False),  # has contributed before
    ("NONE", 3, "User", False),         # returning author
    ("MEMBER", 1, "User", False),
    ("COLLABORATOR", 1, "User", False),
    ("NONE", 1, "Bot", False),          # Dependabot and other apps
])
def test_first_pr_is_found_by_counting_the_authors_prs(api, cfg, assoc, prs, user_type, welcomed):
    api.cards.clear()
    api.pulls = [{"number": 43, "labels": [], "author_association": assoc,
                  "created_at": stamp(1), "user": {"login": "newbie", "type": user_type}, "base": {"sha": "d" * 40}}]
    api.counts["is:pr author:newbie"] = prs
    run(api, cfg).sync()
    assert bool(api.said(43)) is welcomed


# --- welcome and RFC links --------------------------------------------------


def test_first_issue_is_welcomed(api, cfg):
    api.counts["is:issue author:newbie"] = 1
    run(api, cfg).welcome({"issue": {"number": 7, "user": {"login": "newbie", "type": "User"}, "author_association": "NONE"}})
    assert "first issue" in api.said(7)[0]


@pytest.mark.parametrize("count,assoc", [(2, "NONE"), (1, "MEMBER"), (1, "COLLABORATOR")])
def test_returning_authors_and_members_are_not_welcomed(api, cfg, count, assoc):
    api.counts["is:issue author:newbie"] = count
    run(api, cfg).welcome({"issue": {"number": 7, "user": {"login": "newbie", "type": "User"}, "author_association": assoc}})
    assert api.said(7) == []


def test_keywords_drop_short_and_common_words():
    assert bot_mod.keywords("Add support for ROCm multi-GPU inference with llama.cpp") == \
        ["multi-gpu", "inference", "llama.cpp", "rocm"]


def test_rfc_links_related_open_rfcs_and_epics(api, cfg):
    api.issues[50] = {"state": "open", "assignees": [], "labels": [], "type": {"name": "RFC"},
                      "title": "Multi-GPU inference for larger models"}
    words = bot_mod.keywords(api.issues[50]["title"])
    q = " OR ".join(words)
    api.results[f'is:issue is:open type:"RFC" in:title {q}'] = [
        {"number": 50, "title": "Multi-GPU inference for larger models", "assignees": []},
        {"number": 34, "title": "Multi-GPU for larger models", "assignees": [{"login": "maint"}]}]
    api.results[f'is:issue is:open type:"Epic" in:title {q}'] = [
        {"number": 12, "title": "Unrelated epic", "assignees": []}]
    run(api, cfg).rfc_dedupe({"issue": {"number": 50}})
    reply = api.said(50)[0]
    assert "#34" in reply
    assert "@maint" in reply
    assert "#50" not in reply
    assert "#12" not in reply


@pytest.mark.parametrize("kind, linked", [("RFC", True), ("Bug", False), ("Task", False), (None, False)])
def test_rfc_links_only_for_rfcs_and_features(api, cfg, kind, linked):
    api.issues[50] = {"state": "open", "assignees": [], "labels": [],
                      "type": {"name": kind} if kind else None, "title": "Multi-GPU inference"}
    # An open RFC with the same words. The row of the RFC shows that the bot finds it, so in the other rows only
    # the type of the new issue keeps the bot from linking it.
    api.results['is:issue is:open type:"RFC" in:title multi-gpu OR inference'] = [
        {"number": 34, "title": "Multi-GPU inference", "assignees": []}]
    run(api, cfg).rfc_dedupe({"issue": {"number": 50}})
    assert bool(api.said(50)) is linked


# --- close issues whose fix reached dev --------------------------------------


def closed(api):
    return [n for (kind, n, *_rest) in api.log if kind == "close"]


def test_a_commit_on_dev_closes_the_issue_it_names(api, cfg):
    api.commits = [{"sha": "d834340abc", "message": "fix(proxy): x\n\nCloses #7"}]
    run(api, cfg).sync()
    assert closed(api) == [7]
    assert "Fixed on `dev` in d834340" in api.said(7)[0]


def test_a_merged_pull_request_closes_the_issue_it_names(api, cfg):
    api.merged = [{"number": 246, "body": "Fixes #7\n\n## What changed"}]
    run(api, cfg).sync()
    assert closed(api) == [7]
    assert "in #246" in api.said(7)[0]


def test_closing_twice_is_one_comment_and_one_close(api, cfg):
    api.commits = [{"sha": "aaaaaaa1", "message": "Closes #7"}, {"sha": "bbbbbbb2", "message": "resolves: #7"}]
    run(api, cfg).sync()
    run(api, cfg).sync()
    assert closed(api) == [7]
    assert len(api.said(7)) == 1


def test_the_commit_that_quotes_the_closing_line_of_another_change_closes_only_its_own_issue(api, cfg):
    # The message of the commit on dev that showed the fault, as it is. Its own closing line names 401. A sentence
    # further down quotes the closing line of another pull request, which names 253.
    path = os.path.join(ROOT, "tests", "fixtures", "commit_message_with_a_quoted_closing_line.txt")
    with open(path, encoding="utf-8") as fh:
        message = fh.read()
    assert "\nCloses #401\n" in message
    assert "with `Closes #253`, was opened" in message
    api.issues[401] = {"state": "open", "assignees": [], "labels": [], "type": None, "title": "t"}
    api.issues[253] = {"state": "open", "assignees": [], "labels": [], "type": None, "title": "t"}
    api.commits = [{"sha": "c445002d11", "message": message}]
    # GitHub gives the text of a pull request with the line ends of a web form.
    api.merged = [{"number": 405, "body": message.split("\n", 2)[2].replace("\n", "\r\n")}]
    run(api, cfg).sync()
    assert closed(api) == [401]
    assert api.said(253) == []
    assert api.issues[253]["state"] == "open"


@pytest.mark.parametrize("text", [
    "This closes #7 for good.",
    "The pull request #272, with Closes #7 in its text, was opened later.",
    "with `Closes #7`, was opened 13 hours later",
    "`Closes #7`",
    "`Closes` #7",
    "Closes `#7`",
    "`x` Closes #7",
    "``Closes #7",
    "Closes #8 `x` #7",
    "> Closes #7",
    "- Closes #7",
    "<!-- Closes #7 -->",
    "```\nCloses #7\n```",
    "~~~\nCloses #7\n~~~",
    "  ```text\n  Closes #7\n  ```",
    "```\nCloses #7",
    "Refs #7",
    "Not closed: #7",
    "see (#7)",
    "Prefixes #7",
    "closes#7",
])
def test_a_text_with_no_closing_line_outside_code_closes_nothing(api, cfg, text):
    assert 7 not in bot_mod.closed_by(text)
    api.commits = [{"sha": "eeeeeee5", "message": f"fix(proxy): x\n\n{text}\n"}]
    api.merged = [{"number": 246, "body": f"## What changed\r\n\r\n{text}\r\n"}]
    run(api, cfg).sync()
    assert 7 not in closed(api)
    assert api.said(7) == []


@pytest.mark.parametrize("text, numbers", [
    ("Closes #7", [7]),
    ("closes #7", [7]),
    ("Fixes: #7", [7]),
    ("Resolved #7", [7]),
    ("   Closes #7", [7]),
    ("\tCloses #7", [7]),
    ("Closes #7.", [7]),
    ("Closes #7, following the decisions of the review", [7]),
    ("Closes #7, closes #8", [7, 8]),
    ("Fixes #7 and resolves #8", [7, 8]),
    ("Closes #7, #8", [7]),
    ("Closes #7; the other pull request said Closes #8", [7]),
    ("Closes #7 and the text `Closes #8` of another pull request", [7]),
    ("```\nCloses #8\n```\nCloses #7", [7]),
    ("Closes #7\r\n\r\n## What changed", [7]),
    ("the first line\n\nCloses #7\nCloses #8\n", [7, 8]),
], ids=str)
def test_a_closing_line_closes_the_issues_it_names(api, cfg, text, numbers):
    assert bot_mod.closed_by(text) == numbers
    api.issues[8] = {"state": "open", "assignees": [], "labels": [], "type": None, "title": "t"}
    api.commits = [{"sha": "fffffff6", "message": text}]
    run(api, cfg).sync()
    assert closed(api) == numbers


def test_a_text_that_is_not_there_closes_nothing():
    assert bot_mod.closed_by(None) == []
    assert bot_mod.closed_by("") == []


def test_pull_requests_closed_and_missing_issues_are_skipped(api, cfg):
    api.issues[8] = {"state": "closed", "assignees": [], "labels": [], "type": None, "title": "t"}
    api.issues[9] = {"state": "open", "assignees": [], "labels": [], "type": None, "title": "t",
                     "pull_request": {}}
    api.commits = [{"sha": "ddddddd4", "message": "Closes #8, closes #9, closes #999"}]
    run(api, cfg).sync()
    assert closed(api) == []
    assert api.said(8) == api.said(9) == []


# --- the rights of each workflow's token -------------------------------------

# What each call of the bot asks GitHub for: the right, and how far. A search
# gives only what the token may read, so a search for pull requests needs the
# right to read them. A call that is not here fails the test below.
RIGHT_OF = {
    "issue": ("issues", "read"), "comments": ("issues", "read"), "assigned_at": ("issues", "read"),
    "comment": ("issues", "write"), "assign": ("issues", "write"), "unassign": ("issues", "write"),
    "add_labels": ("issues", "write"), "remove_label": ("issues", "write"), "close_issue": ("issues", "write"),
    "open_pulls": ("pull-requests", "read"), "pull_files": ("pull-requests", "read"), "pull_changes": ("pull-requests", "read"),
    "merged_pulls": ("pull-requests", "read"), "linked_open_pr_authors": ("pull-requests", "read"),
    "branch_commits": ("contents", "read"), "config_at": ("contents", "read"),
    "item": ("organization-projects", "read"), "items": ("organization-projects", "read"),
    "set_status": ("organization-projects", "write"),
}
SEARCH_FOR = {"is:pr": ("pull-requests", "read"), "is:issue": ("issues", "read")}
SCRIPT = os.path.join(ROOT, "scripts", "bot", "atlas_bot.py")


def asked_by(command, source=None):
    """Every right that a command of the bot needs, read from its code: the calls to GitHub of its method and of the
    methods that it calls."""
    with open(SCRIPT, encoding="utf-8") as fh:
        tree = ast.parse(source or fh.read())
    (bot,) = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Bot"]
    methods = {node.name: node for node in bot.body if isinstance(node, ast.FunctionDef)}
    needs, seen, todo = set(), set(), [command.replace("-", "_")]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for node in ast.walk(methods[name]):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            on = node.func.value
            if isinstance(on, ast.Name) and on.id == "self" and node.func.attr in methods:
                todo.append(node.func.attr)
            elif isinstance(on, ast.Attribute) and on.attr == "api":
                call = node.func.attr
                if call in ("search", "search_count"):
                    first = node.args[0]
                    start = first.values[0] if isinstance(first, ast.JoinedStr) else first
                    kind = start.value.split()[0]
                    assert kind in SEARCH_FOR, f"`{name}` searches for `{kind}...`, and this test cannot tell which right that needs"
                    needs.add(SEARCH_FOR[kind])
                else:
                    assert call in RIGHT_OF, f"`{name}` calls `api.{call}`, which has no entry in RIGHT_OF: add it with the right it needs"
                    needs.add(RIGHT_OF[call])
    return needs


def bot_workflows():
    """Each bot workflow: the rights of its token, and the commands of the bot that it runs."""
    found = {}
    for path in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "bot-*.yml"))):
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        steps = [step for job in yaml.safe_load(text)["jobs"].values() for step in job["steps"]]
        (token,) = [step["with"] for step in steps if step.get("uses", "").startswith("actions/create-github-app-token@")]
        rights = {name[len("permission-"):]: level for name, level in token.items() if name.startswith("permission-")}
        found[os.path.basename(path)] = (rights, re.findall(r"atlas_bot\.py ([a-z-]+)", text))
    return found


def not_covered(rights, needs):
    return sorted(f"{right}: {level}" for right, level in needs
                  if rights.get(right) != "write" and not (level == "read" and rights.get(right) == "read"))


def test_the_token_of_each_bot_workflow_has_every_right_that_its_commands_ask_github_for():
    workflows = bot_workflows()
    assert sorted(workflows) == ["bot-claim.yml", "bot-new-issue.yml", "bot-stale-claims.yml", "bot-sync.yml"]
    assert sorted(command for _rights, commands in workflows.values() for command in commands) == [
        "claim", "rfc-dedupe", "stale", "sync", "welcome"]
    for name, (rights, commands) in workflows.items():
        for command in commands:
            missing = not_covered(rights, asked_by(command))
            assert not missing, (f"{name}: the command `{command}` asks GitHub for {', '.join(missing)}, and the token of the "
                                 "workflow does not have it. A search then gives 0 with no error. Fix: add "
                                 "`permission-<right>: <level>` to the token step of that workflow.")


def test_the_token_of_each_bot_workflow_has_no_right_that_none_of_its_commands_asks_for():
    for name, (rights, commands) in bot_workflows().items():
        needed = {right for command in commands for right, _level in asked_by(command)}
        assert set(rights) <= needed, f"{name}: the token has {sorted(set(rights) - needed)}, and no command of it asks for that"


def test_the_claim_command_needs_the_right_to_read_pull_requests_and_its_workflow_gives_it():
    assert ("pull-requests", "read") in asked_by("claim")
    rights, _commands = bot_workflows()["bot-claim.yml"]
    assert rights == {"issues": "write", "pull-requests": "read", "organization-projects": "write"}


def test_sync_checks_out_trusted_dev_with_the_existing_credential_restrictions():
    with open(os.path.join(ROOT, ".github", "workflows", "bot-sync.yml"), encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)
    assert workflow[True] == {
        "schedule": [{"cron": "41 * * * *"}],
        "workflow_dispatch": {"inputs": {"dry_run": {
            "description": "Print what would change, change nothing", "type": "boolean", "default": True}}},
    }
    assert workflow["permissions"] == {}
    job = workflow["jobs"]["sync"]
    assert job["if"] == "github.repository == 'inferstep/ATLAS'"
    steps = job["steps"]
    (checkout,) = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
    assert checkout["with"] == {
        "ref": "dev", "persist-credentials": False,
        "sparse-checkout": "scripts/bot\n.github/atlas-bot.yml\n", "sparse-checkout-cone-mode": False,
    }
    rights, commands = bot_workflows()["bot-sync.yml"]
    assert commands == ["sync"]
    assert rights == {
        "issues": "write", "pull-requests": "write", "organization-projects": "read", "contents": "read"}


@pytest.mark.parametrize("rights, needs, missing", [
    pytest.param({"issues": "write"}, {("issues", "read"), ("issues", "write")}, [], id="write-covers-read-and-write"),
    pytest.param({"issues": "read"}, {("issues", "write")}, ["issues: write"], id="read-does-not-cover-write"),
    pytest.param({"issues": "write"}, {("pull-requests", "read")}, ["pull-requests: read"], id="one-right-does-not-cover-another"),
    pytest.param({"pull-requests": "write"}, {("pull-requests", "read")}, [], id="write-covers-read"),
    pytest.param({}, {("contents", "read"), ("issues", "read")}, ["contents: read", "issues: read"], id="no-right-covers-nothing"),
])
def test_a_right_to_write_covers_reading_and_nothing_else_stands_in_for_a_right(rights, needs, missing):
    assert not_covered(rights, needs) == missing


def test_a_call_that_the_table_does_not_know_and_a_search_of_another_kind_fail_the_reading():
    with open(SCRIPT, encoding="utf-8") as fh:
        source = fh.read()
    new_call = source.replace("        issue = event[\"issue\"]\n        user = issue[\"user\"]\n",
                              "        issue = event[\"issue\"]\n        user = issue[\"user\"]\n        self.api.teams()\n", 1)
    assert new_call != source
    with pytest.raises(AssertionError, match="calls `api.teams`, which has no entry in RIGHT_OF"):
        asked_by("welcome", new_call)
    other_search = source.replace('self.api.search_count(f"is:issue author:', 'self.api.search_count(f"org:inferstep author:', 1)
    assert other_search != source
    with pytest.raises(AssertionError, match="searches for `org:inferstep...`"):
        asked_by("welcome", other_search)
    asks_for_pulls = source.replace("        issue = event[\"issue\"]\n        user = issue[\"user\"]\n",
                                    "        issue = event[\"issue\"]\n        user = issue[\"user\"]\n        self.api.open_pulls()\n", 1)
    assert ("pull-requests", "read") in asked_by("welcome", asks_for_pulls)
    assert ("pull-requests", "read") not in asked_by("welcome")
