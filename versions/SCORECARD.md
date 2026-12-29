# CommunityOne Navigator — Release Scorecard & No-Regression Policy

Every release must pass the automated Playwright gate (`scripts/release_gate.py`) **and** score **equal or better (`>=`)** than the current live release across all four quadrants before it may be tagged or pushed to `main`.

## Mandatory Release Procedure

```bash
# 1. Run automated hard invariants + capture 4-quadrant screenshots
python3 scripts/release_gate.py --version vX.Y --screenshots /tmp/release_shots --prefix vXY

# 2. Visually inspect all 4 screenshots (1440x900 & 390x844, anon & logged-in)
# 3. Record scores below; BLOCK publish if:
#    - release_gate.py exits non-zero (any hard check fails)
#    - ANY quadrant drops below the previous live release
#    - Logged-in scores lower than Anonymous on either desktop or mobile
# 4. Snapshot previous release & publish
python3 scripts/snapshot_release.py
```

## Hard Gate Invariants (Automated in `scripts/release_gate.py`)

1. **Feed first, fresh & local:** First decision card top `<= 480px` (anon) / `<= 420px` (logged-in); zero stale (> 60 days) cards on screen 1; zero clipped carousels; logged-in opens on followed town.
2. **One primary / Quiet Sign in:** Header `Sign in` has transparent background (never darker than Search / Weekly); exactly 1 visible search input per page.
3. **Plain-email Anon Weekly & 1-tap Logged-in Weekly:** Hero CTA reads `"Get weekly email"` (never `"your town's"` before town is known); opens plain email + 1 button with zero social wall, Free/Unsubscribe/No-account copy, and reload persistence; logged-in 1-tap Weekly sits above the desktop fold and activates in 1 click.
4. **One-click Donate everywhere:** Visible in desktop header, mobile header, footer (Zeffy + Every.org), logged-in profile menu, and desktop + mobile logged-in profile cards.
5. **Broken basics & touch ratchet:** `#mission`, `#said`, `#sample` render their own views; single matching version string across `<title>`, badge, and footer; zero `"Play clip ·"` on full meetings; zero JS errors; zero broken images; zero horizontal overflow at `1440×900`, `390×844`, `360×800`; mobile `< 44px` controls never exceed baseline (`<= 5` anon, `<= 3` logged-in).

---

## Release History & Scores (Usability / Conversion, 1–10 strict scale)

| Release | Date | Commit | Gate | Desktop Anon (`1440×900`) | Mobile Anon (`390×844`) | Desktop Logged-in (`1440×900`) | Mobile Logged-in (`390×844`) | Key Metrics | Decision |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | --- | --- |
| **v2.7** | 2026-12-29 | `HEAD` | **PASS** (0 fails) | **8.2 / 7.8** | **8.2 / 7.6** | **8.7 / 8.5** | **8.2 / 7.8** | Card #1 top: 426 / 451 / 308 / 346px; desktop 1-tap Weekly above fold (`395px`); mobile `<44px`: 5 anon / 3 reg; 0 overflow / 0 errors | **Published** (`>= v2.6` on all 4 quadrants; Logged-in `>` Anon) |
| **v2.6** | 2026-12-29 | `d726595` | **PASS** (baseline) | **8.2 / 7.8** | **8.0 / 7.6** | **8.5 / 7.9** | **8.2 / 7.7** | Card #1 top: 426 / 469 / 308 / 346px; mobile `<44px`: 5 anon / 3 reg; fixed all 5 Dec 29 regressions | **Published** (archived at `versions/v2.6/`) |
| **v2.5** | 2026-12-29 | `f947b0b` | **FAIL** (pre-gate) | 6.5 / 4.5 *(external)* | — | — | — | Stale/clipped quote wall pushed feed off screen 1; dark Sign in button; social-walled anon weekly; missing header/profile Donate; `Play clip · 5:35:00` | **Superseded** (archived at `versions/v2.5/`) |

## Notes on Remaining Structural Ceiling (`v2.7`)

- Static prototype covers ~5–6 towns with deep real records; arbitrary ZIP searches fall back until live CommunityOne backend records are wired in.
- On mobile logged-in (`390×844`), the 2-row header (`115px`) is taller than mobile anon (`57px`), and 1-tap Weekly sits below card #1 + Reels.
