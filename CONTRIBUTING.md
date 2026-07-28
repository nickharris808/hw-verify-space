# Contributing to the hw-verify Space

## Keep the logic out of `app.py`

`app.py` is layout. Every handler lives in `verify.py` as a plain function returning plain
values, so the demo logic is tested without launching a browser. If you find yourself
writing an `if` inside a Gradio callback, it belongs in `verify.py` with a test.

## Every tab must be able to say "no"

A demo that only shows the happy path is marketing. The constant-time tab loads a *leaky*
example by default; the masking tab offers three broken gadgets; the patch tab offers a
`A-badfix` that gets caught. Keep it that way — the moment a visitor sees the tool refuse
something is the moment they believe it.

## Never infer secrets

If the secrets box is empty, explain and stop. Do not guess which inputs are sensitive: a
confident verdict about the wrong property is worse than no verdict, and this is the one
place a visitor would never notice the substitution.

## Keep the scope lines

Each tab prints its model — completion-timing-only, glitch-free `d=1`, modelled bit
semantics. Those lines are not boilerplate; they are the difference between a visitor
reading "SECURE" as "secure" and reading it as what it actually says.

## Gradio compatibility

The app avoids `theme=` on `Blocks` (moved to `launch()` in Gradio 6) and uses `language="c"`
for the Verilog editor (there is no Verilog highlighter). Both choices keep it working
across 5.x and 6.x. Check both before changing them.

## Style

`ruff check .` clean, `pytest tests -q` green. Mark anything that binds a port `@pytest.mark.slow`.
