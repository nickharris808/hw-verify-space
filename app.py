"""hw-verify — a browser demo of three hardware-security checkers.

Layout only. Every handler lives in `verify.py` as a plain function, so the demo
logic is tested without launching a server (see `tests/test_space.py`).

Run locally:

    pip install -r requirements.txt
    python app.py
"""

from __future__ import annotations

import gradio as gr

import verify

INTRO = """
# hw-verify

**Paste Verilog, get a constant-time check of its signal dependencies, with the leaking signals named. It is a syntactic check, not a formal proof.**

Three checkers, all running in your browser session on designs *you* supply:

| Tab | Question it answers |
|---|---|
| **Constant-time** | Does this module's completion signal depend on a secret? |
| **Masking** | Is this masked gadget first-order secure, or which wire recombines the secret? |
| **Patch completeness** | Does this bounds-check fix eliminate *every* violating input, or just the one you found? |
| **Benchmark** | How does the reference checker score on a corpus with controls? |

Everything here analyses a design you disclose in full.
[Proving a property to a third party who never sees the design](#the-commercial-boundary)
is a different problem, and a commercial one.
"""

BOUNDARY = """
### The commercial boundary

Every tool on this page needs the whole design. If you need an integrator, an auditor, or a
customer to believe a result **without receiving your netlist**, that requires the verdict to
be bound to a commitment of a design that is never disclosed. That capability is commercial
and is not part of these packages.

Everything open here — [`ctbench`](https://github.com/nickharris808/ctbench),
[`ct-mask`](https://github.com/nickharris808/ct-mask), [`patchproof`](https://github.com/nickharris808/patchproof),
and the [`hw-verify-mcp`](https://github.com/nickharris808/hw-verify-mcp) server for AI agents —
runs on designs you already control.
"""


def build() -> gr.Blocks:
    # No `theme=` on Blocks: Gradio 6 moved it to launch(), and omitting it keeps this
    # app working on both 5.x and 6.x, which matters more than the colour scheme.
    with gr.Blocks(title="hw-verify") as demo:
        gr.Markdown(INTRO)

        # ---------------- constant time ----------------
        with gr.Tab("Constant-time"):
            gr.Markdown(
                "Completion timing that depends on a secret is a timing oracle. This takes the "
                "fan-in cone of the completion signal — **including every enclosing `if`/`case` "
                "guard**, which is the part naive tools miss — and checks whether any declared "
                "secret reaches it.\n\n"
                "Secrets are a specification choice and are **never inferred**: name them."
            )
            with gr.Row():
                with gr.Column(scale=3):
                    # Gradio has no Verilog highlighter; "c" gets the // comments and
                    # numeric literals right, which is most of the benefit.
                    src = gr.Code(value=verify.EXAMPLE_LEAKY, language="c",
                                  label="Verilog-2001", lines=22)
                with gr.Column(scale=2):
                    obs = gr.Textbox(value="done", label="Completion signal")
                    sec = gr.Textbox(value="x, y", label="Secret inputs (comma separated)")
                    go = gr.Button("Check", variant="primary")
                    with gr.Row():
                        ex_leaky = gr.Button("Load leaky example", size="sm")
                        ex_clean = gr.Button("Load constant-time example", size="sm")
            ct_md = gr.Markdown()
            ct_js = gr.Code(label="Full result", language="json")

            go.click(verify.check_constant_time, [src, obs, sec], [ct_md, ct_js])
            ex_leaky.click(lambda: (verify.EXAMPLE_LEAKY, "done", "x, y"), None, [src, obs, sec])
            ex_clean.click(lambda: (verify.EXAMPLE_CLEAN, "done", "x, y"), None, [src, obs, sec])

        # ---------------- masking ----------------
        with gr.Tab("Masking"):
            gr.Markdown(
                "Most masking tools reason about **dependence**: a probe is secure if it touches "
                "at most one share. Sound, and not enough — it rejects the gadgets that matter.\n\n"
                "This adds a **uniformity** certificate: if a probe flips *whenever* a fresh mask "
                "bit flips, it is uniform over that mask and independent of every secret, however "
                "many shares it touches. Try `dom_and` — two of its probes certify **only** by "
                "uniformity, and those are exactly the ones a dependence-only tool flags."
            )
            gadget = gr.Radio(verify.GADGET_CHOICES, value="dom_and", label="Gadget")
            mgo = gr.Button("Analyse", variant="primary")
            m_md = gr.Markdown()
            m_js = gr.Code(label="Full result", language="json")
            mgo.click(verify.check_masking, [gadget], [m_md, m_js])
            gadget.change(verify.check_masking, [gadget], [m_md, m_js])

        # ---------------- patch completeness ----------------
        with gr.Tab("Patch completeness"):
            gr.Markdown(
                "You found the off-by-one and added a check. Is there *another* input that still "
                "gets through? A fuzzer can only tell you it did not find one.\n\n"
                "`A`, `B`, `C` are real modelled defect classes. `A-badfix` blocks only the "
                "witness you happened to find; `A-vacuous` rejects everything. Both are "
                "deliberately wrong, and both get caught."
            )
            klass = gr.Radio(verify.CLASS_CHOICES, value="A", label="Defect class")
            pgo = gr.Button("Check", variant="primary")
            p_md = gr.Markdown()
            p_js = gr.Code(label="Full result", language="json")
            pgo.click(verify.check_patch, [klass], [p_md, p_js])
            klass.change(verify.check_patch, [klass], [p_md, p_js])

        # ---------------- benchmark ----------------
        with gr.Tab("Benchmark"):
            gr.Markdown(
                "A tool that answers `LEAKY` for everything scores 100% on a corpus of leaky "
                "designs. **ctbench** fixes the methodology: every constant-time fixture ships "
                "beside a deliberately leaky twin with an identical interface, so a tool earns a "
                "pair only by separating the two.\n\n"
                "`barrett_buggy` is the out-of-remit control — genuinely constant-time and "
                "*functionally wrong*. A timing tool that flags it is crying wolf."
            )
            bgo = gr.Button("Run the reference checker", variant="primary")
            b_md = gr.Markdown()
            b_js = gr.Code(label="Full result", language="json")
            bgo.click(verify.run_benchmark, None, [b_md, b_js])

        gr.Markdown(BOUNDARY)
    return demo


if __name__ == "__main__":
    build().launch()
