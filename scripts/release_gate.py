#!/usr/bin/env python3
"""
CommunityOne Navigator — Automated Release Gate (Ratchet Check)

Runs Playwright regression assertions across Desktop (1440x900), Mobile (390x844),
and Small Mobile (360x800) in both Anonymous and Logged-in states.

Exits 0 ONLY if every hard invariant passes. Exits 1 to block publishing if any
check regresses.

Usage:
  python3 scripts/release_gate.py --version v2.7 [--screenshots /path/to/dir --prefix v27]
"""

import argparse
import http.server
import json
import os
import re
import socketserver
import sys
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent

# Ratchet ceilings from v2.6 baseline (may only stay equal or improve)
BASELINE_LIMITS = {
    "desktop_anon_first_card_top_max": 480,
    "mobile_anon_first_card_top_max": 480,
    "desktop_reg_first_card_top_max": 400,
    "mobile_reg_first_card_top_max": 420,
    "mobile_anon_header_h_max": 64,
    "mobile_anon_under44_max": 5,
    "mobile_reg_under44_max": 3,
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(REPO), **kwargs)

    def log_message(self, format, *args):
        pass


def start_server():
    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, f"http://127.0.0.1:{port}/index.html"


def count_under44(page):
    return page.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('a,button')).filter(el => {
            const r = el.getBoundingClientRect();
            return el.offsetParent !== null && r.width > 0 && r.height > 0 && r.top < 2500;
        });
        const small = els.filter(el => {
            const r = el.getBoundingClientRect();
            return Math.min(r.width, r.height) < 44;
        }).map(el => ({
            text: (el.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 32) || el.getAttribute('aria-label') || el.id,
            w: Math.round(el.getBoundingClientRect().width),
            h: Math.round(el.getBoundingClientRect().height),
        }));
        return { total: els.length, under44: small.length, samples: small.slice(0, 8) };
    }""")


def visible_search_inputs(page):
    return page.evaluate("""() => {
        return Array.from(document.querySelectorAll('input[type="text"], input[type="search"]')).filter(el => {
            const ph = (el.getAttribute('placeholder') || '').toLowerCase();
            if (!ph.includes('town') && !ph.includes('search') && !ph.includes('decision')) return false;
            if (ph.includes('optional')) return false;
            const r = el.getBoundingClientRect();
            return el.offsetParent !== null && r.width > 40 && r.height > 20;
        }).length;
    }""")


def broken_images(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('img'))
        .filter(i => i.offsetParent !== null && (!i.complete || i.naturalWidth === 0))
        .map(i => i.src)""")


