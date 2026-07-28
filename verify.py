"""Demo logic for the hw-verify Space.

Kept separate from `app.py` so every handler is a plain function returning plain
values, testable without launching a browser or a Gradio server. `app.py` is only
layout.

Each handler returns `(markdown_summary, json_detail)`. The summary is what a
visitor reads in ten seconds; the JSON is what convinces them it is real.
"""

from __future__ import annotations

import json
from typing import Any

from ctbench.cli import FIXTURES, run_reference
from ctbench.cone import UNKNOWN as CT_UNKNOWN
from ctbench.cone import check as ct_check
from ctbench.score import format_report, load_manifest
from ctbench.score import score as ct_score
from ctmask.analysis import analyse as mask_analyse
from ctmask.gadgets import GADGETS
from ctmask.gadgets import build as mask_build
from patchproof.linear import replay as pp_replay
from patchproof.model import CLASSES, OUT_OF_MODEL, REAL_CLASSES
from patchproof.prover import prove as pp_prove

# --------------------------------------------------------------------------
# Example RTL shipped with the Space, so a visitor never faces an empty box.
# --------------------------------------------------------------------------

EXAMPLE_LEAKY = """// Early-exit tag comparison — the classic timing oracle.
// `done` asserts as soon as a mismatch is found, so completion timing reveals
// the position of the first differing bit.
module cmp_leaky (clk, rst, start, x, y, done, equal);
    parameter W = 8;
    input          clk, rst, start;
    input  [W-1:0] x, y;              // SECRET operands (computed tag vs expected)
    output         done;
    output         equal;

    reg [W-1:0] xr, yr;
    reg         diff, running;

    assign done  = running & (xr == yr);
    assign equal = ~diff;

    always @(posedge clk) begin
        if (rst) begin
            xr <= 0; yr <= 0; diff <= 1'b0; running <= 1'b0;
        end else if (start) begin
            xr <= x; yr <= y; diff <= 1'b0; running <= 1'b1;
        end else if (running) begin
            if (xr != yr) begin
                diff    <= 1'b1;
                running <= 1'b0;      // <-- early exit: timing depends on the operands
            end
        end
    end
endmodule
"""

EXAMPLE_CLEAN = """// Constant-time tag comparison — always scans all W bits.
// `done` is a function of a data-oblivious counter, so completion timing is
// independent of the operands.
module ct_cmp (clk, rst, start, x, y, done, equal);
    parameter W = 8;
    input          clk, rst, start;
    input  [W-1:0] x, y;              // SECRET operands
    output         done;
    output         equal;

    reg [W-1:0] xr, yr;
    reg         diff, running;
    reg [3:0]   cnt;                  // data-OBLIVIOUS cycle counter

    assign done  = running & (cnt == W);
    assign equal = ~diff;

    always @(posedge clk) begin
        if (rst) begin
            xr <= 0; yr <= 0; diff <= 1'b0; cnt <= 4'd0; running <= 1'b0;
        end else if (start) begin
            xr <= x; yr <= y; diff <= 1'b0; cnt <= 4'd0; running <= 1'b1;
        end else if (running) begin
            cnt  <= cnt + 1'b1;       // always W cycles, whatever the operands
            diff <= diff | (xr[cnt] ^ yr[cnt]);
        end
    end
endmodule
"""


def _json(obj: Any) -> str:
    return json.dumps(obj, indent=2, default=str)


# --------------------------------------------------------------------------
# Tab 1 — constant-time
# --------------------------------------------------------------------------

