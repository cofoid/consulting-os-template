# Contributing

Thanks for your interest. A few things to set expectations up front.

## This is a personal template, and it's opinionated

This repo is one person's **personal OS for AI agents**, shared as a starting point. It encodes specific choices — module layout, file-format conventions, the progressive-disclosure routing in `CLAUDE.md`/`AGENT.md`, the JSONL schema discipline, the skill architecture. Those choices are deliberate. The intended way to use this is to **fork it and make it yours** (see [SETUP.md](SETUP.md)), not to converge everyone on a single shared configuration.

So the bar for changes to *this* repo is different from a typical library:

- **Forking and diverging is the happy path.** If you want it to work differently, change it in your fork. You don't need permission and you don't need to upstream it.
- **The conventions are intentional, not accidental.** Before proposing a structural change, assume the current shape was chosen on purpose — `AGENT.md` and the module `*.md` files explain the reasoning.

## What's genuinely welcome

- **Bug reports** — something documented that doesn't work, a script that crashes on a clean clone, a broken cross-reference, a leaked placeholder, an instruction that misroutes an agent.
- **Doc clarity fixes** — a setup step that's wrong or confusing, a dead link, a stale reference.
- **Portability fixes** — anything that assumes the original author's machine, accounts, or tools where it shouldn't.

For these, open an issue (or a small, focused PR) describing what a fresh user hits and where.

## What's likely out of scope

- New modules, new skills, or new conventions that reflect *your* workflow — those belong in your fork.
- Reorganizations that change the opinionated structure without a portability or correctness reason.
- Adding back author-specific integrations (a particular MCP, a particular sync source) as hard dependencies.

## A note on the placeholders

If you find a real name, email, domain, credential, or other personal data that survived sanitization (anything that isn't a `{user}`/`{org}`-style token or an obvious example like `Jane Doe` / `Acme`), **please flag it** — that's the most valuable kind of report. See the `{token}` table in [README.md](README.md#placeholder-tokens) for what's a placeholder vs. a leak.

Released under [MIT](LICENSE) — use it, fork it, make it your own.
