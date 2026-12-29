"""The shape of every step: shared tests and given files, starters that say "Not implemented", module blocks and
recaps, sizes, costs, and no secrets."""

import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ROOT / "course" / "exercises"
# A module, course, step or project is never called "planned" or "coming soon" (the wording rule in AGENTS.md);
# one pattern serves the module titles and the text check. The words are matched whole, so "Unplanned" passes.
NOT_WRITTEN = re.compile(r"\b(planned|coming\s+soon)\b", re.IGNORECASE)
HANDS_ON = sorted(path.name for path in EXERCISES.iterdir() if (path / "problem" / "test_main.py").exists())
# Each file in a step stays under this size, so the workshop's editor and the engine's checks handle it.
MAX_FILE_BYTES = 100_000
# Text that looks like a real key: Anthropic keys start "sk-ant-", OpenAI keys "sk-", Langfuse keys "sk-lf-" or
# "pk-lf-", and then a long run of letters and digits. Placeholders in tests are short on purpose.
KEY_PATTERN = re.compile(r"(?:sk|pk)-(?:ant-|proj-|lf-)?[A-Za-z0-9_-]{24,}")


def course():
    return json.loads((ROOT / "course" / "course.json").read_text(encoding="utf-8"))


def listed_steps():
    return [step for module in course()["modules"] for exercise in module["exercises"] for step in exercise["steps"]]


def lab(step):
    return json.loads((EXERCISES / step / "lab.json").read_text(encoding="utf-8"))


def test_every_listed_step_that_is_not_a_recap_has_tests():
    recaps = [step for step in listed_steps() if lab(step).get("isRecap")]
    assert sorted(set(listed_steps()) - set(recaps)) == HANDS_ON


def test_each_module_owns_its_block_of_ids_and_ends_with_its_recap():
    for number, module in enumerate(course()["modules"]):
        assert module["title"].startswith(f"Module {number} · "), module["title"]
        steps = [step for exercise in module["exercises"] for step in exercise["steps"]]
        # Only written modules are listed; a module not yet written is described in the course plan.
        assert steps and not NOT_WRITTEN.search(module["title"]), module["title"]
        assert all(step[0] == str(number) for step in steps), module["title"]
        assert steps == sorted(steps) and steps[-1] == f"{number}9", module["title"]
        assert lab(steps[-1]).get("isRecap") is True


@pytest.mark.parametrize("step", HANDS_ON)
def test_problem_and_solution_share_their_tests_and_given_files(step):
    problem, solution = EXERCISES / step / "problem", EXERCISES / step / "solution"
    assert sorted(path.name for path in problem.iterdir() if path.is_file()) == sorted(
        path.name for path in solution.iterdir() if path.is_file()
    )
    for path in problem.iterdir():
        if path.is_file() and path.name != "main.py":
            assert path.read_bytes() == (solution / path.name).read_bytes(), f"{step}: {path.name}"


@pytest.mark.parametrize("step", HANDS_ON)
def test_every_starter_function_says_not_implemented(step):
    source = (EXERCISES / step / "problem" / "main.py").read_text(encoding="utf-8")
    names = re.findall(r'raise NotImplementedError\("Not implemented: (\w+)"\)', source)
    assert names
    for name in names:
        assert f"def {name}(" in source


@pytest.mark.parametrize("step", HANDS_ON)
def test_starter_and_solution_differ_only_inside_the_functions_to_write(step):
    # Everything given (models, loaders, data, the functions written for the learner) is the same in both.
    def outside(path):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        starter = (EXERCISES / step / "problem" / "main.py").read_text(encoding="utf-8")
        todo = set(re.findall(r'raise NotImplementedError\("Not implemented: (\w+)"\)', starter))
        kept = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in todo:
                continue
            if isinstance(node, ast.ClassDef):
                # A class may hold methods to write, such as a pytest plugin's hooks: compare the rest of it.
                node.body = [
                    item for item in node.body if not (isinstance(item, ast.FunctionDef) and item.name in todo)
                ]
            kept.append(ast.dump(node))
        return kept

    assert outside(EXERCISES / step / "problem" / "main.py") == outside(EXERCISES / step / "solution" / "main.py")


def test_every_file_in_a_step_is_under_the_size_limit():
    for path in EXERCISES.rglob("*"):
        if path.is_file() and not any(part.startswith((".", "__")) for part in path.relative_to(EXERCISES).parts):
            assert path.stat().st_size < MAX_FILE_BYTES, path.relative_to(ROOT)


