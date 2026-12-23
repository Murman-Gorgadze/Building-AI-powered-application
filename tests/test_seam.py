"""The seam test (Lab 11, from the course starter): only the edge may name a model or a supplier.

The edge is the table (src/providers.py) and the adapter (src/llm.py). A model name, a supplier's
address or its SDK anywhere else in src/ or evals/ fails the build. Offline: no key, no cost.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EDGE = {"src/providers.py", "src/llm.py"}
FOLDERS = ["src", "evals"]

# Four kinds of leak, one pattern each. A new supplier in the table gets its name here too
# (test_the_pattern_knows_every_model_in_the_table fails until it does):
#   an SDK import             from openai import ..., import anthropic, from google import genai
#   a gateway model name      google/gemini-3.8-flash, anthropic/claude-haiku-5.5, meta-llama/...
#   a bare model name         gemini-3.8-flash, claude-haiku-5.5, gpt-oss:20b (a direct path names models this way)
#   a supplier address        openrouter.ai, googleapis.com, localhost:11434
VENDOR = re.compile(
    r"^[ \t]*(?:from|import)[ \t]+(?:openai|anthropic|google\.genai|google\.generativeai|mistralai|groq|ollama)\b.*"
    r"|^[ \t]*from[ \t]+google[ \t]+import[ \t]+genai\b.*"
    r"|\b(?:openai|anthropic|google|meta-llama|mistralai|deepseek|qwen|x-ai|nvidia|recursive|meta|prime-intellect|particle-ai|z-ai)/[\w.:-]+"
    r"|\b(?:gemini|gemma|claude|gpt|llama|mistral|qwen|deepseek|nemotron|muse|flint|intellect|particle|glm)-[\w.:-]*\d[\w.:-]*"
    r"|openrouter\.ai|googleapis\.com|api\.openai\.com|api\.anthropic\.com|api\.groq\.com|localhost:11434",
    re.M)


def leaks(root=ROOT):
    """{file: [what it names]} for every file outside the edge that names a supplier or a model."""
    found = {}
    for folder in FOLDERS:
        for file in sorted((root / folder).rglob("*.py")):
            name = file.relative_to(root).as_posix()
            hits = VENDOR.findall(file.read_text(encoding="utf-8"))
            if name not in EDGE and hits:
                found[name] = hits
    return found


def test_only_the_edge_knows_the_vendor():
    assert leaks() == {}


def test_the_seam_test_catches_a_planted_leak(tmp_path):
    """A test that cannot fail proves nothing. The lecture's leak, planted in a copy, must be found."""
    (tmp_path / FOLDERS[0]).mkdir()
    (tmp_path / FOLDERS[0] / "agent.py").write_text('model = "google/gemini-3.8-flash"\n', encoding="utf-8")
    assert leaks(tmp_path) == {f"{FOLDERS[0]}/agent.py": ["google/gemini-3.8-flash"]}


def test_a_borrowed_error_class_is_a_leak_too(tmp_path):
    (tmp_path / FOLDERS[0]).mkdir()
    (tmp_path / FOLDERS[0] / "agent.py").write_text("from openai import RateLimitError\n", encoding="utf-8")
    assert list(leaks(tmp_path)) == [f"{FOLDERS[0]}/agent.py"]


def test_every_path_points_at_a_supplier_in_the_table():
    from src.providers import DEFAULT, PATHS, PROVIDERS
    assert DEFAULT in PATHS
    assert {supplier for supplier, _model in PATHS.values()} <= set(PROVIDERS)


def test_the_pattern_knows_every_model_in_the_table():
    from src.providers import PATHS
    for _supplier, model in PATHS.values():
        assert VENDOR.search(model), f"add the maker of {model} to VENDOR, or its leaks go unseen"
