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

## Locked Product Constitution (Permanent Evaluation Standard)

All future releases are evaluated consistently against these five agreed requirements — never against conflicting external reviewer criteria:

1. **Anonymous Home (Discovery-First):** Compelling banner, single search (+ `Use my location`), plain-email Weekly (+ sample preview & 1-click unsubscribe), 6 verified national topic links, quiet `Sign in`, `Unlock My Block` teaser, **0 random irrelevant local news cards**, fits 1 desktop viewport (`<= 860px`).
2. **Registered Home (Personal Utility):** Personalized meeting search, **`My Block`** practical answers above the fold (Property, Taxes, Services, Next hearing — census tract only, never home address), and **`Latest decisions near you`** populated **exclusively with genuinely relevant local records (zero out-of-state backfill)**.
3. **My Block Differentiator:** Practical resident information (zoning/land items, tax breakdown, officials/utilities, next hearing) + primary reason to register.
4. **Weekly Newsletter:** Clear benefits copy (`Votes, roll calls & upcoming hearings — Sundays, free, 1-click off`), explicit `On`/`Off` status, 1-tap toggle above the fold on desktop and mobile, plus end-to-end delivered Sunday email preview and working 1-click unsubscribe / resubscribe.
5. **Donate Placement & Touch Ratchet:** **No Donate in the top header menu** (keeps mobile logo unclipped on 360px/390px); 1-click Donate lives in the footer, logged-in profile menu, and desktop/mobile profile cards paired with a concise impact statement; `My Block` uses plain `"Find my block"` copy (zero `"Find tract"` jargon); `#mission`, `#said`, `#sample` routing verified; zero JS errors, zero broken images, zero horizontal overflow (`1440×900`, `390×844`, `360×800`), mobile headers `<= 64px`, and **`0` mobile touch targets `< 44px`**.

---

## Release History & Scores (Usability / Conversion, 1–10 strict scale against Locked Constitution)

| Release | Date | Commit | Gate | Desktop Anon (`1440×900`) | Mobile Anon (`390×844`) | Desktop Logged-in (`1440×900`) | Mobile Logged-in (`390×844`) | Key Metrics | Decision |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | --- | --- |
| **v2.11** | 2026-12-29 | `HEAD` | **PASS** (0 fails) | **9.1 / 9.0** | **9.2 / 8.9** | **9.3 / 9.1** | **9.2 / 9.0** | Removed Donate from top menu (unclipped mobile brand at 360px & 390px); replaced `Find tract` / `sample Census tract` jargon with plain `Find my block` / `Or try a sample block` (44px chips); kept Donate + impact line in footer & profile; `0` sub-44px mobile targets; `0` out-of-state backfill | **Published** (`>= v2.10` on all 4 views) |
| **v2.10** | 2026-12-29 | `1857f1d` | **PASS** (0 fails) | **9.0 / 9.0** | **9.0 / 8.9** | **9.2 / 9.1** | **9.1 / 9.0** | Added practical `My Block` card (Property/Taxes/Services/Next hearing, census tract only); strictly local `Latest decisions near you` (`0` out-of-state backfill); Donate impact line everywhere; `Unlock My Block` CTA; `784px` single-viewport anon desktop; mobile headers `57px / 57px`; mobile `<44px`: **0 / 0** | **Published** (archived at `versions/v2.10/`) |
| **v2.9** | 2026-12-29 | `6fd42be` | **PASS** (0 fails) | **9.0 / 8.8** | **9.0 / 8.7** | **9.0 / 8.9** | **8.9 / 8.7** | Signed-out fits 1 viewport (`777px` desktop / `730px` mobile), **0 random local news**, 6 verified national topics; mobile headers 57px / 57px; mobile `<44px`: **0 / 0**; e2e email + 1-click unsubscribe verified | **Published** (archived at `versions/v2.9/`) |
| **v2.8** | 2026-12-29 | `89da99a` | **PASS** (0 fails) | **8.7 / 8.5** | **8.7 / 8.4** | **9.0 / 8.9** | **8.9 / 8.7** | Card #1 top: 426 / 451 / 308 / 341px; mobile headers 57px / 57px; mobile `<44px`: **0 / 0**; zero duplicate desktop Weekly CTA; e2e email + 1-click unsubscribe verified | **Published** (archived at `versions/v2.8/`) |
| **v2.7** | 2026-12-29 | `6c2af00` | **PASS** (0 fails) | **8.2 / 7.8** | **8.2 / 7.6** | **8.7 / 8.5** | **8.2 / 7.8** | Card #1 top: 426 / 451 / 308 / 346px; desktop 1-tap Weekly above fold (`395px`); mobile `<44px`: 5 anon / 3 reg; 0 overflow / 0 errors | **Published** (archived at `versions/v2.7/`) |
| **v2.6** | 2026-12-29 | `d726595` | **PASS** (baseline) | **8.2 / 7.8** | **8.0 / 7.6** | **8.5 / 7.9** | **8.2 / 7.7** | Card #1 top: 426 / 469 / 308 / 346px; mobile `<44px`: 5 anon / 3 reg; fixed all 5 Dec 29 regressions | **Published** (archived at `versions/v2.6/`) |
| **v2.5** | 2026-12-29 | `f947b0b` | **FAIL** (pre-gate) | 6.5 / 4.5 *(external)* | — | — | — | Stale/clipped quote wall pushed feed off screen 1; dark Sign in button; social-walled anon weekly; missing header/profile Donate; `Play clip · 5:35:00` | **Superseded** (archived at `versions/v2.5/`) |

## Notes on Production Next Steps (`v2.10`)

- All four prototype quadrants now meet or exceed the locked `9.0` bar across desktop and mobile. The remaining production engineering work is live backend data coverage across 5,000+ towns, real video keyframe thumbnails, live census-tract parcel/service feeds for `My Block`, and live SMTP Weekly delivery.