def test_the_key_pattern_finds_a_key_and_not_a_placeholder():
    assert KEY_PATTERN.search("sk-ant-" + "a1B2" * 8)
    assert KEY_PATTERN.search("pk-lf-" + "a1B2" * 8)
    assert not KEY_PATTERN.search("sk-ant-test-0000")


def test_no_file_holds_something_that_looks_like_a_real_key():
    for folder in ("course/exercises", "docs", "tests"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".json", ".jsonl", ".md", ".ini", ".toml"}:
                assert not KEY_PATTERN.search(path.read_text(encoding="utf-8")), path.relative_to(ROOT)


CLIENTS = {"Anthropic", "AsyncAnthropic", "OpenAI", "AsyncOpenAI", "Langfuse"}


def call_name(node):
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)


def clients_that_can_reach_out(source):
    """Each SDK client built without both an explicit key and a fake transport: such a client looks for keys on the
    computer and talks to the real service. Langfuse takes its keys as public_key and secret_key. The http_client it is
    given counts as fake only when it is itself built with a MockTransport, directly or through variables assigned
    from one. A variable counts only when the file gives that name a value exactly once, with a plain `name = ...`:
    a name given a value twice (`c = fake` then `c = real`), or in two places such as a function and the module, could
    be the real client when it is used, so it does not count."""
    tree = ast.parse(source)
    bindings: dict[str, int] = {}
    assigned: dict[str, ast.expr] = {}

    def bind(name):
        bindings[name] = bindings.get(name, 0) + 1

    for node in ast.walk(tree):
        # Every way Python gives a name a value: assignments of all kinds, loop and with targets, :=, del, imports,
        # parameters, def and class, except ... as, global and nonlocal, and match patterns.
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bind(node.id)
        elif isinstance(node, ast.arg):
            bind(node.arg)
        elif isinstance(node, ast.alias):
            bind(node.asname or node.name.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bind(node.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bind(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                bind(name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bind(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bind(node.rest)
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigned[node.targets[0].id] = node.value

    def fake(expr, seen=frozenset()):
        if isinstance(expr, ast.Call):
            if call_name(expr) == "MockTransport":
                return True
            values = [*expr.args, *(keyword.value for keyword in expr.keywords)]
            return any(fake(value, seen) for value in values)
        if isinstance(expr, ast.Name) and expr.id not in seen and bindings.get(expr.id) == 1 and expr.id in assigned:
            return fake(assigned[expr.id], seen | {expr.id})
        return False

    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and call_name(node) in CLIENTS:
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            key = {"api_key"} if call_name(node) != "Langfuse" else {"public_key", "secret_key"}
            if not key <= set(keywords) or "http_client" not in keywords or not fake(keywords["http_client"]):
                found.append(f"{call_name(node)} on line {node.lineno}")
    return found


def test_the_client_check_finds_a_client_with_no_fake_key_or_transport():
    assert clients_that_can_reach_out("import anthropic\nanthropic.Anthropic()") == ["Anthropic on line 2"]
    assert clients_that_can_reach_out("OpenAI(api_key='test-key-not-real')") == ["OpenAI on line 1"]
    fake = "fake = httpx2.Client(transport=httpx2.MockTransport(answer))\n"
    assert clients_that_can_reach_out(fake + "AsyncAnthropic(api_key='k', http_client=fake)") == []
    # A real HTTP client is not a fake transport.
    assert clients_that_can_reach_out("Anthropic(api_key='k', http_client=httpx2.Client())") == ["Anthropic on line 1"]
    # A MockTransport elsewhere in the file does not make an unrelated client fake.
    unrelated = "unused = httpx2.MockTransport(handler)\nOpenAI(api_key='k', http_client=httpx2.Client())"
    assert clients_that_can_reach_out(unrelated) == ["OpenAI on line 2"]
    # A transport kept in its own variable still counts, and so does one built inline.
    via = "t = httpx2.MockTransport(h)\nc = httpx2.Client(transport=t)\nOpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(via) == []
    inline = "Anthropic(api_key='k', http_client=httpx2.Client(transport=httpx2.MockTransport(h)))"
    assert clients_that_can_reach_out(inline) == []
    # A name that is given a value twice could be the real client by the time it is used: it is not a fake.
    fake_c = "c = httpx2.Client(transport=httpx2.MockTransport(h))\n"
    reassigned = fake_c + "c = httpx2.Client()\nOpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(reassigned) == ["OpenAI on line 3"]
    swapped = (
        "t = httpx2.MockTransport(h)\nt = httpx2.HTTPTransport()\n"
        "OpenAI(api_key='k', http_client=httpx2.Client(transport=t))"
    )
    assert clients_that_can_reach_out(swapped) == ["OpenAI on line 3"]
    # The same name in a function and in the module is two variables, so which one a call means is not clear.
    scoped = fake_c + "def make():\n    c = httpx2.Client()\n    return OpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(scoped) == ["OpenAI on line 4"]
    looped = (
        "for c in (httpx2.Client(transport=httpx2.MockTransport(h)), httpx2.Client()):\n"
        "    OpenAI(api_key='k', http_client=c)"
    )
    assert clients_that_can_reach_out(looped) == ["OpenAI on line 2"]
    # A fake that is given its value once, and only once, still counts.
    once = fake_c + "OpenAI(api_key='k', http_client=c)"
    assert clients_that_can_reach_out(once) == []
    assert clients_that_can_reach_out("Langfuse()") == ["Langfuse on line 1"]


KEY_READ = re.compile(r"""(?:environ(?:\.get)?\(?\[?|getenv\()\s*["'](?:ANTHROPIC|OPENAI|LANGFUSE)_[A-Z_]+""")


def reads_a_provider_key(source):
    """True when the code reads a provider's key from the environment: os.environ[...], .get(...) or os.getenv(...)."""
    return bool(KEY_READ.search(source))


def test_the_key_read_check_finds_every_way_of_reading_the_environment():
    assert reads_a_provider_key('os.environ["ANTHROPIC_API_KEY"]')
    assert reads_a_provider_key("os.environ.get('OPENAI_API_KEY')")
    assert reads_a_provider_key('os.getenv("LANGFUSE_SECRET_KEY")')
    assert not reads_a_provider_key('os.getenv("COURSE_CHAT_MODEL")')


def test_a_step_that_can_reach_a_real_service_says_it_can_cost_money():
    # A step whose code reads a provider's key from the environment, or builds a client that can find one itself,
    # declares "paid-optional", so the workshop shows a notice before anything is called.
    for step in HANDS_ON:
        for variant in ("problem", "solution"):
            for path in sorted((EXERCISES / step / variant).glob("*.py")):
                source = path.read_text(encoding="utf-8")
                reads_a_key = reads_a_provider_key(source)
                reaches_out = reads_a_key or clients_that_can_reach_out(source)
                if reaches_out:
                    cost = lab(step).get("cost")
                    kind = cost.get("kind") if isinstance(cost, dict) else cost
                    assert kind == "paid-optional", f"{step} {variant}/{path.name}: {reaches_out}"


def test_the_opening_has_its_three_paragraphs_in_both_places():
    for path in (EXERCISES / "01" / "README.md", EXERCISES / "README.md"):
        text = path.read_text(encoding="utf-8")
        for start in ("**The goal.**", "**The main terms.**", "**Where this course fits.**"):
            assert start in text, f"{path.relative_to(ROOT)}: {start}"


@pytest.mark.parametrize(
    "step", [step for step in HANDS_ON if (EXERCISES / step / "problem" / "recorded.json").exists()]
)
def test_every_recorded_reply_has_the_shape_the_sdk_reads(step):
    import anthropic

    recorded = json.loads((EXERCISES / step / "problem" / "recorded.json").read_text(encoding="utf-8"))
    for name, reply in recorded.items():
        if name.startswith("_"):
            continue
        if reply["status"] == 200:
            anthropic.types.Message.model_validate(reply["body"])
            assert reply["body"]["id"].startswith("msg_acme_"), f"{step}: {name} uses a synthetic id"
        else:
            assert reply["body"]["type"] == "error" and reply["body"]["error"]["type"], f"{step}: {name}"
        assert reply.get("headers", {}).get("request-id", "req_acme_").startswith("req_acme_"), f"{step}: {name}"


def text_files():
    for folder in ("course/exercises", "docs", "tests", "README.md", "AGENTS.md"):
        base = ROOT / folder
        for path in [base] if base.is_file() else base.rglob("*"):
            if (
                path.is_file()
                and path.suffix in {".py", ".json", ".md", ".ini", ".toml"}
                and "__pycache__" not in path.parts
            ):
                yield path


def test_no_text_names_a_course_or_module_planned_or_coming_soon():
    # The wording rule in AGENTS.md: never "planned" or "coming soon"; link the course, module or step instead.
    # The root AGENTS.md and this file state the rule, so they are the only files that may hold the words.
    exempt = {ROOT / "AGENTS.md", ROOT / "tests" / "test_steps.py"}
    for path in text_files():
        if path in exempt:
            continue
        assert not NOT_WRITTEN.search(path.read_text(encoding="utf-8")), path.relative_to(ROOT)
