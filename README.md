---
title: hw-verify
emoji: 🔒
colorFrom: purple
colorTo: indigo
sdk: gradio
sdk_version: 6.20.0
app_file: app.py
pinned: false
license: apache-2.0
short_description: Constant-time dependency check for Verilog
tags:
  - hardware
  - verilog
  - constant-time
  - side-channel
  - formal-verification
  - security
---

# hw-verify — try the checkers in your browser

**Paste Verilog, get a constant-time check of its signal dependencies, with the leaking signals named. It is a syntactic check, not a formal proof.**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Gradio](https://img.shields.io/badge/gradio-5%20%7C%206-orange.svg)](requirements.txt)
[![Tests](https://img.shields.io/badge/tests-35-brightgreen.svg)](tests/test_space.py)

> **▶ [Try it in your browser](https://huggingface.co/spaces/nickh007/hw-verify)** — paste Verilog, get a constant-time check of its signal dependencies, with the leaking signals named. It is a syntactic check, not a formal proof. No install, nothing uploaded.


## Why this exists

The three tools behind this Space are `pip install`-able, but nobody installs a formal
verification tool to find out whether it is worth installing. This is the thirty-second
version: four tabs, real analysis, no signup, no upload of anything you did not paste.

Every verdict here is produced by the same code that ships in the packages — the Space is a
UI over `ctbench`, `ct-mask`, and `patchproof`, not a reimplementation or a canned demo.

## Install and run locally

```bash
pip install -r requirements.txt
python app.py          # http://127.0.0.1:7860
```

## 30-second quickstart

1. **Constant-time** tab opens with a deliberately leaky tag comparator already loaded.
   Press **Check**.
2. Press **Load constant-time example**, then **Check** again. Same interface, opposite
   verdict.
3. **Masking** tab, pick `dom_and` — note that two probes certify *only* by uniformity.
4. **Patch completeness** tab, pick `A-badfix` — watch it hand back a surviving input.

## What each tab does

| Tab | Question | Backed by |
|---|---|---|
| **Constant-time** | Does this module's completion signal depend on a secret? | `ctbench` |
| **Masking** | Is this masked gadget first-order secure, or which wire recombines the secret? | `ct-mask` |
| **Patch completeness** | Does this fix eliminate *every* violating input, or just the one you found? | `patchproof` |
| **Benchmark** | How does the reference checker score against a corpus with controls? | `ctbench` |

## Example output

Constant-time, on the leaky example that loads by default:

```console
## ❌ LEAKY

`done` depends on `x`, `y`. The cycle it asserts on is a function of secret data,
so timing reveals secret-dependent behaviour.

**Fix:** make the completion condition a function of a data-oblivious counter and
drop the early-exit branch, then re-run.
```

Masking, on `dom_and` — the result that motivates the whole tool:

```console
## ✅ SECURE (first order)

Every probe certified: 6 by dependence, 2 by uniformity.

Those 2 uniformity probes are the interesting ones — they touch *both* shares of an
operand, so a dependence-only tool flags them. They are secure because a fresh mask
always flips them.

| probe   | secure | certificate | refreshed by |
| c0      | yes    | uniformity  | z            |
| c1      | yes    | uniformity  | z            |

Modelled leakage over 4 secret classes (Hamming weight, glitch-free, unit weight):
- mean invariant across classes: True
- whole distribution invariant: False
```

That last pair of lines is the point: a first-order verdict is a statement about the
**first moment**, and the report says so rather than letting you assume more.

## Scope, stated on every tab

- **Constant-time** covers completion timing against *declared* secrets — not power, EM,
  cache, or microarchitectural channels. Secrets are a specification choice and are
  **never inferred**; the app asks you to name them and refuses to guess.
- **Masking** is glitch-free gate-value probing, first order (`d=1`), 2-share.
- **Patch completeness** is reachability in modelled bit semantics — not an RCE claim.
  Every result lists the defect shapes deliberately outside the model.

## The commercial boundary

Every tool on this page needs the whole design. If you need an integrator, an auditor, or a
customer to believe a result **without receiving your netlist**, that requires the verdict
bound to a commitment of a design that is never disclosed. That capability is commercial and
is not part of these packages.

Everything open — `ctbench`, `ct-mask`, `patchproof`, and the `hw-verify-mcp` server for AI
agents — runs on designs you already control.

## Development

```bash
pip install -r requirements-dev.txt
pytest tests -q && ruff check .
```

35 tests. Handlers are plain functions in `verify.py`, so the demo logic is tested without a
browser; `app.py` is layout only. One test launches the app for real and fetches
`http://127.0.0.1:7862/config`, because "the Blocks object constructed" is not the same
claim as "a visitor sees a working page".

## Citation

Every record here is generated by [`ctbench`](https://github.com/nickharris808/ctbench);
cite that, using the `CITATION.cff` in its repository (GitHub renders a "Cite this
repository" button from it).

## Contributing

The demo is a thin UI over the packages. Bugs in the *analysis* belong to
[`ctbench`](https://github.com/nickharris808/ctbench), [`ct-mask`](https://github.com/nickharris808/ct-mask)
or [`patchproof`](https://github.com/nickharris808/patchproof); bugs in the page
itself are welcome [here](https://github.com/nickharris808/hw-verify-space).

<!-- portfolio:start -->
## Part of the hw-verify toolkit

Open tools for proving security properties of hardware and bounds checks.
They share one boundary: **everything open analyses a design you disclose in full.**

| Project | What it does |
|---|---|
| **▶ [Live demo](https://huggingface.co/spaces/nickh007/hw-verify)** | Constant-time checker in your browser — the real analyzer via Pyodide |
| [**Docs & overview**](https://huggingface.co/spaces/nickh007/hw-verify-site) | What the toolkit proves, and what it refuses to answer |
| [`hw-verify`](https://github.com/nickharris808/hw-verify) | One install, one command, all three checkers |
| [`ctbench`](https://github.com/nickharris808/ctbench) | Matched-pair constant-time RTL benchmark + [leaderboard](https://github.com/nickharris808/ctbench#the-leaderboard) |
| [`patchproof`](https://github.com/nickharris808/patchproof) | Prove a bounds-check fix eliminates *every* violating input |
| [`patchproof-verify`](https://github.com/nickharris808/patchproof-verify) | Re-check its certificates in Rust, with no shared code |
| [`ct-mask`](https://github.com/nickharris808/ct-mask) | First-order masking verification by two certificates |
| [`hw-verify-mcp`](https://github.com/nickharris808/hw-verify-mcp) | MCP server — the checkers, callable by AI agents |
| [`ct-audit-action`](https://github.com/nickharris808/ct-audit-action) | GitHub Action — fail a PR on a leaky completion signal |
| [verdicts](https://huggingface.co/datasets/nickh007/hw-verify) · [witness paths](https://huggingface.co/datasets/nickh007/hw-verify-paths) | Two datasets: what each design is, and why |

**The commercial boundary.** Proving a property to a third party who never receives
the design — a verdict bound to a commitment of a design that stays hidden — is a
different problem and a commercial one. It is not in any of these packages.
<!-- portfolio:end -->

## License

Apache-2.0. See [LICENSE](LICENSE).
