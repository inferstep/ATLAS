"""Run step one of the Interfaces absent check on a small temporary tree."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/ci/interfaces_absent.py"
spec = importlib.util.spec_from_file_location("interfaces_absent", SCRIPT)
interfaces_absent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(interfaces_absent)


@pytest.fixture
def checkout(tmp_path):
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    (tmp_path / "services/proxy").mkdir(parents=True)
    (tmp_path / "services/proxy/go.mod").write_text("module example.org/proxy\n")
    (tmp_path / "clients/tui").mkdir(parents=True)
    (tmp_path / "clients/tui/go.mod").write_text("module example.org/tui\n")
    (tmp_path / "clients/editor/src").mkdir(parents=True)
    return tmp_path


@pytest.mark.parametrize("path, content, line", [
    pytest.param("clients/tui/a_test.go", 'package main\n\nimport "example.org/proxy/events"\n', 3, id="go-import"),
    pytest.param("clients/tui/a.go", 'package main\nimport (\n\t"fmt"\n\tp "example.org/proxy"\n)\n', 4,
                 id="go-import-block"),
    pytest.param("clients/tui/go.mod", "module example.org/tui\nrequire example.org/proxy v1.0.0\n", 2,
                 id="go-mod-require"),
    pytest.param("clients/tui/go.mod", "module example.org/tui\nreplace example.org/x => ../../services/x\n", 2,
                 id="go-mod-replace"),
    pytest.param("clients/editor/src/a.ts", "import {\n  a,\n} from '../../../services/a';\n", 3, id="ts-import"),
    pytest.param("clients/editor/src/a.ts", "export * from '../../../services/a';\n", 1, id="ts-export-from"),
    pytest.param("clients/editor/src/a.js", "const a = require('../../../services/a');\n", 1, id="js-require"),
    pytest.param("clients/editor/src/a.ts", "const a = await import('../../../services/a');\n", 1,
                 id="ts-dynamic-import"),
    pytest.param("clients/editor/tsconfig.json", '{\n  "include": ["src", "../../services/a"]\n}\n', 2, id="tsconfig"),
    pytest.param("clients/editor/package.json", '{"dependencies": {"a": "file:../../services/a"}}\n', 1,
                 id="package-json"),
    pytest.param("clients/editor/esbuild.js", "build({ entryPoints: ['../../services/a.ts'] });\n", 1, id="esbuild"),
    pytest.param("clients/editor/build.gradle.kts", 'plugins {}\nsrcDir("$rootDir/../../services/a")\n', 2,
                 id="gradle"),
])
def test_a_use_of_core_code_is_found(checkout, path, content, line):
    (checkout / path).write_text(content)
    findings = interfaces_absent.core_code_in_clients(checkout)
    assert len(findings) == 1
    assert findings[0].startswith(f"{path}:{line}: ")


@pytest.mark.parametrize("path, content", [
    pytest.param("clients/tui/a.go", 'package main\n\n// import "example.org/proxy/events"\nimport "fmt"\n',
                 id="go-comment"),
    pytest.param("clients/tui/a.go", 'package main\n\nconst chat = "/v1/chat/completions"\n', id="go-route"),
    pytest.param("clients/editor/src/a.ts", "/* import a from '../../../services/a' */\nimport b from '../b';\n",
                 id="ts-comment"),
    pytest.param("clients/editor/src/a.ts", "fetch('http://localhost/v1/chat/completions');\n", id="ts-route"),
    pytest.param("clients/editor/src/a.test.ts", "readFileSync('../../../services/a.go');\n",
                 id="ts-test-that-reads-a-core-file"),
    pytest.param("clients/editor/build.gradle.kts", "// See ../../services/a\n", id="gradle-comment"),
])
def test_a_comment_a_route_and_a_file_read_pass(checkout, path, content):
    (checkout / path).write_text(content)
    assert interfaces_absent.core_code_in_clients(checkout) == []


def test_a_tree_with_no_client_file_is_refused(checkout):
    (checkout / "clients/tui/go.mod").unlink()
    with pytest.raises(SystemExit):
        interfaces_absent.core_code_in_clients(checkout)
