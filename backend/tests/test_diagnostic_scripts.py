import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DIAGNOSTIC_SCRIPTS = (
    ROOT / "scripts/gemini_api_diagnostic.py",
    ROOT / "scripts/api_endpoint_diagnostic.py",
    ROOT / "scripts/full_analysis_diagnostic.py",
    ROOT / "scripts/analysis_pipeline_diagnostic.py",
    ROOT / "debug_gemini_response.py",
)
MANUAL_TEST_FILES = (
    "test_gemini_api.py",
    "test_api_endpoint.py",
    "test_full_analysis.py",
    "test_analysis_pipeline.py",
)


def test_manual_diagnostics_are_not_discovered_as_pytest_tests():
    assert all(
        (ROOT / "backend/tests" / filename).is_file() is False
        for filename in MANUAL_TEST_FILES
    )
    assert all(
        script.is_file()
        and not script.name.startswith("test_")
        and not script.name.endswith("_test.py")
        for script in DIAGNOSTIC_SCRIPTS[:-1]
    )


def test_diagnostic_scripts_do_not_print_api_key_fragments():
    for script_path in DIAGNOSTIC_SCRIPTS:
        module = ast.parse(script_path.read_text())
        print_calls = (
            node
            for node in ast.walk(module)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
        )

        assert not any(
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and node.value.id == "API_KEY"
            for call in print_calls
            for node in ast.walk(call)
        ), f"{script_path.name} prints an API key fragment"
