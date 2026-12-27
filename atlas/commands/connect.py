"""Connect a coding client to the ATLAS endpoint.

`atlas connect <client>` prints the ATLAS provider entry for the user
configuration file of the client, and writes nothing. --write puts the entry
into that file, and --remove takes it out. Both show the change, ask for "yes",
keep a private backup of the file and change only the bytes of the ATLAS
members. The entry refers to the key file, so no output and no client file holds
the key. The entry holds the context limit that the endpoint serves, so the
endpoint must run, except for --remove. The client profile names the file, its
keys and the entry, so this module names no client.
"""

import argparse
import collections
import copy
import http.client
import json
import os
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from atlas import compose, endpoint_key
from atlas.checkout import checkout_root

PROFILES = Path("services", "proxy", "profiles", "clients")
# The placeholders in the templates of a profile.
BASE_URL, KEY_PATH, MODEL_ID = "<base-url>", "<key-path>", "<model-id>"
CONTEXT_LIMIT = "<context-limit>"
LOGS_COMMAND = "atlas compose --profile endpoint logs atlas-endpoint llama-server"
# The endpoint asks the engine two questions for the model list, with 5 s for each.
REPLY_TIMEOUT_S = 15
# The global opener sends the service token, and a proxy of the environment would see the client key.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
JSON_WHITESPACE = " \t\n\r"
DECODER = json.JSONDecoder()

# The ATLAS entry and the default model value, filled in for this install.
Block = collections.namedtuple("Block", "entry model")
# The configuration file as it is: no bytes, no text and empty data when it does not exist.
ConfigFile = collections.namedtuple("ConfigFile", "raw text data mode")
# One change to the file. None as old or new means that the member is absent.
# A separate change (the default model) has a question of its own.
Change = collections.namedtuple("Change", "path old new separate")
# A member of a JSON object in the text. The gap is the whitespace between the
# "{" or "," before the member and its key.
Member = collections.namedtuple("Member", "key gap_start key_start value_start value_end")


class Stop(Exception):
    """The command cannot go on. The message names the reason or the fix."""


class NoAnswer(Stop):
    """The endpoint does not answer."""


class Refusal(Stop):
    """ATLAS cannot edit the file without a risk to the other settings in it."""


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    root = checkout_root(os.getcwd())
    profile = destination = block = None
    if root is None:
        print("Run `atlas connect` from your ATLAS installation. Run `atlas init` to make one.", file=sys.stderr)
        return 1
    try:
        profile = _profile(root, args.client)
        destination = _destination(profile)
        if args.remove:
            _remove(args, root, profile, destination)
            return 0
        values = connection_values(root)
        served_limit = context_limit(values, endpoint_key.read_key(endpoint_key.key_path(root)))
        block = _block(profile, {**values, CONTEXT_LIMIT: served_limit})
        if args.write:
            _write(args, root, profile, destination, block)
        else:
            _print_block(args, profile, destination, block)
        return 0
    except Refusal as refusal:
        print(f"ATLAS did not change {destination}. {refusal}", file=sys.stderr)
        if block is not None:
            _print_block(args, profile, destination, block)
        return 1
    except (Stop, OSError) as error:
        print(f"atlas connect: {error}", file=sys.stderr)
        return 1


def _parser():
    parser = argparse.ArgumentParser(prog="atlas connect", description="Connect a coding client to the ATLAS endpoint.")
    parser.add_argument("client", help="the name of a client profile")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true",
                        help="put the ATLAS entry into the configuration file of the client")
    action.add_argument("--remove", action="store_true", help="take the ATLAS entry out of that file")
    parser.add_argument("--yes", action="store_true", help="make the change without a question")
    parser.add_argument("--set-default", action="store_true",
                        help="with --write --yes: also make ATLAS the default model of the client")
    parser.add_argument("--json", action="store_true", help="print one JSON object")
    return parser


def _profile(root, client):
    """The connection data of the client profile."""
    folder = Path(root) / PROFILES
    names = sorted(path.stem for path in folder.glob("*.json"))
    # Only a listed name selects a file, so a name with a path in it cannot.
    if client not in names:
        raise Stop(f"No client profile {client!r}. Known clients: {', '.join(names) or 'none'}.")
    return json.loads((folder / f"{client}.json").read_text(encoding="utf-8"))["connect"]