def check_constant_time(verilog: str, observation: str, secrets: str) -> tuple[str, str]:
    """Decide whether `observation` is independent of the declared secrets."""
    names = [s.strip() for s in (secrets or "").replace(",", "\n").splitlines() if s.strip()]
    if not (verilog or "").strip():
        return "Paste some Verilog, or load one of the examples below.", "{}"
    if not names:
        return (
            (
                "### No secrets declared\n\n"
                "Secrets are a **specification choice** and are never inferred. Name the "
                "inputs that carry sensitive values — for the examples, that is `x, y`."
            ),
            "{}",
        )
    try:
        v = ct_check(verilog, observation or "done", names)
    except ValueError as exc:
        return f"### Could not analyse\n\n`{exc}`", "{}"

    d = v.to_dict()
    if v.status == CT_UNKNOWN:
        # Visually distinct from the green verdict on purpose. A visitor who pastes a
        # hierarchical design must not read "we could not analyse this" as a pass.
        unknown_md = (
            f"## ⚠️ UNKNOWN — no verdict\n\n"
            f"**This design has *not* been shown to be constant-time.** The checker "
            f"could not read it, so it declined to answer rather than guess.\n\n"
            f"> {v.reason}\n\n"
            f"*The analysis reads a single flat module of `assign` statements and "
            f"`always` blocks. Constructs outside that subset — submodule "
            f"instantiations, `for` loops, `generate`, `function`, macros — hide "
            f"dependency edges, and a hidden edge would make a leaky design look "
            f"safe. Flatten the module, or paste the submodule that drives the "
            f"completion signal.*"
        )
        return unknown_md, _json(d)
    if v.constant_time:
        summary = (
            f"## ✅ CONSTANT_TIME\n\n"
            f"No declared secret reaches `{v.observation}`. Its fan-in cone spans "
            f"**{v.cone_size} signals** and contains none of {', '.join(f'`{s}`' for s in names)}.\n\n"
            f"*Scope: completion timing only — not power, EM, or cache channels. The "
            f"analysis over-approximates, so this verdict is conservative.*"
        )
    else:
        reaching = ", ".join(f"`{s}`" for s in v.reaching)
        summary = (
            f"## ❌ LEAKY\n\n"
            f"`{v.observation}` depends on {reaching}. The cycle it asserts on is a "
            f"function of secret data, so timing reveals secret-dependent behaviour.\n\n"
            f"**Fix:** make the completion condition a function of a data-oblivious "
            f"counter and drop the early-exit branch, then re-run."
        )
    return summary, _json(d)


# --------------------------------------------------------------------------
# Tab 2 — masking
# --------------------------------------------------------------------------

def check_masking(gadget: str) -> tuple[str, str]:
    """First-order probing analysis of a bundled masked gadget."""
    if gadget not in GADGETS:
        return f"Unknown gadget `{gadget}`.", "{}"
    r = mask_analyse(mask_build(gadget))
    d = r.to_dict()

    rows = ["| probe | secure | certificate | refreshed by |", "|---|---|---|---|"]
    rows += [
        f"| `{p.probe}` | {'yes' if p.secure else '**NO**'} | "
        f"{p.certificate or '—'} | {p.masking_wire or '—'} |"
        for p in r.probes
    ]
    used = d["certificates_used"]

    if r.secure:
        head = (
            f"## ✅ SECURE (first order)\n\n"
            f"Every probe certified: **{used['dependence']} by dependence**, "
            f"**{used['uniformity']} by uniformity**."
        )
        if used["uniformity"]:
            head += (
                f"\n\nThose {used['uniformity']} uniformity probes are the interesting ones — "
                f"they touch *both* shares of an operand, so a dependence-only tool flags them. "
                f"They are secure because a fresh mask always flips them."
            )
    else:
        head = (
            f"## ❌ LEAKY\n\n"
            f"Probes {', '.join(f'`{p}`' for p in r.leaky_probes)} recombine a secret: each "
            f"touches more than one share and no fresh mask always flips it."
        )

    scope = (
        f"\n\n**Modelled leakage over {r.secret_classes} secret classes** "
        f"(Hamming weight, glitch-free, unit weight):\n\n"
        f"- mean invariant across classes: **{r.mean_invariant}**\n"
        f"- whole distribution invariant: **{r.distribution_invariant}**\n\n"
        f"*Model: glitch-free gate-value probing, d=1, 2-share. A first-order verdict is a "
        f"statement about the first moment only.*"
    )
    return head + "\n\n" + "\n".join(rows) + scope, _json(d)


# --------------------------------------------------------------------------
# Tab 3 — patch completeness
# --------------------------------------------------------------------------

