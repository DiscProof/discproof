# DiscProof

A PySide6/QML desktop app for Linux that rips audio CDs to verified FLAC. Use the words in `GLOSSARY.md`. Setup and
packaging: `README.md`. `docs/BUILD_PROMPT.md` and `docs/PLAN.md` are the original v1 spec: where they disagree with
the code or `docs/DESIGN_SYSTEM.md`, they're out of date.

## Running it

- Run the dev app with `.venv/bin/discproof --demo`: the real UI on a simulated disc, offline, with throwaway settings.
  Without `--demo` it uses Eric's real settings and drive profiles in `~/.config/discproof/`.
- The virtualenv uses Fedora's PySide6, so create it with `--system-site-packages` (see `README.md`).

## How work goes

- One branch and one PR per piece of work. Eric decides when a PR merges.
- Before opening a PR that changes code, `scripts/ci.sh` passes. GitHub doesn't run it on PRs.
- `drive/`, `engine/`, `verify/`, `metadata/`, `output/` and `config/` stay free of Qt; the UI reaches them through
  `ui/backend/`.
- Every anomaly in a rip appears in its log.
- Ask Eric before adding a dependency. Afterwards, regenerate the Flatpak's wheels (see `README.md`).
- Changes to drive access or extraction also need the hardware checklist in `docs/TESTING.md`. It needs a real drive
  and disc, so tell Eric which checks to run.
- UI follows `docs/DESIGN_SYSTEM.md`, with every colour, size and spacing from `Theme.qml`. A UI change is done when
  you've taken a screenshot of every screen it affects, looked at each one, and it matches the design system.

## The manual

`docs/user/*.md`, published on ericstager.com/discproof/guide/. Before changing it, read Eric's manual guide,
`~/.claude/docs/USER_MANUAL_GUIDE.md`; if it's missing, match the existing chapters. Show Eric a draft before
committing manual text.

- Screenshots come only from `tools/screenshots.py`. Retake them after UI changes and look at every changed image.
- After any change to the text or images, run `.venv/bin/python tools/build_manual.py --package` and commit
  `src/discproof/help/guide.html`, the copy the app opens with F1.
- `tools/build_manual.py` is a port of Trailhead's: keep the two in step.

## Releases

A `v*` tag builds the RPMs, .deb and Flatpak and publishes them. Follow the release steps in `README.md`.

## Agent skills

- **Issue tracker:** GitHub Issues on `DiscProof/discproof`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.
- **Triage labels:** see `docs/agents/triage-labels.md`.
- **Domain docs:** single-context, with `GLOSSARY.md`; `docs/adr/` is created with the first recorded decision. See
  `docs/agents/domain.md`.