def _destination(profile):
    """The user configuration file of the client. It must be in the configuration directory of the user."""
    place = profile["config_directory"]
    base = os.environ.get(place["environment"], "")
    if not os.path.isabs(base):
        base = os.path.expanduser(place["default"])
    base = os.path.normpath(base)
    destination = os.path.normpath(os.path.join(base, place["subdirectory"], profile["config_file"]))
    # A profile is data, so a ".." in it must not move the file out of the configuration directory.
    if not destination.startswith(base + os.sep):
        raise Stop(f"The client profile names a file outside {base}.")
    return Path(destination)


def connection_values(root):
    """The value of each placeholder that the install gives. Names the fix when the install lacks one."""
    key = endpoint_key.key_path(root)
    try:
        endpoint_key.read_key(key)  # checks the key file; the key does not leave this call
    except FileNotFoundError:
        raise Stop(f"No endpoint key at {key}. Run `atlas key --new`.") from None
    except ValueError as error:
        raise Stop(str(error)) from None
    settings = compose.read_env_file(root)
    model = settings.get("ATLAS_MODEL_NAME")
    if not model:
        raise Stop(f"No ATLAS_MODEL_NAME in {Path(root, '.env')}. Run `atlas init`.")
    port = compose.service_port("proxy", values=settings)
    return {BASE_URL: f"http://127.0.0.1:{port}/v1", KEY_PATH: str(key), MODEL_ID: model}


def context_limit(values, key):
    """The context limit that the endpoint serves. Proves that the endpoint accepts the key."""
    request = urllib.request.Request(values[BASE_URL] + "/models", headers={"Authorization": f"Bearer {key}"})
    try:
        with OPENER.open(request, timeout=REPLY_TIMEOUT_S) as reply:
            limit = json.load(reply)["data"][0]["meta"]["n_ctx"]
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise Stop(f"The endpoint does not accept the key in {values[KEY_PATH]}. The endpoint reads "
                       "this file as the user ATLAS_PROXY_UID in .env. Set ATLAS_PROXY_UID to the owner of the "
                       f"file ({os.getuid()}), then run `atlas serve` again.") from None
        raise Stop(f"GET /v1/models gave HTTP {error.code}. To see the cause, run `{LOGS_COMMAND}`.") from None
    except (OSError, http.client.HTTPException):
        raise NoAnswer("Start ATLAS with atlas serve, then run this command again.") from None
    except (ValueError, LookupError, TypeError):
        limit = None
    if type(limit) is not int or limit <= 0:
        raise Stop(f"GET /v1/models gave no valid context limit. To see the cause, run `{LOGS_COMMAND}`.")
    return limit


def _block(profile, values):
    # A profile without a default model gives None: ATLAS cannot set the default model of that client.
    return Block(_filled(profile["entry"], values), _filled(profile.get("default_model"), values))


def _filled(template, values):
    """template with each placeholder in its keys and texts replaced by its value."""
    if isinstance(template, dict):
        return {_filled(key, values): _filled(value, values) for key, value in template.items()}
    if template == CONTEXT_LIMIT:  # a number, so it replaces the whole text
        return values[CONTEXT_LIMIT]
    if isinstance(template, str):
        for placeholder in (BASE_URL, KEY_PATH, MODEL_ID):
            template = template.replace(placeholder, values[placeholder])
    return template


def _print_block(args, profile, destination, block):
    entry_path, model_path = profile["entry_member"], profile.get("default_model_member")
    if args.json:
        print(json.dumps({"destination": str(destination), "block": _nested(entry_path, block.entry),
                          "default_model": _nested(model_path, block.model) if model_path else None},
                         ensure_ascii=False))
        return
    print(f"Configuration file: {destination}\n")
    print(f"1. Put this member into the object {_name(entry_path[:-1])}. Add the object if the file has none:\n")
    print(_member_text(entry_path[-1], block.entry, "\n") + "\n")
    if model_path:
        print(f"2. Optional: to make ATLAS the default model, set the member {_name(model_path)}:\n")
        print(_member_text(model_path[-1], block.model, "\n") + "\n")
    print(f"To let ATLAS make the change, run `atlas connect {args.client} --write`.")