def run_gate(expected_version=None, screenshots_dir=None, prefix="gate"):
    httpd, base_url = start_server()
    failures = []
    errors = []
    metrics = {}

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    if screenshots_dir:
        Path(screenshots_dir).mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ------------------------------------------------------------------
        # 1. DESKTOP ANON (1440x900)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"desktop_anon pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"desktop_anon console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_anon_1440.png"), full_page=False)

        da = page.evaluate("""() => {
            const signin = document.getElementById('header-signin-desktop');
            const donate = document.getElementById('header-donate-desktop');
            const heroCta = document.getElementById('hero-weekly-cta');
            const firstArt = document.querySelector('#view-root article');
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            const artsText = Array.from(document.querySelectorAll('#view-root article')).map(a => a.textContent);
            return {
                title: document.title,
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                signinBg: signin ? getComputedStyle(signin).backgroundColor : null,
                donateVisible: !!(donate && donate.getBoundingClientRect().width > 0 && donate.getBoundingClientRect().height >= 40),
                heroCtaText: heroCta ? heroCta.textContent.trim() : null,
                quotesCarouselPresent: !!document.getElementById('home-quotes-carousel'),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardBottom: firstRect ? Math.round(firstRect.bottom) : null,
                hasMay2026: artsText.some(t => /May\\s+\\d+,\\s*2026/.test(t)),
                hasExamplesDateBadge: /Examples\\s*·\\s*Nov–Dec\\s*2026/i.test(document.body.textContent),
                hasPlayClipDot: document.body.textContent.includes('Play clip ·'),
                hasJumpToMeeting: /Jump to [\\d:]+ in meeting/.test(document.body.textContent),
                footerZeffy: !!document.getElementById('footer-donate-zeffy'),
                footerEvery: !!document.getElementById('footer-donate-every'),
                versionPill: document.getElementById('home-version-pill')?.textContent.replace(/\\s+/g, ' ').trim() || '',
                footerHasRelease: (document.body.textContent.match(/Release v[\\d.]+/) || [''])[0],
            };
        }""")
        da["searchInputs"] = visible_search_inputs(page)
        da["brokenImgs"] = broken_images(page)
        da["touch"] = count_under44(page)
        metrics["desktop_anon"] = da

        ver = expected_version
        if not ver:
            m = re.search(r"v\d+\.\d+", da["title"])
            ver = m.group(0) if m else ""

        check(not da["overflow"], "desktop_anon: horizontal overflow detected")
        check(len(da["brokenImgs"]) == 0, f"desktop_anon: broken images {da['brokenImgs']}")
        check(da["signinBg"] == "rgba(0, 0, 0, 0)", f"desktop_anon: Sign in not quiet/transparent ({da['signinBg']})")
        check(da["donateVisible"], "desktop_anon: header Donate link missing or hidden")
        check(da["footerZeffy"] and da["footerEvery"], "desktop_anon: footer Zeffy/Every.org Donate links missing")
        check(da["searchInputs"] == 1, f"desktop_anon: expected 1 visible search input, got {da['searchInputs']}")
        check(not da["quotesCarouselPresent"], "desktop_anon: stale clipped #home-quotes-carousel returned")
        check(da["firstCardTop"] is not None and da["firstCardTop"] <= BASELINE_LIMITS["desktop_anon_first_card_top_max"],
              f"desktop_anon: first decision card too low ({da['firstCardTop']}px > {BASELINE_LIMITS['desktop_anon_first_card_top_max']}px)")
        check(not da["hasMay2026"], "desktop_anon: stale May 2026 card present on front feed")
        check(da["hasExamplesDateBadge"], "desktop_anon: missing 'Examples · Nov–Dec 2026' label")
        check(not da["hasPlayClipDot"], "desktop_anon: dishonest 'Play clip ·' label returned")
        check(da["hasJumpToMeeting"], "desktop_anon: honest 'Jump to <time> in meeting' label missing")
        check(da["heroCtaText"] == "Get weekly email", f"desktop_anon: hero CTA should be 'Get weekly email', got {da['heroCtaText']!r}")
        if ver:
            check(ver in da["title"], f"version mismatch in <title>: expected {ver}, got {da['title']!r}")
            check(ver in da["versionPill"], f"version mismatch in #home-version-pill: expected {ver}, got {da['versionPill']!r}")
            check(f"Release {ver}" == da["footerHasRelease"], f"version mismatch in footer: expected Release {ver}, got {da['footerHasRelease']!r}")

        # Plain-email anon weekly flow (< 30s, no social wall, persists on reload)
        page.click("#hero-weekly-cta")
        page.wait_for_timeout(150)
        wf = page.evaluate("""() => {
            const f = document.getElementById('hero-plain-weekly-form');
            const txt = f ? f.textContent.replace(/\\s+/g, ' ').trim() : '';
            return {
                opened: !!f,
                hasEmail: !!document.getElementById('plain-weekly-email-hero'),
                hasSocialWall: /Google|Facebook|GitHub/.test(txt),
                statesTerms: /Free/i.test(txt) && /Unsubscribe/i.test(txt) && /No account/i.test(txt),
            };
        }""")
        page.fill("#plain-weekly-email-hero", "gate-test@example.com")
        page.fill("#plain-weekly-town-hero", "Tuscaloosa")
        page.click("#hero-plain-weekly-submit")
        page.wait_for_timeout(150)
        sub_ok = page.evaluate("""() => {
            const t = document.getElementById('view-root').textContent;
            return t.includes('gate-test@example.com') && t.includes('Unsubscribe');
        }""")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(200)
        persist_ok = page.evaluate("""() => document.getElementById('view-root').textContent.includes('gate-test@example.com')""")
        metrics["plain_email_flow"] = {**wf, "confirmed": sub_ok, "persisted": persist_ok}

        check(wf["opened"] and wf["hasEmail"], "plain_email: hero CTA failed to open plain email form")
        check(not wf["hasSocialWall"], "plain_email: social login wall detected in anon weekly form")
        check(wf["statesTerms"], "plain_email: missing Free / Unsubscribe / No account notice")
        check(sub_ok and persist_ok, "plain_email: subscription did not confirm or persist across reload")

        # Hash routes: #mission, #said, #sample
        routes = {}
        for h, expect_substr in [("mission", "Our Impact"), ("said", "What people say at meetings"), ("sample", "Sample issue")]:
            page.goto(f"{base_url}#{h}", wait_until="networkidle")
            page.wait_for_timeout(200)
            ok = page.evaluate("(s) => document.getElementById('view-root').textContent.includes(s)", expect_substr)
            routes[h] = ok
            check(ok, f"route #{h} failed to render expected content ({expect_substr!r})")
        metrics["routes"] = routes
        ctx.close()

        # ------------------------------------------------------------------
        # 2. MOBILE ANON (390x844)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"mobile_anon pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"mobile_anon console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_anon_390.png"), full_page=False)

        ma = page.evaluate("""() => {
            const signin = document.getElementById('header-signin-mobile');
            const donate = document.getElementById('header-donate-mobile');
            const firstArt = document.querySelector('#view-root article');
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                headerH: Math.round(document.querySelector('header').getBoundingClientRect().height),
                signinBg: signin ? getComputedStyle(signin).backgroundColor : null,
                donateVisible: !!(donate && donate.getBoundingClientRect().width > 0),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardBottom: firstRect ? Math.round(firstRect.bottom) : null,
                quotesCarouselPresent: !!document.getElementById('home-quotes-carousel'),
            };
        }""")
        ma["searchInputs"] = visible_search_inputs(page)
        ma["brokenImgs"] = broken_images(page)
        ma["touch"] = count_under44(page)
        metrics["mobile_anon"] = ma

        check(not ma["overflow"], "mobile_anon: horizontal overflow at 390px")
        check(len(ma["brokenImgs"]) == 0, f"mobile_anon: broken images {ma['brokenImgs']}")
        check(ma["headerH"] <= BASELINE_LIMITS["mobile_anon_header_h_max"],
              f"mobile_anon: header height regressed ({ma['headerH']}px > {BASELINE_LIMITS['mobile_anon_header_h_max']}px)")
        check(ma["signinBg"] == "rgba(0, 0, 0, 0)", f"mobile_anon: Sign in not quiet/transparent ({ma['signinBg']})")
        check(ma["donateVisible"], "mobile_anon: mobile header Donate missing")
        check(ma["searchInputs"] == 1, f"mobile_anon: expected 1 visible search input, got {ma['searchInputs']}")
        check(not ma["quotesCarouselPresent"], "mobile_anon: stale #home-quotes-carousel returned")
        check(ma["firstCardTop"] is not None and ma["firstCardTop"] <= BASELINE_LIMITS["mobile_anon_first_card_top_max"],
              f"mobile_anon: first decision card too low ({ma['firstCardTop']}px > {BASELINE_LIMITS['mobile_anon_first_card_top_max']}px)")
        check(ma["touch"]["under44"] <= BASELINE_LIMITS["mobile_anon_under44_max"],
              f"mobile_anon: <44px controls regressed ({ma['touch']['under44']} > {BASELINE_LIMITS['mobile_anon_under44_max']})")
        ctx.close()

        # ------------------------------------------------------------------
        # 3. SMALL MOBILE ANON (360x800)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"small_mobile pageerror: {e}"))
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(250)
        sm_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        metrics["small_mobile_360"] = {"overflow": sm_overflow}
        check(not sm_overflow, "small_mobile_360: horizontal overflow at 360px")
        ctx.close()

        # ------------------------------------------------------------------
        # 4. DESKTOP LOGGED-IN (1440x900)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"desktop_reg pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"desktop_reg console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.evaluate("""() => {
            state.user = { ...DEMO_USER };
            state.townId = 'tuscaloosa';
            state.followedTowns = { tuscaloosa: true };
            state.followedTopics = { 'Housing & Zoning': true };
            state.weeklySubscribedTowns = {};
            state.feedFilter = 'Following';
            state.view = 'feed';
            renderAll();
        }""")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reg_1440.png"), full_page=False)

        page.locator('button[aria-label^="Account profile menu"]').click()
        page.wait_for_timeout(120)
        dr = page.evaluate("""() => {
            const firstArt = document.querySelector('#view-root article');
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            const weeklyBtn = Array.from(document.querySelectorAll('#desktop-profile-town-card button'))
                .find(b => /Turn on .*Weekly/i.test(b.textContent));
            const weeklyRect = weeklyBtn ? weeklyBtn.getBoundingClientRect() : null;
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                heroGone: !document.getElementById('signed-out-home-banner'),
                headerDonate: !!(document.getElementById('header-donate-desktop')?.getBoundingClientRect().width > 0),
                profileMenuDonate: !!document.getElementById('profile-donate-link'),
                profileCardDonate: !!(document.getElementById('desktop-profile-town-card')?.textContent.includes('Donate')),
                footerDonate: !!document.getElementById('footer-donate-zeffy'),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardLocal: !!(firstArt && firstArt.textContent.includes('Tuscaloosa')),
                weeklyBtnAboveFold: !!(weeklyRect && weeklyRect.bottom <= window.innerHeight),
                weeklyBtnBottom: weeklyRect ? Math.round(weeklyRect.bottom) : null,
                hasPlayClipDot: document.body.textContent.includes('Play clip ·'),
            };
        }""")
        page.locator('button[aria-label^="Account profile menu"]').click()
        page.wait_for_timeout(80)
        one_tap_ok = page.evaluate("""() => {
            const btn = Array.from(document.querySelectorAll('#desktop-profile-town-card button'))
                .find(b => /Turn on .*Weekly/i.test(b.textContent));
            if (!btn) return false;
            btn.click();
            return !!state.weeklySubscribedTowns.tuscaloosa;
        }""")
        dr["oneTapWeekly"] = one_tap_ok
        dr["searchInputs"] = visible_search_inputs(page)
        dr["brokenImgs"] = broken_images(page)
        metrics["desktop_reg"] = dr

        check(not dr["overflow"], "desktop_reg: horizontal overflow")
        check(dr["heroGone"], "desktop_reg: signed-out hero banner still visible when logged in")
        check(dr["headerDonate"] and dr["profileMenuDonate"] and dr["profileCardDonate"] and dr["footerDonate"],
              "desktop_reg: Donate missing from header, profile menu, profile card, or footer")
        check(dr["firstCardLocal"], "desktop_reg: first card is not from followed town (Tuscaloosa)")
        check(dr["firstCardTop"] is not None and dr["firstCardTop"] <= BASELINE_LIMITS["desktop_reg_first_card_top_max"],
              f"desktop_reg: first decision card too low ({dr['firstCardTop']}px)")
        check(dr["weeklyBtnAboveFold"], f"desktop_reg: 1-tap Weekly button fell below fold (bottom={dr['weeklyBtnBottom']}px > 900px)")
        check(dr["oneTapWeekly"], "desktop_reg: 1-tap Weekly toggle failed")
        check(not dr["hasPlayClipDot"], "desktop_reg: dishonest 'Play clip ·' returned")
        check(dr["searchInputs"] == 1, f"desktop_reg: expected 1 visible search input, got {dr['searchInputs']}")
        ctx.close()

        # ------------------------------------------------------------------
        # 5. MOBILE LOGGED-IN (390x844)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"mobile_reg pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"mobile_reg console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.evaluate("""() => {
            state.user = { ...DEMO_USER };
            state.townId = 'tuscaloosa';
            state.followedTowns = { tuscaloosa: true };
            state.followedTopics = { 'Housing & Zoning': true };
            state.weeklySubscribedTowns = {};
            state.feedFilter = 'Following';
            state.view = 'feed';
            renderAll();
        }""")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reg_390.png"), full_page=False)

        mr = page.evaluate("""() => {
            const firstArt = document.querySelector('#view-root article');
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            const profileCard = document.getElementById('signed-in-profile-card');
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                heroGone: !document.getElementById('signed-out-home-banner'),
                headerDonate: !!(document.getElementById('header-donate-mobile')?.getBoundingClientRect().width > 0),
                mobileProfileCardDonate: !!(profileCard && profileCard.textContent.includes('Donate')),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardBottom: firstRect ? Math.round(firstRect.bottom) : null,
                firstCardLocal: !!(firstArt && firstArt.textContent.includes('Tuscaloosa')),
                hasPlayClipDot: document.body.textContent.includes('Play clip ·'),
            };
        }""")
        mr["searchInputs"] = visible_search_inputs(page)
        mr["brokenImgs"] = broken_images(page)
        mr["touch"] = count_under44(page)
        metrics["mobile_reg"] = mr

        check(not mr["overflow"], "mobile_reg: horizontal overflow at 390px")
        check(len(mr["brokenImgs"]) == 0, f"mobile_reg: broken images {mr['brokenImgs']}")
        check(mr["heroGone"], "mobile_reg: signed-out hero banner still visible")
        check(mr["headerDonate"], "mobile_reg: header Donate missing")
        check(mr["mobileProfileCardDonate"], "mobile_reg: mobile signed-in profile card missing Donate link")
        check(mr["firstCardLocal"], "mobile_reg: first card is not from followed town (Tuscaloosa)")
        check(mr["firstCardTop"] is not None and mr["firstCardTop"] <= BASELINE_LIMITS["mobile_reg_first_card_top_max"],
              f"mobile_reg: first card too low ({mr['firstCardTop']}px)")
        check(mr["touch"]["under44"] <= BASELINE_LIMITS["mobile_reg_under44_max"],
              f"mobile_reg: <44px controls regressed ({mr['touch']['under44']} > {BASELINE_LIMITS['mobile_reg_under44_max']})")
        check(not mr["hasPlayClipDot"], "mobile_reg: dishonest 'Play clip ·' returned")
        ctx.close()

        browser.close()

    httpd.shutdown()

    if errors:
        failures.extend(errors)

    report = {
        "status": "PASS" if not failures else "FAIL",
        "version": ver,
        "failure_count": len(failures),
        "failures": failures,
        "metrics": metrics,
    }
    print(json.dumps(report, indent=2))
    return 0 if not failures else 1


def main():
    parser = argparse.ArgumentParser(description="CommunityOne Navigator release regression gate")
    parser.add_argument("--version", help="Expected release version string (e.g. v2.7)")
    parser.add_argument("--screenshots", help="Optional directory to save 4-quadrant screenshots")
    parser.add_argument("--prefix", default="gate", help="Filename prefix for saved screenshots")
    args = parser.parse_args()
    sys.exit(run_gate(args.version, args.screenshots, args.prefix))


if __name__ == "__main__":
    main()
