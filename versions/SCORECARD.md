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

1. **Focused signed-out CTA & local-first logged-in feed:** Signed-out Home opens cleanly in a single viewport (Hero search + `Use my location` + plain-email `Get weekly email` + 6-topic `What people are talking about` card, **0 random irrelevant local news cards**, no right rail); logged-in Home opens on followed town (`My town`) with first local card top `<= 400px`.
2. **One primary / Quiet Sign in:** Header `Sign in` has transparent background (never darker than Search / Weekly); exactly 1 visible search input per page.
3. **Plain-email Anon Weekly & 1-tap Logged-in Weekly:** Hero CTA reads `"Get weekly email"` (never `"your town's"` before town is known); opens plain email + 1 button with zero social wall, Free/Unsubscribe/No-account copy, and reload persistence; logged-in 1-tap Weekly sits above the fold on both desktop and mobile and activates in 1 click.
4. **One-click Donate everywhere:** Visible in desktop header, mobile header, footer (Zeffy + Every.org), logged-in profile menu, and desktop + mobile logged-in profile cards.
5. **Broken basics & touch ratchet:** `#mission`, `#said`, `#sample` render their own views; single matching version string across `<title>`, badge, and footer; zero `"Play clip ·"` on full meetings; zero JS errors; zero broken images; zero horizontal overflow at `1440×900`, `390×844`, `360×800`; mobile headers `<= 64px` (anon and logged-in); **`0` mobile touch targets `< 44px`**; end-to-end subscribe → delivered email preview → one-click unsubscribe → resubscribe passes.

---

## Release History & Scores (Usability / Conversion, 1–10 strict scale)

| Release | Date | Commit | Gate | Desktop Anon (`1440×900`) | Mobile Anon (`390×844`) | Desktop Logged-in (`1440×900`) | Mobile Logged-in (`390×844`) | Key Metrics | Decision |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | --- | --- |
| **v2.9** | 2026-12-29 | `HEAD` | **PASS** (0 fails) | **9.0 / 8.8** | **9.0 / 8.7** | **9.0 / 8.9** | **8.9 / 8.7** | Signed-out fits 1 viewport (`777px` desktop / `730px` mobile), **0 random local news**, 6 verified national topics; mobile headers 57px / 57px; mobile `<44px`: **0 / 0**; e2e email + 1-click unsubscribe verified | **Published** (`>= v2.8` on all 4 views) |
| **v2.8** | 2026-12-29 | `89da99a` | **PASS** (0 fails) | **8.7 / 8.5** | **8.7 / 8.4** | **9.0 / 8.9** | **8.9 / 8.7** | Card #1 top: 426 / 451 / 308 / 341px; mobile headers 57px / 57px; mobile `<44px`: **0 / 0**; zero duplicate desktop Weekly CTA; e2e email + 1-click unsubscribe verified | **Published** (archived at `versions/v2.8/`) |
| **v2.7** | 2026-12-29 | `6c2af00` | **PASS** (0 fails) | **8.2 / 7.8** | **8.2 / 7.6** | **8.7 / 8.5** | **8.2 / 7.8** | Card #1 top: 426 / 451 / 308 / 346px; desktop 1-tap Weekly above fold (`395px`); mobile `<44px`: 5 anon / 3 reg; 0 overflow / 0 errors | **Published** (archived at `versions/v2.7/`) |
| **v2.6** | 2026-12-29 | `d726595` | **PASS** (baseline) | **8.2 / 7.8** | **8.0 / 7.6** | **8.5 / 7.9** | **8.2 / 7.7** | Card #1 top: 426 / 469 / 308 / 346px; mobile `<44px`: 5 anon / 3 reg; fixed all 5 Dec 29 regressions | **Published** (archived at `versions/v2.6/`) |
| **v2.5** | 2026-12-29 | `f947b0b` | **FAIL** (pre-gate) | 6.5 / 4.5 *(external)* | — | — | — | Stale/clipped quote wall pushed feed off screen 1; dark Sign in button; social-walled anon weekly; missing header/profile Donate; `Play clip · 5:35:00` | **Superseded** (archived at `versions/v2.5/`) |

## Notes on Remaining Structural Ceiling (`v2.9`)

- Prototype UI & conversion flows now hit ~8.9–9.0 across all four views; live `communityone.com` coverage across 5,000+ towns, real video frame thumbnails, and live SMTP delivery are the final production steps.