def _write(args, root, profile, destination, block):
    current = _read(destination, profile)
    entry_path, model_path = profile["entry_member"], profile.get("default_model_member")
    old_entry = _get(current.data, entry_path, dict)
    old_model = _get(current.data, model_path, str) if model_path else None
    if args.set_default and not model_path and not args.json:
        print("ATLAS cannot set the default model of this client. Select the ATLAS model in the client.")
    changes = []
    if old_entry != block.entry:
        changes.append(Change(entry_path, old_entry, block.entry, separate=False))
    if old_model != block.model:
        changes.append(Change(model_path, old_model, block.model, separate=True))
    chosen, preview = _confirmed(args, profile, destination, current, changes, "The ATLAS entry is already current.")
    if not chosen:
        return
    new_text = _new_text(current, chosen)
    record = None
    if any(change.separate for change in chosen):
        record_path = _record_path(root, args.client)
        old_record = _load_record(record_path, destination)
        # When ATLAS replaces a default model that it set, the value from before ATLAS stays.
        previous = old_record["previous"] if old_record and old_record["set"] == old_model else old_model
        content = {"destination": str(destination), "previous": previous, "set": block.model}
        record = (record_path, json.dumps(content, ensure_ascii=False).encode("utf-8"))
    backup = _commit(destination, current, new_text, record)
    _report(args, preview, chosen, f"Wrote {destination}.", backup)


def _remove(args, root, profile, destination):
    current = _read(destination, profile)
    entry_path, model_path = profile["entry_member"], profile.get("default_model_member")
    entry = _get(current.data, entry_path, dict)
    model = _get(current.data, model_path, str) if model_path else None
    record_path = _record_path(root, args.client)
    record = _load_record(record_path, destination)
    changes = []
    if entry is not None:
        changes.append(Change(entry_path, entry, None, separate=False))
    # The text of the template before the model id starts each model of the ATLAS entry.
    if model is not None and model.startswith(profile["default_model"].split(MODEL_ID)[0]):
        if record is None or record["set"] != model:
            raise Stop(f"{_name(model_path)} is {json.dumps(model)}, and ATLAS has no record that it set this "
                       f"value. Set {_name(model_path)} to another model, then remove the entry. Nothing changed.")
        changes.append(Change(model_path, model, record["previous"], separate=False))
    chosen, preview = _confirmed(args, profile, destination, current, changes, "There is no ATLAS entry.")
    if not chosen:
        return
    backup = _commit(destination, current, _new_text(current, chosen))
    if any(change.path == model_path for change in chosen):
        record_path.unlink()
    _report(args, preview, chosen, f"Wrote {destination}.", backup)


def _record_path(root, client):
    """The record of the default model that ATLAS set in the configuration file of the client."""
    return compose.key_folder(root) / f"connect-{client}-default-model.json"