def check_patch(defect_class: str) -> tuple[str, str]:
    """Is a modelled bounds-check repair complete, incomplete, or vacuous?"""
    if defect_class not in CLASSES:
        return f"Unknown class `{defect_class}`.", "{}"
    r = pp_prove(defect_class)
    d = r.to_dict()

    widths = ", ".join(f"`{k}`:{v}" for k, v in sorted(r.widths.items()))
    head = f"### Class {r.defect_class} — {r.title}\n\nFields: {widths} (total {r.total_width} bits)\n\n"
    if r.exploit:
        head += f"Exploit witness (the *original* guard admits it): `{r.exploit.render()}`\n\n"

    if r.verdict == "INCOMPLETE":
        w = r.incompleteness_witness
        body = (
            f"## ❌ INCOMPLETE\n\nThe corrected guard **still admits** a violating input: "
            f"`{w.render() if w else 'unknown'}`.\n\n"
            f"The patch blocks a witness, not the class. Strengthen the guard itself rather "
            f"than excluding specific values."
        )
    elif r.verdict == "VACUOUS":
        body = (
            "## ⚠️ VACUOUS\n\nThe corrected guard rejects **every** input, safe ones "
            "included. Trivially complete, and useless."
        )
    else:
        body = "## ✅ COMPLETE\n\nEvery violating input is eliminated, on **both** legs:\n\n"
        body += f"- **bit-precise** — discharged at the declared widths ({r.total_width} bits)\n"
        if r.certificate:
            c = r.certificate
            body += f"- **elimination** — multipliers `{c.multipliers}`, replayable without a solver\n\n"
            body += "```\n"
            for e in c.to_dict()["constraints"]:
                body += f"  x{e['multiplier']}  {e['form']}    [{e['label']}]\n"
            body += f"  =  {c.combined.render()}   <- contradiction\n```\n"
            ok, msg = pp_replay(c.to_dict())
            body += f"\nIndependent replay (integer arithmetic, **no solver**): **{ok}** — {msg}\n"
        if r.violating_measure is not None:
            body += f"\nViolating region of the original guard: **{r.violating_measure} inputs** (exact count).\n"

    scope = "\n\n**Outside the model** (a COMPLETE verdict does not cover these):\n\n"
    scope += "\n".join(f"- {o}" for o in OUT_OF_MODEL)
    return head + body + scope, _json(d)


# --------------------------------------------------------------------------
# Tab 4 — the benchmark
# --------------------------------------------------------------------------

def run_benchmark() -> tuple[str, str]:
    """Run the bundled reference checker over the whole corpus and score it."""
    man = load_manifest()
    verdicts = run_reference(man)
    s = ct_score(verdicts, man)

    rows = ["| fixture | verdict | expected | pair | role |", "|---|---|---|---|---|"]
    for e in man["scored"]:
        got = verdicts[e["file"]]
        mark = got if got == e["expected"] else f"**{got}**"
        rows.append(
            f"| `{e['file']}` | {mark} | {e['expected']} | "
            f"{e.get('pair') or '—'} | {e.get('role') or '—'} |"
        )

    head = (
        f"## Reference checker: {s.correct}/{s.total} correct, "
        f"{s.pairs_separated}/{s.pairs_total} pairs separated\n\n"
        f"- sound (no leaky design called safe): **{'yes' if s.sound else 'NO'}**\n"
        f"- out-of-remit control: **{'pass' if s.out_of_remit_ok else 'FAIL — cried wolf'}**\n\n"
        f"Every constant-time fixture has a leaky twin with an *identical module interface*. "
        f"A tool earns a pair only by calling the safe one safe **and** the leaky one leaky.\n\n"
    )
    return head + "\n".join(rows), _json({"verdicts": verdicts, "score": s.to_dict()})


def load_fixture(name: str) -> str:
    """Source of a bundled fixture, for the constant-time tab."""
    p = FIXTURES / name
    return p.read_text() if p.is_file() else ""


def benchmark_report() -> str:
    man = load_manifest()
    return format_report(ct_score(run_reference(man), man))


#: Gadget and defect-class choices offered in the UI.
GADGET_CHOICES = sorted(GADGETS)
CLASS_CHOICES = list(REAL_CLASSES) + [k for k in sorted(CLASSES) if k not in REAL_CLASSES]
