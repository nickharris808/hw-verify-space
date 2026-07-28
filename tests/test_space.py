"""Tests for the hw-verify Space.

Handlers are plain functions, so almost everything is tested without a server. One
test does launch the app and fetch the real HTTP endpoint, because "the Blocks
object constructed" is not the same claim as "a visitor sees a working page".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SPACE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SPACE))

import verify

# ---------------------------------------------------------------------------
# Constant-time tab.
# ---------------------------------------------------------------------------

def test_leaky_example_is_reported_leaky():
    md, js = verify.check_constant_time(verify.EXAMPLE_LEAKY, "done", "x, y")
    assert "LEAKY" in md
    d = json.loads(js)
    assert d["verdict"] == "LEAKY"
    assert set(d["reaching_secrets"]) == {"x", "y"}


def test_clean_example_is_reported_constant_time():
    md, js = verify.check_constant_time(verify.EXAMPLE_CLEAN, "done", "x, y")
    assert "CONSTANT_TIME" in md
    assert json.loads(js)["reaching_secrets"] == []


def test_the_two_examples_actually_differ():
    """A demo whose 'good' and 'bad' examples score the same teaches nothing."""
    a = json.loads(verify.check_constant_time(verify.EXAMPLE_LEAKY, "done", "x,y")[1])
    b = json.loads(verify.check_constant_time(verify.EXAMPLE_CLEAN, "done", "x,y")[1])
    assert a["verdict"] != b["verdict"]


def test_missing_secrets_explains_rather_than_guessing():
    md, js = verify.check_constant_time(verify.EXAMPLE_LEAKY, "done", "")
    assert "never inferred" in md
    assert js == "{}"


def test_empty_input_prompts_rather_than_erroring():
    md, js = verify.check_constant_time("", "done", "x")
    assert "Paste some Verilog" in md
    assert js == "{}"


def test_unparseable_source_is_reported_not_raised():
    md, js = verify.check_constant_time("not verilog", "done", "x")
    # A refusal now renders as the UNKNOWN panel rather than a bare error line;
    # what matters is that neither reads as a pass.
    assert "UNKNOWN" in md or "Could not analyse" in md
    assert "CONSTANT_TIME" not in md
    # The JSON pane now carries the verdict and its reason rather than an empty
    # object: a visitor who copies it gets something that explains the refusal.
    import json as _json
    d = _json.loads(js)
    assert d["verdict"] == "UNKNOWN"
    assert d["reason"]


def test_unknown_observation_is_reported():
    """A signal that is not in the module must never render as a pass."""
    md, _ = verify.check_constant_time(
        "module m(a); input a; endmodule", "nope", "a")
    assert "UNKNOWN" in md or "Could not analyse" in md
    assert "CONSTANT_TIME" not in md


def test_pasting_a_hierarchical_design_shows_unknown_not_a_green_verdict():
    """The visitor-facing form of the unsoundness bug.

    A design whose completion signal is driven by a submodule instance used to
    render the green CONSTANT_TIME panel, because the instantiation was invisible
    to the parser and an empty cone contains no secrets.
    """
    md, detail = verify.check_constant_time(
        "module top(clk, key, done);\n"
        "  input clk; input [7:0] key; output done;\n"
        "  child u_child (.clk(clk), .key(key), .done(done));\n"
        "endmodule\n",
        "done", "key",
    )
    assert "UNKNOWN" in md
    assert "not* been shown to be constant-time" in md or "not been shown" in md
    assert "✅" not in md
    assert json.loads(detail)["verdict"] == "UNKNOWN"


# ---------------------------------------------------------------------------
# Masking tab.
# ---------------------------------------------------------------------------

def test_dom_and_is_secure_and_credits_the_uniformity_certificate():
    md, js = verify.check_masking("dom_and")
    assert "SECURE" in md
    d = json.loads(js)
    assert d["verdict"] == "SECURE"
    assert d["certificates_used"]["uniformity"] == 2
    assert "uniformity" in md


def test_naive_and_is_leaky_and_names_the_probes():
    md, js = verify.check_masking("naive_and")
    assert "LEAKY" in md
    assert json.loads(js)["leaky_probes"] == ["c0", "c1"]
    assert "`c0`" in md and "`c1`" in md


def test_masking_reports_both_moment_determinations():
    md, _ = verify.check_masking("dom_and")
    assert "mean invariant across classes: **True**" in md
    assert "whole distribution invariant: **False**" in md


@pytest.mark.parametrize("gadget", verify.GADGET_CHOICES)
def test_every_offered_gadget_renders(gadget):
    md, js = verify.check_masking(gadget)
    assert md.strip()
    json.loads(js)


def test_unknown_gadget_is_handled():
    md, js = verify.check_masking("nope")
    assert "Unknown gadget" in md and js == "{}"


# ---------------------------------------------------------------------------
# Patch-completeness tab.
# ---------------------------------------------------------------------------

def test_real_class_is_complete_and_shows_the_certificate():
    md, js = verify.check_patch("A")
    assert "COMPLETE" in md
    assert "multipliers" in md
    assert "no solver" in md.lower()
    assert json.loads(js)["verdict"] == "COMPLETE"


def test_badfix_is_incomplete_and_shows_the_surviving_input():
    md, js = verify.check_patch("A-badfix")
    assert "INCOMPLETE" in md
    d = json.loads(js)
    assert d["verdict"] == "INCOMPLETE"
    assert d["incompleteness_witness"] is not None


def test_vacuous_patch_is_called_vacuous():
    md, js = verify.check_patch("A-vacuous")
    assert "VACUOUS" in md
    assert json.loads(js)["verdict"] == "VACUOUS"


def test_patch_tab_always_states_what_is_outside_the_model():
    for k in verify.CLASS_CHOICES:
        md, _ = verify.check_patch(k)
        assert "Outside the model" in md, k


@pytest.mark.parametrize("klass", verify.CLASS_CHOICES)
def test_every_offered_class_renders(klass):
    md, js = verify.check_patch(klass)
    assert md.strip()
    json.loads(js)


def test_unknown_class_is_handled():
    md, js = verify.check_patch("Z")
    assert "Unknown class" in md and js == "{}"


# ---------------------------------------------------------------------------
# Benchmark tab.
# ---------------------------------------------------------------------------

def test_benchmark_runs_the_whole_corpus():
    md, js = verify.run_benchmark()
    d = json.loads(js)
    assert d["score"]["correct"] == 18
    assert d["score"]["pairs_separated"] == 8
    assert d["score"]["sound"] is True
    assert "out-of-remit control" in md


def test_benchmark_table_lists_every_scored_fixture():
    md, js = verify.run_benchmark()
    for name in json.loads(js)["verdicts"]:
        assert f"`{name}`" in md


def test_fixture_loader_returns_real_source():
    assert "module cmp_leaky" in verify.load_fixture("cmp_leaky.v")
    assert verify.load_fixture("nope.v") == ""


# ---------------------------------------------------------------------------
# The app itself.
# ---------------------------------------------------------------------------

def test_app_builds():
    import app

    demo = app.build()
    assert demo.blocks, "no components were created"


def test_app_states_the_commercial_boundary():
    import app

    assert "commercial" in app.BOUNDARY.lower()
    assert "without receiving your netlist" in app.BOUNDARY


def test_requirements_pin_every_backend():
    reqs = (SPACE / "requirements.txt").read_text()
    for pkg in ("gradio", "ctbench", "ct-mask", "patchproof"):
        assert pkg in reqs, pkg


def test_readme_has_space_front_matter():
    """A Space README without YAML front-matter will not build on the Hub."""
    card = (SPACE / "README.md").read_text()
    assert card.startswith("---\n")
    front = card[4:].split("\n---\n", 1)[0]
    for key in ("title:", "sdk:", "app_file:", "license:"):
        assert key in front, key
    assert "sdk: gradio" in front
    assert "app_file: app.py" in front


@pytest.mark.slow
def test_app_serves_over_http():
    """Constructing Blocks is not the same claim as a visitor seeing a page."""
    import threading
    import time
    import urllib.request

    import app

    demo = app.build()
    threading.Thread(
        target=lambda: demo.launch(server_port=7862, prevent_thread_lock=True,
                                   share=False, quiet=True),
        daemon=True,
    ).start()
    try:
        time.sleep(8)
        html = urllib.request.urlopen("http://127.0.0.1:7862/", timeout=30).read().decode()
        assert "hw-verify" in html
        cfg = json.loads(
            urllib.request.urlopen("http://127.0.0.1:7862/config", timeout=30).read().decode()
        )
        assert len(cfg["components"]) > 20
        assert len(cfg["dependencies"]) >= 8, "event handlers were not registered"
    finally:
        demo.close()