def _load_record(path, destination):
    """The record of path for destination, or None."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if record.get("destination") == str(destination) else None


# ---------------------------------------------------------------------------
# Show the changes and ask for "yes"
# ---------------------------------------------------------------------------

def _confirmed(args, profile, destination, current, changes, unchanged):
    """The changes that the user confirms, and the preview. Shows the changes first and says when nothing is written."""
    preview = {
        "destination": str(destination),
        "exists": current.raw is not None,
        "changes": [{"member": change.path, "before": _masked(change.old, profile),
                     "after": _masked(change.new, profile), "own_question": change.separate}
                    for change in changes],
    }
    required = [change for change in changes if not change.separate]
    optional = [change for change in changes if change.separate]
    if changes and not args.json:
        _print_preview(preview)
    if not changes:
        chosen = []
    elif args.yes:
        chosen = required + (optional if args.set_default else [])
    elif args.json or not sys.stdin.isatty():
        # --yes alone does not write a change with its own question. _report names --set-default for it.
        note = "Nothing written. To confirm, run the command again with --yes." if required else "Nothing written."
        _report(args, preview, [], note)
        return [], preview
    else:
        chosen = _ask(required, optional)
    if not chosen:
        _report(args, preview, [], f"{unchanged} Nothing written.")
    return chosen, preview


def _ask(required, optional):
    """The changes that the user confirms on the terminal. A "no" to the required changes cancels all."""
    try:
        if required and not _yes("Write these changes?"):
            raise Stop("Cancelled. Nothing changed.")
        return required + [change for change in optional
                           if _yes(f"Set {_name(change.path)} to {json.dumps(change.new)}?")]
    except (EOFError, KeyboardInterrupt):
        print()
        raise Stop("Cancelled. Nothing changed.") from None


def _yes(question):
    return input(f"{question} Type yes to confirm: ").strip().lower() == "yes"


def _masked(value, profile, secret=False):
    """value with each secret that is not a reference replaced by a mask.

    A reference starts and ends with the two texts of one item of reference_forms.
    """
    if isinstance(value, dict):
        return {key: _masked(item, profile, secret or key in profile["secret_keys"]) for key, item in value.items()}
    if isinstance(value, list):
        return [_masked(item, profile, secret) for item in value]
    reference = isinstance(value, str) and any(value.startswith(start) and value.endswith(end)
                                               for start, end in profile["reference_forms"])
    return "********" if secret and not reference else value


def _print_preview(preview):
    state = "it exists" if preview["exists"] else "a new file with mode 0600"
    print(f"Configuration file: {preview['destination']} ({state})")
    for number, change in enumerate(preview["changes"], 1):
        question = ", with its own question" if change["own_question"] else ""
        print(f"\nChange {number}{question}: {_name(change['member'])}")
        print(f"  before: {_shown(change['before'])}")
        print(f"  after:  {_shown(change['after'])}")
    print()


def _shown(value):
    if value is None:
        return "(absent)"
    return json.dumps(value, indent=2, ensure_ascii=False).replace("\n", "\n  ")


def _report(args, preview, chosen, note, backup=None):
    """Prints the result. chosen holds the changes that ATLAS wrote."""
    written = [change.path for change in chosen]
    changes = [{**change, "written": change["member"] in written} for change in preview["changes"]]
    if args.json:
        print(json.dumps({**preview, "changes": changes, "written": bool(chosen), "backup": backup and str(backup)},
                         ensure_ascii=False))
        return
    if backup:
        print(f"Backup of the file before the change: {backup}")
    print(note)
    for change in changes:
        if change["own_question"] and not change["written"]:
            print(f"ATLAS did not change the member {_name(change['member'])}. "
                  "To change it, run the command again with --yes --set-default.")


# ---------------------------------------------------------------------------
# Read and check the file
# ---------------------------------------------------------------------------

def _read(destination, profile):
    """The configuration file. Refuses a file that ATLAS cannot edit without a loss."""
    for name in profile["other_config_files"]:
        other = destination.with_name(name)
        if os.path.lexists(other):
            raise Refusal(f"The client also reads {other}, and ATLAS edits one file only. Change the files by hand.")
    try:
        info = destination.lstat()
    except FileNotFoundError:
        return ConfigFile(None, None, {}, None)
    if not stat.S_ISREG(info.st_mode):
        raise Refusal("It is a symbolic link or not a regular file.")
    raw = destination.read_bytes()
    text, data = _parse(raw)
    return ConfigFile(raw, text, data, stat.S_IMODE(info.st_mode))


def _parse(raw):
    """The text and the data of the file bytes."""
    try:
        text = raw.decode("utf-8")
        data = json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_not_json)
    except UnicodeDecodeError:
        raise Refusal("The file is not UTF-8 text.") from None
    except json.JSONDecodeError as error:
        raise Refusal(f"The file is not plain JSON (line {error.lineno}, column {error.colno}). "
                      "ATLAS does not edit a file with comments or trailing commas.") from None
    if not isinstance(data, dict):
        raise Refusal("The top level of the file is not a JSON object.")
    return text, data


def _not_json(name):
    raise Refusal(f"The file holds {name}, which is not JSON.")


def _unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise Refusal("A key repeats in an object of the file.")
    return data


def _get(data, path, kind):
    """The value at path, or None when it is absent. Refuses a value that the edit cannot use."""
    for depth, key in enumerate(path):
        if key not in data:
            return None
        data = data[key]
        if not isinstance(data, kind if depth == len(path) - 1 else dict):
            raise Refusal(f"The member {_name(path[:depth + 1])} has a type that ATLAS cannot edit.")
    return data


# ---------------------------------------------------------------------------
# Edit the text: only the bytes of the changed members change
# ---------------------------------------------------------------------------

def _new_text(current, changes):
    """The text after changes. Refuses when it does not parse to the old data plus the changes."""
    text = current.text
    expected = copy.deepcopy(current.data)
    for change in changes:
        parent = expected
        for key in change.path[:-1]:
            parent = parent.setdefault(key, {})
        if change.new is None:
            del parent[change.path[-1]]
        else:
            parent[change.path[-1]] = change.new
        if text is not None:
            text = _delete(text, change.path) if change.new is None else _put(text, change.path, change.new)
    if text is None:  # a new file holds only the ATLAS data
        text = json.dumps(expected, indent=2, ensure_ascii=False) + "\n"
    if _parse(text.encode("utf-8"))[1] != expected:
        raise Refusal("The edited text does not give the old data plus the ATLAS change.")
    return text


def _put(text, path, value):
    """text with the member at path set to value."""
    start = _skip(text, 0)
    for depth, key in enumerate(path):
        members = _members(text, start)
        found = [member for member in members if member.key == key]
        if not found:
            return _insert(text, start, members, key, _nested(path[depth + 1:], value))
        start = found[0].value_start
    member = found[0]
    gap = text[member.gap_start:member.key_start]
    return text[:member.value_start] + _render(value, gap) + text[member.value_end:]


def _insert(text, start, members, key, value):
    """text with the member key: value at the end of the object whose "{" is at start."""
    if not members:
        return text[:start + 1] + _member_text(key, value, "") + text[start + 1:]
    last = members[-1]
    gap = text[last.gap_start:last.key_start]
    return text[:last.value_end] + "," + gap + _member_text(key, value, gap) + text[last.value_end:]


def _delete(text, path):
    """text without the member at path and its separator."""
    start = _skip(text, 0)
    for key in path:
        members = _members(text, start)
        index = [member.key for member in members].index(key)
        start = members[index].value_start
    member = members[index]
    if index > 0:  # the "," before the member goes with it
        return text[:members[index - 1].value_end] + text[member.value_end:]
    if len(members) > 1:  # the "," after the member goes with it
        return text[:member.key_start] + text[members[1].key_start:]
    return text[:member.gap_start] + text[member.value_end:]


def _members(text, start):
    """The members of the JSON object whose "{" is at start. The text is valid JSON."""
    members = []
    index = start + 1
    while True:
        gap_start = index
        index = _skip(text, index)
        if text[index] == "}":
            return members
        key, after_key = DECODER.raw_decode(text, index)
        value_start = _skip(text, _skip(text, after_key) + 1)  # after the ":"
        _, value_end = DECODER.raw_decode(text, value_start)
        members.append(Member(key, gap_start, index, value_start, value_end))
        index = _skip(text, value_end)
        if text[index] == "}":
            return members
        index += 1  # after the ","


def _skip(text, index):
    while text[index] in JSON_WHITESPACE:
        index += 1
    return index


def _member_text(key, value, gap):
    return json.dumps(key, ensure_ascii=False) + ": " + _render(value, gap)


def _render(value, gap):
    """value as JSON text. It is on one line after a gap with no line end, else indented from the margin of gap."""
    if "\n" not in gap:
        return json.dumps(value, ensure_ascii=False)
    line_end = "\r\n" if "\r\n" in gap else "\n"
    margin = gap.rsplit("\n", 1)[1]
    unit = "\t" if "\t" in margin else "  "
    return json.dumps(value, indent=unit, ensure_ascii=False).replace("\n", line_end + margin)


def _nested(path, value):
    """value inside one object for each key of path."""
    for key in reversed(path):
        value = {key: value}
    return value


def _name(path):
    return ".".join(path)


# ---------------------------------------------------------------------------
# Write the files
# ---------------------------------------------------------------------------

def _commit(destination, current, new_text, record=None):
    """Copies the file to a backup, then replaces it. Returns the backup path, or None for a new file.

    record is the path and the content of a default model record that changes with the file, or None.
    When the write fails, the file and the record stay as they were.
    """
    try:
        if current.raw is None:
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            backup = None
        else:
            backup = _backup(destination, current.raw)
        content = new_text.encode("utf-8")
        mode = 0o600 if current.mode is None else current.mode
        if record is None:
            _replace_file(destination, content, mode)
        else:
            _replace_with_record(destination, content, mode, record)
    except OSError as error:
        raise Stop(f"The write failed: {error}. {destination} is unchanged.") from None
    return backup


def _replace_with_record(path, content, mode, record):
    """Writes the record, then replaces path. When path does not change, the record goes back as it was."""
    record_path, record_content = record
    old_record = record_path.read_bytes() if record_path.exists() else None
    # The record comes first, so that --remove can always put the old value back.
    _replace_file(record_path, record_content, 0o600)
    try:
        _replace_file(path, content, mode)
    except OSError:
        if old_record is None:
            record_path.unlink()
        else:
            _replace_file(record_path, old_record, 0o600)
        raise


def _backup(path, content):
    """A new private copy of content beside path. Its name holds the UTC time."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    number = 1
    while True:
        suffix = f"-{number}" if number > 1 else ""
        backup = path.with_name(f"{path.name}.atlas-backup-{stamp}{suffix}")
        try:
            descriptor = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            number += 1
            continue
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        return backup


def _replace_file(path, content, mode):
    """Writes content to a temporary file beside path, then renames it over path."""
    pending = tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False)
    temporary = Path(pending.name)
    try:
        with pending:
            os.fchmod(pending.fileno(), mode)
            pending.write(content)
            pending.flush()
            os.fsync(pending.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
