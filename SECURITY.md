# Security & Data-Flow Statement

This document exhaustively declares every network destination, credential touchpoint, subprocess, and deletion this skill can perform, so that users and automated security reviewers can verify the claims against the code.

**TL;DR: the core pipeline (HTML design → render → MP4/PDF/PPTX export) runs 100% locally with zero network calls and zero API keys. The one optional extra is background music: a built-in track is downloaded from this repo's own GitHub Release the first time you use it. All cloud-touching code is isolated in `scripts/cloud/`, is strictly optional, uses only keys you supply, sends data only to the corresponding vendor's official API, and refuses to run without explicit consent (`--yes` flag or `HUASHU_CLOUD_OK=1`). There is no telemetry. No data is ever sent to any server controlled by the skill author.**

## Complete list of network destinations

| Host | Where | What is sent | When |
|---|---|---|---|
| `ark.cn-beijing.volces.com` (Volcengine Ark, ByteDance official API) | `scripts/cloud/ai-review-video.py` | Compressed segments of **your own rendered video**, for AI quality review, authenticated with **your own** `ARK_API_KEY` | Only when you run it, and only after the consent gate |
| `openspeech.bytedance.com` (ByteDance official TTS API) | `scripts/cloud/tts-doubao.mjs` (also invoked by `scripts/narrate-pipeline.mjs`) | The narration text you want synthesized, with **your own** key. The endpoint is validated against a hardcoded hostname allowlist (`*.bytedance.com` / `*.volces.com`) — a tampered `.env` cannot redirect your key or text elsewhere | Only when you run it, and only after the consent gate |
| `github.com` (this repo's own Release assets; GitHub redirects to its download host) | `scripts/get-bgm.sh` (called by `scripts/add-music.sh` and `scripts/mix-voiceover.sh`) | Plain GET for one of six built-in background tracks (~5 MB each), saved to `assets/`. The URL is fixed and the file must match a SHA-256 written in the script, otherwise it is discarded | Only the first time you use a given built-in track. Passing your own audio file never triggers it |
| `commons.wikimedia.org`, `api.openverse.org` (official APIs) and the image hosts they link to | `scripts/fetch_images.py` | Image search keywords; `--look` downloads thumbnails only, `--take` downloads the originals you picked, with license info written next to them | Only when the agent fetches stock imagery for a content design |
| `github.com` (this repo's own tags) | `scripts/hd.py start` | `git ls-remote --tags origin`: reads the list of version tags. Sends nothing about you, downloads and updates nothing | At most once every 30 days, only for git clones. Write `off` into `.last-update-check` to disable |
| Brand official websites, `simpleicons.org`, Google favicon service | `references/brand-asset-protocol.md` (instructions, no script) | Plain GET requests to download publicly served logos/brand assets | Only when you ask for a brand-specific design |
| Reference works the agent chose (any URL or image URL it passes; the script does not filter, so it would also open a local file or localhost address if given one) | `scripts/ref_board.py` | Plain GET via headless Chromium to screenshot a reference page or image, saved next to the board (default `refs/`) | Only when the agent builds a reference board during the three-direction step |
| `fonts.googleapis.com`, `cdn.jsdelivr.net`, `unpkg.com` and similar CDNs | Static `<link>`/`<script>` tags inside demo/output HTML and the style specimens in `assets/style-specimens/` | Standard browser font/library fetches when *you* open a generated HTML file | Browser-side only; render scripts work offline-first |

That is the entire list. `grep -rn "https://" --include="*.py" --include="*.mjs" --include="*.js" --include="*.sh" scripts/` to verify.

## API keys

- No key is hardcoded anywhere; the repo ships only `.env.example` placeholders (`.env` is gitignored).
- Keys are read from the **skill's own root `.env`** or process environment — never from files elsewhere on your machine. `ai-review-video.py` extracts only the single `ARK_API_KEY` variable; it does not load the rest of the file into the environment.
- Keys are transmitted exclusively to the corresponding vendor's official endpoint listed above, over HTTPS, as auth headers.
- `references/react-setup.md` option B (pasting an Anthropic key into a demo page input) is explicitly marked local-demo-only and not recommended; the default options require no key at all.

## Explicit consent gate

Both cloud scripts print exactly what will be sent to which host and exit before any network call unless you pass `--yes` or set `HUASHU_CLOUD_OK=1`. Everything else in this skill never needs the gate because it never leaves your machine.

## Local files written outside the skill directory

Three helper scripts keep a small local memory so the skill improves with use. None of them makes a network call; nothing is ever uploaded.

| File | Written by | Contents |
|---|---|---|
| `~/.huashu-design/experience.md` | `scripts/learn.py add` | Taste preferences and lessons, including short **verbatim quotes of what you said** about a design. The agent is instructed to tell you when it records one, and not to record if you decline |
| `~/.huashu-design/ledger.jsonl` | `scripts/design_lint.py ledger add` | A "look fingerprint" of each delivered design (background color class, palette, font names, a coarse layout vector), the project name and **the project's absolute path**, so new projects can avoid repeating old looks |

If the home directory is not writable (a workspace-only sandbox), the same two files are written to `.huashu-design/` in the current directory instead, next to a `.gitignore` containing `*` so your quotes are not committed by accident; the command prints where it wrote. Reading merges both places.

Set `HUASHU_DESIGN_HOME` to move them; delete the folder to forget everything. Both files stay on your machine and are not part of the skill.

## Environment and filesystem reads

`scripts/capabilities.py` checks **whether** `OPENAI_API_KEY` / `GEMINI_API_KEY` are set (it never reads or prints their values), lists folder names in common skill directories (`~/.claude/skills`, `~/.agents/skills`, `~/.codex/skills`, `~/.cursor/skills`, and the project's `.claude/skills` / `.agents/skills`) to see which companion skills are installed, and checks for `node`, `ffmpeg`, `npx` and Playwright's Chromium. It writes nothing.

## Subprocesses

Subprocess calls invoke this skill's own scripts and local media tools: `ffmpeg`, `ffprobe`, `ffplay`, LibreOffice for PPTX previews, Playwright/Chromium for HTML rendering and screenshots. The one exception that touches the network is the `git ls-remote` version check listed above. No shell-to-network combinations, no curl-pipe-sh patterns.

## File deletion

`ref_board.py` and `build_specimens.py` write one temporary HTML page (`.board.html` / `.sheet.html`) next to their output and delete it after the screenshot; `ref_board.py` also removes its own previous board file when every source fails, so a stale board is not mistaken for a new one. Recursive deletion is limited to temp directories the scripts themselves create with unique timestamp+PID names (`.video-tmp-*`, `.seek-tmp-*`, `_narration/.tmp`, Python `tempfile.TemporaryDirectory`). No script ever deletes user data or anything outside its own scratch space.

## Dependencies

Mainstream registry packages only (`playwright`, `pillow`, `python-pptx`, `pypdfium2`, `pptxgenjs`, `pdf-lib`, `requests`), installed via standard `npm`/`pip`/`uv` — no binary downloads from arbitrary URLs (the built-in music tracks come from one fixed, hash-checked address, see the table above). One documented exception to be aware of: `npx hyperframes init` (optional animation backend, see `references/motion-hyperframes.md`) also installs a handful of hyperframes documentation skills into your agent's global skills folder (0.10.68 installs six into `~/.agents/skills/`). This is called out with a warning in the docs before the command.

## Hooks

`scripts/design-gate-hook.sh` is **never installed automatically** — nothing in this skill writes to `settings.json`. If you manually opt in, its entire behavior is: block long-video render commands (exit 2) until a design-approval file exists. It makes no network calls, writes nothing, deletes nothing. The bundled render scripts already carry the same check, so the hook only matters if you render long videos with HyperFrames.

## Proxy handling note

`ai-review-video.py` disables inheriting proxy environment variables (`trust_env = False` / clearing `ALL_PROXY` etc.) for its own requests; `fetch_images.py` uses your proxy first and retries directly when that fails. This exists to survive stale local proxy configurations that break TLS — not to evade monitoring. If you need these requests to go through your proxy, set it explicitly in the script invocation.

## Reporting

Found something that contradicts this document? Please open an issue — a mismatch between this file and the code is treated as a bug.
