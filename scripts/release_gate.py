#!/usr/bin/env python3
"""
CommunityOne Navigator — Automated Release Gate (Ratchet Check)

Runs Playwright regression assertions across Desktop (1440x900), Mobile (390x844),
and Small Mobile (360x800) in both Anonymous and Logged-in states, including the
full end-to-end Weekly email lifecycle (Subscribe -> Delivered Email Preview ->
One-Click Unsubscribe -> Resubscribe).

Exits 0 ONLY if every hard invariant passes. Exits 1 to block publishing if any
check regresses.

Usage:
  python3 scripts/release_gate.py --version v2.10 [--screenshots /path/to/dir --prefix v210]
"""

import argparse
import http.server
import json
import re
import socketserver
import sys
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent

# Ratchet ceilings (v2.28 baseline: Service first — Local decisions first on anon Home; My Block 1-step inline on logged-in Home)
BASELINE_LIMITS = {
    "desktop_anon_local_top_max": 380,      # Local decisions section sits cleanly above the 1440x900 fold
    "mobile_anon_local_top_max": 420,       # Local decisions section sits cleanly above the 390x844 fold
    "desktop_reg_myblock_bottom_max": 580,  # Practical My Block card (incl. 1-step input when unset) sits cleanly above fold
    "desktop_reg_first_card_top_max": 660,  # First local decision headline & vote visible above the 1440x900 fold
    "mobile_reg_myblock_bottom_max": 620,   # Practical My Block card (incl. 1-step input) visible above the 390x844 fold
    "mobile_reg_first_card_top_max": 710,   # First local decision visible cleanly on 390x844
    "mobile_anon_header_h_max": 64,
    "mobile_reg_header_h_max": 64,
    "mobile_anon_under44_max": 0,
    "mobile_reg_under44_max": 0,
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
        # 1. DESKTOP ANON (1440x900) — TOP 10 REELS + CIVIC EXPLORER + HERO CTA + E2E EMAIL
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
            const locBtn = document.getElementById('hero-use-location-btn');
            const localSec = document.getElementById('anon-local-decisions-section');
            const viralSec = document.getElementById('anon-viral-national-section');
            const localCards = localSec ? localSec.querySelectorAll('article').length : 0;
            const localTop = localSec ? Math.round(localSec.getBoundingClientRect().top) : null;
            const viralTop = viralSec ? Math.round(viralSec.getBoundingClientRect().top) : null;
            const top10 = document.getElementById('home-top10-reels-shelf');
            const top10Cards = top10 ? top10.querySelectorAll('[data-viral-card]').length : 0;
            const inlineExplorer = document.getElementById('town-explore');
            const explorerLinkCard = document.getElementById('home-explorer-link-card');
            const saidCard = document.getElementById('signed-out-what-people-say-card');
            const topicBtns = document.querySelectorAll('#signed-out-topic-grid button').length;
            const rightRailVisible = !!(document.querySelector('.feed-rail-right')?.offsetParent);
            return {
                title: document.title,
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                signinBg: signin ? getComputedStyle(signin).backgroundColor : null,
                headerDonateAbsent: !donate && !/donate/i.test(document.querySelector('header')?.textContent || ''),
                heroCtaVisible: !!(heroCta && heroCta.offsetParent !== null),
                heroCtaText: heroCta ? heroCta.textContent.trim() : null,
                locBtnVisible: !!(locBtn && locBtn.getBoundingClientRect().width >= 44),
                localFirstPresent: !!localSec && localCards >= 3,
                localCards,
                localTop,
                viralTop,
                localBeforeViral: localTop !== null && viralTop !== null && localTop < viralTop,
                top10Present: !!top10,
                top10Cards,
                noPlainEmailCapture: document.querySelectorAll('[id*="plain-weekly-email"]').length === 0,
                noDonateBeforeValue: !document.getElementById('feed-post-conversion-donate'),
                inlineExplorerOnHome: !!inlineExplorer,
                explorerLinkCardPresent: !!explorerLinkCard,
                heroExplorerLink: !!document.getElementById('hero-explorer-link'),
                railExplorerLink: !!document.getElementById('rail-explorer-link'),
                saidCardPresent: !!(saidCard && saidCard.offsetParent !== null),
                topicBtns,
                rightRailVisible,
                quotesCarouselPresent: !!document.getElementById('home-quotes-carousel'),
                unlockMyBlockLink: !!document.getElementById('home-unlock-myblock-link'),
                zeroEveryOrg: document.querySelectorAll('a[href*="every.org"]').length === 0,
                zeroZeffy: document.querySelectorAll('a[href*="zeffy.com"]').length === 0,
                footerPaypalHref: document.getElementById('footer-donate-paypal')?.getAttribute('href') || '',
                footerDonateImpact: !!(document.getElementById('footer-donate-impact') && /recordings|transcripts|nonpartisan/i.test(document.getElementById('footer-donate-impact').textContent)),
                footerPaypalDisclosure: !!(document.getElementById('footer-donate-impact') && /PayPal Giving Fund/i.test(document.getElementById('footer-donate-impact').textContent)),
                versionPill: document.getElementById('home-version-pill')?.textContent.replace(/\\s+/g, ' ').trim() || '',
                footerHasRelease: (document.body.textContent.match(/Release v[\\d.]+/) || [''])[0],
            };
        }""")
        da["searchInputs"] = visible_search_inputs(page)
        da["brokenImgs"] = broken_images(page)
        metrics["desktop_anon"] = da

        ver = expected_version
        if not ver:
            m = re.search(r"v\d+\.\d+", da["title"])
            ver = m.group(0) if m else ""

        check(not da["overflow"], "desktop_anon: horizontal overflow detected")
        check(len(da["brokenImgs"]) == 0, f"desktop_anon: broken images {da['brokenImgs']}")
        check(da["signinBg"] == "rgba(0, 0, 0, 0)", f"desktop_anon: Sign in not quiet/transparent ({da['signinBg']})")
        check(da["headerDonateAbsent"], "desktop_anon: Donate must NOT appear in the top header menu")
        check(da["zeroEveryOrg"] and da["zeroZeffy"], "desktop_anon: must use ONE single processor (PayPal Giving Fund only; zero Every.org or Zeffy)")
        check(da["footerPaypalHref"] == "https://www.paypal.com/us/fundraiser/charity/5964215",
              f"desktop_anon: footer PayPal Giving Fund link missing or invalid ({da['footerPaypalHref']!r})")
        check(da["footerDonateImpact"] and da["footerPaypalDisclosure"],
              "desktop_anon: footer Donate impact statement or PayPal Giving Fund disclosure missing")
        check(da["noDonateBeforeValue"], "desktop_anon: post-conversion Donate card must NOT appear on first visit before value")
        check(da["noPlainEmailCapture"], "desktop_anon: separate plain-email capture must be removed (one registration process only)")
        check(da["unlockMyBlockLink"], "desktop_anon: Unlock My Block link missing from signed-out Home")
        check(da["searchInputs"] == 1, f"desktop_anon: expected 1 visible search input, got {da['searchInputs']}")
        check(da["heroCtaVisible"] and "Register" in (da["heroCtaText"] or ""),
              f"desktop_anon: hero Register CTA missing or mislabeled ({da['heroCtaText']!r})")
        check(da["heroExplorerLink"] and da["railExplorerLink"] and da["explorerLinkCardPresent"],
              f"desktop_anon: Explorer links missing on Home (hero={da['heroExplorerLink']}, rail={da['railExplorerLink']}, card={da['explorerLinkCardPresent']})")
        check(not da["inlineExplorerOnHome"], "desktop_anon: full Civic Explorer must be linked from Home, NOT rendered inline on Home")
        check(da["locBtnVisible"], "desktop_anon: 1-tap Use my location button missing")
        check(da["localFirstPresent"] and da["localBeforeViral"],
              f"desktop_anon: Local decisions must appear FIRST above viral/national (cards={da['localCards']}, localTop={da['localTop']}, viralTop={da['viralTop']})")
        check(da["localTop"] is not None and da["localTop"] <= BASELINE_LIMITS["desktop_anon_local_top_max"],
              f"desktop_anon: Local decisions section sits too low ({da['localTop']}px > {BASELINE_LIMITS['desktop_anon_local_top_max']}px)")
        check(da["top10Present"] and da["top10Cards"] == 10,
              f"desktop_anon: Top 10 Reels shelf must appear below local decisions with 10 cards (got {da['top10Cards']})")
        check(da["rightRailVisible"], "desktop_anon: right rail missing on default Home Feed")
        check(da["saidCardPresent"] and da["topicBtns"] == 6,
              f"desktop_anon: expected What people are talking about card with 6 topics in right rail, got {da['topicBtns']}")
        check(not da["quotesCarouselPresent"], "desktop_anon: stale clipped #home-quotes-carousel returned")
        if ver:
            check(ver in da["title"], f"version mismatch in <title>: expected {ver}, got {da['title']!r}")
            check(ver in da["versionPill"], f"version mismatch in #home-version-pill: expected {ver}, got {da['versionPill']!r}")
            check(f"Release {ver}" == da["footerHasRelease"], f"version mismatch in footer: expected Release {ver}, got {da['footerHasRelease']!r}")

        # End-to-end Unified Registration Flow (<30s):
        # Browse/search a town (Phenix City) -> click Register/Weekly -> town carried through (no re-asking) ->
        # verify ONLY Email + Google/Facebook (NO GitHub/Hugging Face) + clearly labeled Demo sign-in ->
        # submit email -> land on My Block with Weekly ON -> quiet post-registration Donate ask ->
        # preview delivered email -> 1-click unsubscribe -> open a useful record -> quiet post-value Donate note!
        page.evaluate("() => openTownFromSearch('phenix')")
        page.wait_for_timeout(150)
        page.evaluate("() => requestWeeklySubscription('phenix')")
        page.wait_for_timeout(180)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reg_modal_1440.png"), full_page=False)
        reg_modal_ok = page.evaluate("""() => {
            const modal = document.getElementById('auth-modal-body');
            const txt = modal ? modal.textContent : '';
            const oauthBtns = Array.from(modal ? modal.querySelectorAll('[data-oauth-provider]') : []).map(b => b.getAttribute('data-oauth-provider'));
            return {
                opened: !!modal && !document.getElementById('auth-modal').classList.contains('hidden'),
                townCarried: !!document.getElementById('reg-carried-town-pill') && txt.includes('Phenix City, AL'),
                noTownReaskInput: !document.getElementById('reg-place-search'),
                weeklyChecked: document.getElementById('reg-weekly-toggle')?.getAttribute('aria-checked') === 'true',
                hasEmailInput: !!document.getElementById('auth-email-input'),
                oauthOnlyGoogleFb: oauthBtns.length === 2 && oauthBtns.includes('google') && oauthBtns.includes('facebook'),
                noDevProviders: !/GitHub|Hugging Face/i.test(txt),
                demoLabeled: !!(document.getElementById('auth-demo-signin-btn') && /Demo sign-in/i.test(document.getElementById('auth-demo-signin-btn').textContent || '')),
            };
        }""")
        page.fill("#auth-email-input", "resident-e2e@example.com")
        page.click("#auth-email-submit")
        page.wait_for_timeout(250)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_post_reg_myblock_1440.png"), full_page=False)
        post_reg_ok = page.evaluate("""() => {
            const donateCard = document.getElementById('feed-post-conversion-donate');
            const articles = document.querySelectorAll('#view-root article').length;
            return {
                landedOnMyBlock: state.view === 'feed' && state.feedFilter === 'My block',
                townCarriedSaved: state.townId === 'phenix' && !!state.followedTowns.phenix,
                weeklyActivated: !!state.weeklySubscribedTowns.phenix && state.user?.email === 'resident-e2e@example.com',
                hasRealRecords: articles > 0,
                quietPostRegDonate: !!donateCard && donateCard.querySelectorAll('a[href*="paypal.com/us/fundraiser/charity/5964215"]').length === 1 && donateCard.querySelectorAll('a[href*="zeffy.com"]').length === 0,
                weeklyPreviewVisible: !!document.getElementById('desktop-preview-weekly-email'),
            };
        }""")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(200)
        persist_sub = page.evaluate("""() => state.user?.email === 'resident-e2e@example.com' && !!state.weeklySubscribedTowns.phenix && state.feedFilter === 'My block'""")

        # Open delivered Sunday email preview -> verify -> 1-click unsubscribe
        page.click("#desktop-preview-weekly-email")
        page.wait_for_timeout(250)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_email_preview_1440.png"), full_page=False)
        preview_ok = page.evaluate("""() => {
            const env = document.getElementById('weekly-email-envelope');
            const txt = env ? env.textContent : '';
            return {
                hasEnvelope: !!env,
                addressedToUser: txt.includes('resident-e2e@example.com'),
                hasPhenix: txt.includes('Phenix City Weekly'),
                hasUnsubBtn: !!document.getElementById('email-preview-unsubscribe-btn'),
                zeroZeffy: document.querySelectorAll('a[href*="zeffy.com"]').length === 0,
            };
        }""")

        page.click("#email-preview-unsubscribe-btn")
        page.wait_for_timeout(200)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_email_unsub_1440.png"), full_page=False)
        unsub_ok = page.evaluate("""() => {
            const card = document.getElementById('email-unsubscribed-card');
            const txt = card ? card.textContent : '';
            return {
                hasCard: !!card,
                showsEmail: txt.includes('resident-e2e@example.com'),
                stateCleared: !state.weeklySubscribedTowns.phenix,
                hasResubBtn: !!document.getElementById('email-resubscribe-btn'),
            };
        }""")

        # Open a useful decision record -> verify quiet post-value Donate note appears
        page.evaluate("() => openRecordModal('tuscaloosa-laundromat', 'overview')")
        page.wait_for_timeout(150)
        record_donate_ok = page.evaluate("""() => {
            const box = document.getElementById('record-post-value-donate');
            return !!(box && box.querySelector('a[href*="paypal.com/us/fundraiser/charity/5964215"]') && !/zeffy/i.test(box.innerHTML));
        }""")
        page.evaluate("() => closeRecordModal()")

        metrics["e2e_unified_registration"] = {
            "modal": reg_modal_ok,
            "postReg": post_reg_ok,
            "persistedAfterReload": persist_sub,
            "preview": preview_ok,
            "unsubscribed": unsub_ok,
            "recordPostValueDonate": record_donate_ok,
        }
        check(all(reg_modal_ok.values()), f"e2e_reg: unified registration modal check failed {reg_modal_ok}")
        check(all(post_reg_ok.values()), f"e2e_reg: post-registration My Block / Weekly / quiet Donate failed {post_reg_ok}")
        check(persist_sub, "e2e_reg: registered account / Weekly did not persist after reload")
        check(all(preview_ok.values()), f"e2e_reg: delivered email preview incomplete {preview_ok}")
        check(all(unsub_ok.values()), f"e2e_reg: one-click unsubscribe failed {unsub_ok}")
        check(record_donate_ok, "e2e_reg: quiet post-value Donate note missing after reading a useful record")

        # Hash routes: #mission, #said, #sample
        routes = {}
        for h, expect_substr in [("mission", "Our Impact"), ("said", "What people say at meetings"), ("sample", "Tuscaloosa")]:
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
            const brand = document.getElementById('mobile-header-brand');
            const actions = document.getElementById('mobile-header-actions');
            const heroCta = document.getElementById('hero-weekly-cta');
            const localSec = document.getElementById('anon-local-decisions-section');
            const viralSec = document.getElementById('anon-viral-national-section');
            const localCards = localSec ? localSec.querySelectorAll('article').length : 0;
            const localTop = localSec ? Math.round(localSec.getBoundingClientRect().top) : null;
            const viralTop = viralSec ? Math.round(viralSec.getBoundingClientRect().top) : null;
            const top10 = document.getElementById('home-top10-reels-shelf');
            const top10Cards = top10 ? top10.querySelectorAll('[data-viral-card]').length : 0;
            const inlineExplorer = document.getElementById('town-explore');
            const explorerLinkCard = document.getElementById('home-explorer-link-card');
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                headerH: Math.round(document.querySelector('header').getBoundingClientRect().height),
                signinBg: signin ? getComputedStyle(signin).backgroundColor : null,
                headerDonateAbsent: !donate && !/donate/i.test(document.querySelector('header')?.textContent || ''),
                brandUnclipped: !!(brand && actions && brand.getBoundingClientRect().right <= actions.getBoundingClientRect().left + 1),
                heroCtaVisible: !!(heroCta && heroCta.offsetParent !== null),
                heroCtaText: heroCta ? heroCta.textContent.trim() : null,
                localFirstPresent: !!localSec && localCards >= 3,
                localCards,
                localTop,
                viralTop,
                localBeforeViral: localTop !== null && viralTop !== null && localTop < viralTop,
                top10Present: !!top10,
                top10Cards,
                noPlainEmailCapture: document.querySelectorAll('[id*="plain-weekly-email"]').length === 0,
                inlineExplorerOnHome: !!inlineExplorer,
                explorerLinkCardPresent: !!explorerLinkCard,
                heroExplorerLink: !!document.getElementById('hero-explorer-link'),
                topicBtns: document.querySelectorAll('#signed-out-topic-grid-mobile button').length,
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
        check(ma["headerDonateAbsent"], "mobile_anon: Donate must NOT appear in mobile top header")
        check(ma["brandUnclipped"], "mobile_anon: CommunityOne brand overlaps mobile header actions")
        check(ma["heroCtaVisible"] and "Register" in (ma["heroCtaText"] or ""),
              f"mobile_anon: hero Register CTA missing or mislabeled ({ma['heroCtaText']!r})")
        check(ma["noPlainEmailCapture"], "mobile_anon: separate plain-email capture must be removed")
        check(ma["heroExplorerLink"] and ma["explorerLinkCardPresent"],
              f"mobile_anon: Explorer links missing on mobile Home (hero={ma['heroExplorerLink']}, card={ma['explorerLinkCardPresent']})")
        check(not ma["inlineExplorerOnHome"], "mobile_anon: full Civic Explorer must be linked from Home, NOT rendered inline on Home")
        check(ma["searchInputs"] == 1, f"mobile_anon: expected 1 visible search input, got {ma['searchInputs']}")
        check(ma["localFirstPresent"] and ma["localBeforeViral"],
              f"mobile_anon: Local decisions must appear FIRST above viral/national (cards={ma['localCards']}, localTop={ma['localTop']}, viralTop={ma['viralTop']})")
        check(ma["localTop"] is not None and ma["localTop"] <= BASELINE_LIMITS["mobile_anon_local_top_max"],
              f"mobile_anon: Local decisions section sits too low ({ma['localTop']}px > {BASELINE_LIMITS['mobile_anon_local_top_max']}px)")
        check(ma["top10Present"] and ma["top10Cards"] == 10,
              f"mobile_anon: Top 10 Reels shelf must appear below local decisions with 10 cards (got {ma['top10Cards']})")
        check(ma["topicBtns"] == 6, f"mobile_anon: expected 6 national topics in mobile stream, got {ma['topicBtns']}")
        check(ma["touch"]["under44"] <= BASELINE_LIMITS["mobile_anon_under44_max"],
              f"mobile_anon: <44px controls regressed ({ma['touch']['under44']} > {BASELINE_LIMITS['mobile_anon_under44_max']}: {ma['touch']['samples']})")
        ctx.close()

        # ------------------------------------------------------------------
        # 3. SMALL MOBILE ANON (360x800)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"small_mobile pageerror: {e}"))
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(250)
        sm = page.evaluate("""() => {
            const brand = document.getElementById('mobile-header-brand');
            const actions = document.getElementById('mobile-header-actions');
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                brandUnclipped: !!(brand && actions && brand.getBoundingClientRect().right <= actions.getBoundingClientRect().left + 1),
            };
        }""")
        metrics["small_mobile_360"] = sm
        check(not sm["overflow"], "small_mobile_360: horizontal overflow at 360px")
        check(sm["brandUnclipped"], "small_mobile_360: CommunityOne brand clipped at 360px")
        ctx.close()

        # ------------------------------------------------------------------
        # 4. DESKTOP LOGGED-IN (1440x900) — DEMO SIGN-IN + MY BLOCK + FRESH MEMBER NEVER EMPTY
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"desktop_reg pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"desktop_reg console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.evaluate("""() => {
            state.townId = 'tuscaloosa';
            state.followedTowns = { tuscaloosa: true };
            state.followedTopics = { 'Housing & Zoning': true };
            state.weeklySubscribedTowns = {};
            setPreviewAuthState(true);
        }""")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reg_1440.png"), full_page=False)

        page.locator('button[aria-label^="Account profile menu"]').click()
        page.wait_for_timeout(120)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_profile_menu_1440.png"), full_page=False)
        dr = page.evaluate("""() => {
            const articles = Array.from(document.querySelectorAll('#view-root article'));
            const firstArt = articles[0] || null;
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            const myBlock = document.getElementById('my-block-practical-card');
            const myBlockRect = myBlock ? myBlock.getBoundingClientRect() : null;
            const myBlockTxt = myBlock ? myBlock.textContent : '';
            const nearHeader = document.getElementById('latest-decisions-near-you-header');
            const profileCard = document.getElementById('desktop-profile-town-card');
            const weeklyBtn = Array.from(document.querySelectorAll('#desktop-profile-town-card button'))
                .find(b => /Turn on .*Weekly/i.test(b.textContent));
            const weeklyRect = weeklyBtn ? weeklyBtn.getBoundingClientRect() : null;
            const myTownBanner = document.getElementById('reg-mytown-banner');
            const nonLocal = articles.filter(a => !a.textContent.includes('Tuscaloosa')).length;
            const inlineExplorer = document.getElementById('town-explore');
            const explorerLinkCard = document.getElementById('home-explorer-link-card');
            const pop = document.getElementById('profile-menu-popover');
            const popTxt = pop ? pop.innerText || '' : '';
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                defaultIsMyBlockFeed: state.view === 'feed' && state.feedFilter === 'My block' && document.getElementById('feed-tab-my-block')?.getAttribute('aria-selected') === 'true',
                heroGone: !document.getElementById('signed-out-home-banner'),
                headerDonateAbsent: !document.getElementById('header-donate-desktop') && !/donate/i.test(document.querySelector('header')?.innerText || ''),
                zeroEveryOrg: document.querySelectorAll('a[href*="every.org"]').length === 0,
                zeroZeffy: document.querySelectorAll('a[href*="zeffy.com"]').length === 0,
                noUnsolicitedProfileDonate: !document.getElementById('profile-donate-link') && !(profileCard && profileCard.textContent.includes('Donate')),
                footerPaypalHref: document.getElementById('footer-donate-paypal')?.getAttribute('href') || '',
                hasEditFollows: !!(myTownBanner && myTownBanner.textContent.includes('Edit follows')),
                myBlockPresent: !!myBlock,
                myBlockOneStepPresent: !!document.getElementById('my-block-inline-input') && !!document.getElementById('my-block-find-btn'),
                myBlockTilesOk: /Property/.test(myBlockTxt) && /Taxes/.test(myBlockTxt) && /Services/.test(myBlockTxt) && /Next hearing/.test(myBlockTxt) && /Find my block/i.test(myBlockTxt) && !/tract/i.test(myBlockTxt),
                myBlockBottom: myBlockRect ? Math.round(myBlockRect.bottom) : null,
                nearHeaderPresent: !!(nearHeader && /Latest decisions near you/i.test(nearHeader.textContent)),
                articleCount: articles.length,
                nonLocalArticles: nonLocal,
                inlineExplorerOnHome: !!inlineExplorer,
                explorerLinkCardPresent: !!explorerLinkCard,
                regExplorerLink: !!document.getElementById('reg-home-explorer-link'),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardLocal: !!(firstArt && firstArt.textContent.includes('Tuscaloosa')),
                weeklyBtnAboveFold: !!(weeklyRect && weeklyRect.bottom <= window.innerHeight),
                weeklyBtnBottom: weeklyRect ? Math.round(weeklyRect.bottom) : null,
                hasPlayClipDot: document.body.textContent.includes('Play clip ·'),
                profileMenuAudit: pop ? {
                    present: true,
                    hasScrollbar: pop.scrollHeight > pop.clientHeight + 1,
                    scrollH: pop.scrollHeight,
                    clientH: pop.clientHeight,
                    hasDemoBadge: /Demo/i.test(popTxt),
                    hasMyTown: /My Town/i.test(popTxt),
                    hasWeekly: /Weekly Newsletter/i.test(popTxt),
                    hasManage: /Manage towns/i.test(popTxt),
                    hasSignOut: /Sign out/i.test(popTxt),
                    noRedundantClutter: !/Chat & Contact|About & Mission|Saved Decisions/i.test(popTxt),
                } : { present: false },
            };
        }""")
        page.locator('button[aria-label^="Account profile menu"]').click()
        page.wait_for_timeout(80)
        page.locator('#desktop-profile-town-card button', has_text='Turn on Tuscaloosa Weekly').click()
        page.wait_for_timeout(150)
        dr["oneTapWeekly"] = page.evaluate("() => !!state.weeklySubscribedTowns.tuscaloosa && !!document.getElementById('desktop-preview-weekly-email')")
        page.click("#desktop-preview-weekly-email")
        page.wait_for_timeout(200)
        page.click("#email-preview-unsubscribe-btn")
        page.wait_for_timeout(150)
        dr["loggedInEmailUnsub"] = page.evaluate("() => !state.weeklySubscribedTowns.tuscaloosa && !!document.getElementById('email-unsubscribed-card')")
        page.evaluate("() => setView('feed')")
        page.wait_for_timeout(150)
        dr["searchInputs"] = visible_search_inputs(page)
        dr["brokenImgs"] = broken_images(page)

        # Verify fresh member who picks a town with 0 seeded posts (e.g. Austin, TX) NEVER lands on an empty My Block
        dr["freshMemberNeverEmpty"] = page.evaluate("""() => {
            const matches = searchAllJurisdictions('Austin');
            if (!matches.length) return false;
            const aid = ensureTownLoaded(matches[0]);
            state.townId = aid;
            state.followedTowns = { [aid]: true };
            state.backyardTract = null;
            state.feedFilter = 'My block';
            renderAll();
            return document.querySelectorAll('#view-root article').length > 0;
        }""")
        metrics["desktop_reg"] = dr

        check(not dr["overflow"], "desktop_reg: horizontal overflow")
        check(dr["defaultIsMyBlockFeed"], "desktop_reg: default logged-in view must be Feed -> My block")
        check(dr["heroGone"], "desktop_reg: signed-out hero banner still visible when logged in")
        check(dr["headerDonateAbsent"], "desktop_reg: Donate must NOT appear in desktop top header")
        check(dr["zeroEveryOrg"] and dr["zeroZeffy"], "desktop_reg: must use ONE processor only (PayPal Giving Fund)")
        check(dr["noUnsolicitedProfileDonate"], "desktop_reg: Donate must NOT be pushed inside profile dropdown or right-rail account card before value")
        check(dr["footerPaypalHref"] == "https://www.paypal.com/us/fundraiser/charity/5964215",
              f"desktop_reg: footer PayPal Giving Fund link invalid ({dr['footerPaypalHref']!r})")
        check(dr["profileMenuAudit"].get("present")
              and not dr["profileMenuAudit"].get("hasScrollbar")
              and dr["profileMenuAudit"].get("hasDemoBadge")
              and dr["profileMenuAudit"].get("hasMyTown")
              and dr["profileMenuAudit"].get("hasWeekly")
              and dr["profileMenuAudit"].get("hasManage")
              and dr["profileMenuAudit"].get("hasSignOut")
              and dr["profileMenuAudit"].get("noRedundantClutter"),
              f"desktop_reg: profile menu audit failed ({dr['profileMenuAudit']})")
        check(dr["hasEditFollows"], "desktop_reg: Edit follows link missing from My town banner")
        check(dr["myBlockPresent"] and dr["myBlockOneStepPresent"] and dr["myBlockTilesOk"],
              "desktop_reg: practical My Block card missing 1-step inline input or tiles")
        check(dr["myBlockBottom"] is not None and dr["myBlockBottom"] <= BASELINE_LIMITS["desktop_reg_myblock_bottom_max"],
              f"desktop_reg: My Block card extends too low ({dr['myBlockBottom']}px > {BASELINE_LIMITS['desktop_reg_myblock_bottom_max']}px)")
        check(dr["nearHeaderPresent"], "desktop_reg: Latest decisions near you header missing")
        check(dr["articleCount"] > 0 and dr["nonLocalArticles"] == 0,
              f"desktop_reg: unrelated out-of-state articles leaked into My block ({dr['nonLocalArticles']} of {dr['articleCount']})")
        check(dr["freshMemberNeverEmpty"], "desktop_reg: fresh member with new town saw empty My Block feed")
        check(dr["regExplorerLink"] and dr["explorerLinkCardPresent"] and not dr["inlineExplorerOnHome"],
              f"desktop_reg: signed-in Home must link to Explorer, not render it inline (link={dr['regExplorerLink']}, card={dr['explorerLinkCardPresent']}, inline={dr['inlineExplorerOnHome']})")
        check(dr["firstCardLocal"], "desktop_reg: first card is not from followed town (Tuscaloosa)")
        check(dr["firstCardTop"] is not None and dr["firstCardTop"] <= BASELINE_LIMITS["desktop_reg_first_card_top_max"],
              f"desktop_reg: first decision card too low ({dr['firstCardTop']}px)")
        check(dr["weeklyBtnAboveFold"], f"desktop_reg: 1-tap Weekly button fell below fold (bottom={dr['weeklyBtnBottom']}px > 900px)")
        check(dr["oneTapWeekly"], "desktop_reg: 1-tap Weekly toggle or Preview link failed")
        check(dr["loggedInEmailUnsub"], "desktop_reg: logged-in email preview unsubscribe failed")
        check(not dr["hasPlayClipDot"], "desktop_reg: dishonest 'Play clip ·' returned")
        check(dr["searchInputs"] == 1, f"desktop_reg: expected 1 visible search input, got {dr['searchInputs']}")
        ctx.close()

        # ------------------------------------------------------------------
        # 5. MOBILE LOGGED-IN (390x844) + 1-STEP MY BLOCK SETUP
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"mobile_reg pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"mobile_reg console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.evaluate("""() => {
            state.townId = 'tuscaloosa';
            state.followedTowns = { tuscaloosa: true };
            state.followedTopics = { 'Housing & Zoning': true };
            state.weeklySubscribedTowns = {};
            setPreviewAuthState(true);
        }""")
        page.wait_for_timeout(350)

        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reg_390.png"), full_page=False)

        mr = page.evaluate("""() => {
            const articles = Array.from(document.querySelectorAll('#view-root article'));
            const firstArt = articles[0] || null;
            const firstRect = firstArt ? firstArt.getBoundingClientRect() : null;
            const myBlock = document.getElementById('my-block-practical-card');
            const myBlockRect = myBlock ? myBlock.getBoundingClientRect() : null;
            const myBlockTxt = myBlock ? myBlock.textContent : '';
            const nearHeader = document.getElementById('latest-decisions-near-you-header');
            const header = document.querySelector('header');
            const brand = document.getElementById('mobile-header-brand');
            const actions = document.getElementById('mobile-header-actions');
            const searchToggle = document.getElementById('mobile-search-toggle');
            const weeklyBtn = document.getElementById('mobile-mytown-weekly-btn');
            const weeklyRect = weeklyBtn ? weeklyBtn.getBoundingClientRect() : null;
            const nonLocal = articles.filter(a => !a.textContent.includes('Tuscaloosa')).length;
            const inlineExplorer = document.getElementById('town-explore');
            const explorerLinkCard = document.getElementById('home-explorer-link-card');
            return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                defaultIsMyBlockFeed: state.view === 'feed' && state.feedFilter === 'My block' && document.getElementById('feed-tab-my-block')?.getAttribute('aria-selected') === 'true',
                headerH: header ? Math.round(header.getBoundingClientRect().height) : 0,
                brandUnclipped: !!(brand && actions && brand.getBoundingClientRect().right <= actions.getBoundingClientRect().left + 1),
                searchToggleVisible: !!(searchToggle && searchToggle.offsetParent !== null && searchToggle.getBoundingClientRect().height >= 44),
                heroGone: !document.getElementById('signed-out-home-banner'),
                headerDonateAbsent: !document.getElementById('header-donate-mobile') && !/donate/i.test(header?.textContent || ''),
                mobileWeeklyAboveFold: !!(weeklyRect && weeklyRect.width > 0 && weeklyRect.bottom <= 784),
                mobileWeeklyBottom: weeklyRect ? Math.round(weeklyRect.bottom) : null,
                myBlockPresent: !!myBlock,
                myBlockOneStepPresent: !!document.getElementById('my-block-inline-input') && !!document.getElementById('my-block-find-btn'),
                myBlockTilesOk: /Property/.test(myBlockTxt) && /Taxes/.test(myBlockTxt) && /Services/.test(myBlockTxt) && /Next hearing/.test(myBlockTxt) && /Find my block/i.test(myBlockTxt) && !/tract/i.test(myBlockTxt),
                myBlockBottom: myBlockRect ? Math.round(myBlockRect.bottom) : null,
                nearHeaderPresent: !!(nearHeader && /Latest decisions near you/i.test(nearHeader.textContent)),
                articleCount: articles.length,
                nonLocalArticles: nonLocal,
                inlineExplorerOnHome: !!inlineExplorer,
                explorerLinkCardPresent: !!explorerLinkCard,
                regExplorerLink: !!document.getElementById('reg-home-explorer-link'),
                firstCardTop: firstRect ? Math.round(firstRect.top) : null,
                firstCardBottom: firstRect ? Math.round(firstRect.bottom) : null,
                firstCardLocal: !!(firstArt && firstArt.textContent.includes('Tuscaloosa')),
                hasPlayClipDot: document.body.textContent.includes('Play clip ·'),
            };
        }""")
        mr["brokenImgs"] = broken_images(page)
        mr["touch"] = count_under44(page)
        page.click("#mobile-search-toggle")
        page.wait_for_timeout(120)
        mr["searchExpandsOnTap"] = visible_search_inputs(page) == 1
        page.click("#mobile-search-toggle")
        page.wait_for_timeout(100)

        # Test true ONE-STEP My Block setup right from #my-block-inline-input (no confirm screen!)
        page.fill("#my-block-inline-input", "35401")
        page.click("#my-block-find-btn")
        page.wait_for_timeout(200)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_myblock_390.png"), full_page=False)
        mb = page.evaluate("""() => {
            const rootTxt = document.getElementById('view-root')?.textContent || '';
            return {
                savedInOneStep: Boolean(state.backyardTract && state.backyardTract.saved && state.backyardTract.geoid === '01125011402'),
                noSecondConfirmStep: !document.getElementById('backyard-confirm-card'),
                showsBlockLabel: /Downtown Tuscaloosa/i.test(rootTxt),
                noFindTract: !/Find tract|sample Census tract/i.test(rootTxt),
                changeBtnVisible: !!document.getElementById('my-block-toggle-setup-btn'),
            };
        }""")
        mr["myBlockOneStep"] = mb
        metrics["mobile_reg"] = mr

        check(not mr["overflow"], "mobile_reg: horizontal overflow at 390px")
        check(mr["defaultIsMyBlockFeed"], "mobile_reg: default logged-in view must be Feed -> My block")
        check(len(mr["brokenImgs"]) == 0, f"mobile_reg: broken images {mr['brokenImgs']}")
        check(mr["headerH"] <= BASELINE_LIMITS["mobile_reg_header_h_max"],
              f"mobile_reg: header height regressed ({mr['headerH']}px > {BASELINE_LIMITS['mobile_reg_header_h_max']}px)")
        check(mr["brandUnclipped"], "mobile_reg: CommunityOne brand overlaps mobile header actions")
        check(mr["searchToggleVisible"] and mr["searchExpandsOnTap"], "mobile_reg: mobile search icon toggle failed to expand search")
        check(mr["heroGone"], "mobile_reg: signed-out hero banner still visible")
        check(mr["headerDonateAbsent"], "mobile_reg: Donate must NOT appear in mobile top header")
        check(mr["mobileWeeklyAboveFold"], f"mobile_reg: 1-tap Weekly not above fold (bottom={mr['mobileWeeklyBottom']}px)")
        check(mr["myBlockPresent"] and mr["myBlockOneStepPresent"] and mr["myBlockTilesOk"],
              "mobile_reg: practical My Block card missing 1-step inline input or tiles")
        check(mr["myBlockBottom"] is not None and mr["myBlockBottom"] <= BASELINE_LIMITS["mobile_reg_myblock_bottom_max"],
              f"mobile_reg: My Block card extends too low ({mr['myBlockBottom']}px > {BASELINE_LIMITS['mobile_reg_myblock_bottom_max']}px)")
        check(mr["nearHeaderPresent"], "mobile_reg: Latest decisions near you header missing")
        check(mr["articleCount"] > 0 and mr["nonLocalArticles"] == 0,
              f"mobile_reg: unrelated out-of-state articles leaked into My block ({mr['nonLocalArticles']} of {mr['articleCount']})")
        check(mr["regExplorerLink"] and mr["explorerLinkCardPresent"] and not mr["inlineExplorerOnHome"],
              f"mobile_reg: signed-in mobile Home must link to Explorer, not render it inline (link={mr['regExplorerLink']}, card={mr['explorerLinkCardPresent']}, inline={mr['inlineExplorerOnHome']})")
        check(mr["firstCardLocal"], "mobile_reg: first card is not from followed town (Tuscaloosa)")
        check(mr["firstCardTop"] is not None and mr["firstCardTop"] <= BASELINE_LIMITS["mobile_reg_first_card_top_max"],
              f"mobile_reg: first card too low ({mr['firstCardTop']}px)")
        check(mr["touch"]["under44"] <= BASELINE_LIMITS["mobile_reg_under44_max"],
              f"mobile_reg: <44px controls regressed ({mr['touch']['under44']} > {BASELINE_LIMITS['mobile_reg_under44_max']}: {mr['touch']['samples']})")
        check(not mr["hasPlayClipDot"], "mobile_reg: dishonest 'Play clip ·' returned")
        check(all(mb.values()), f"mobile_reg: 1-step My Block setup failed ({mb})")
        ctx.close()

        # ------------------------------------------------------------------
        # 6. DEDICATED CIVIC EXPLORER PAGE (#explore) + NOTION ENTITY PAGES (DESKTOP & MOBILE)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"explore_desktop pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"explore_desktop console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(200)
        # Click the Explorer link on Home to verify direct navigation to standalone #explore page
        page.click("#hero-explorer-link")
        page.wait_for_timeout(250)

        exp = page.evaluate("""() => {
            const sec = document.getElementById('town-explore');
            const geoSteps = Array.from(document.querySelectorAll('#explore-geo-ladder [data-geo-scope]')).map(b => b.getAttribute('data-geo-scope'));
            const groupBtns = Array.from(document.querySelectorAll('[data-explore-groupby]')).map(b => b.getAttribute('data-explore-groupby'));
            const viewBtns = Array.from(document.querySelectorAll('[data-explore-mode]')).map(b => b.getAttribute('data-explore-mode'));
            const sparkCards = sec ? sec.querySelectorAll('[data-explore-group-card]').length : 0;
            const sparkSvgs = sec ? sec.querySelectorAll('[data-explore-group-card] svg').length : 0;
            const connectionsTab = sec ? sec.querySelector('[data-explore-mode="graph"]')?.textContent.trim() : '';
            const timeLabel = document.getElementById('explore-time-select')?.selectedOptions?.[0]?.textContent.trim() || '';
            return {
                present: !!sec,
                dedicatedPage: state.view === 'explore' && !!document.getElementById('explore-back-home-btn'),
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                sparkCards,
                sparkSvgs,
                connectionsTab,
                timeLabel,
                geoSteps,
                groupBtns,
                viewBtns,
                hasUniversalSelects: Boolean(
                    document.getElementById('explore-filter-topic') &&
                    document.getElementById('explore-filter-person') &&
                    document.getElementById('explore-filter-org') &&
                    document.getElementById('explore-filter-place') &&
                    document.getElementById('explore-time-select')
                ),
            };
        }""")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_list_1440.png"), full_page=False)

        # Verify separated Public org, Business, and Official & speaker grouping + optgroup filters
        page.click('[data-explore-groupby="org"]')
        page.wait_for_timeout(120)
        exp["publicOrgGroupOk"] = page.evaluate("""() => {
            const body = document.getElementById('explore-view-body')?.textContent || '';
            const cards = document.querySelectorAll('#explore-view-body [data-explore-group-card]').length;
            return cards >= 4 && body.includes('Public body') && !body.includes('Flock Safety Inc.');
        }""")
        page.click('[data-explore-groupby="business"]')
        page.wait_for_timeout(120)
        exp["businessGroupOk"] = page.evaluate("""() => {
            const body = document.getElementById('explore-view-body')?.textContent || '';
            return body.includes('Businesses, utilities & applicants') && body.includes('Flock Safety Inc.') && body.includes('SpaceX') && body.includes('Alabama Power Company') && body.includes('Nonprofits, schools & civic groups') && !body.includes('Tuscaloosa City Council');
        }""")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_business_1440.png"), full_page=False)

        page.click('[data-explore-groupby="person"]')
        page.wait_for_timeout(120)
        exp["peopleGroupOk"] = page.evaluate("""() => {
            const body = document.getElementById('explore-view-body')?.textContent || '';
            return body.includes('Elected officials') && body.includes('Public speakers & municipal staff') && !/Full Council|Full body|Three Planning Commissioners/i.test(body);
        }""")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_people_1440.png"), full_page=False)

        exp["optgroupsOk"] = page.evaluate("""() => {
            const orgGroups = Array.from(document.querySelectorAll('#explore-filter-org optgroup')).map(g => g.label);
            const perGroups = Array.from(document.querySelectorAll('#explore-filter-person optgroup')).map(g => g.label);
            return orgGroups.length === 3 && perGroups.length === 2;
        }""")
        page.click('[data-explore-groupby="topic"]')
        page.wait_for_timeout(100)

        # Widen to National + Filter by Topic = Data centers, then test Timeline & Expandable Graph
        page.click('[data-geo-scope="national"]')
        page.wait_for_timeout(120)
        page.select_option('#explore-filter-topic', 'Data centers')
        page.wait_for_timeout(150)
        page.click('[data-explore-mode="timeline"]')
        page.wait_for_timeout(150)
        exp["timelineOk"] = page.evaluate("""() => {
            const txt = document.getElementById('explore-view-body')?.textContent || '';
            return txt.includes('Upcoming civic calendar') && txt.includes('Today') && txt.includes('Historical recorded decisions');
        }""")
        if screenshots_dir:
            page.locator("#town-explore").scroll_into_view_if_needed()
            page.wait_for_timeout(120)
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_timeline_1440.png"), full_page=False)

        page.click('[data-explore-mode="graph"]')
        page.wait_for_timeout(150)
        nodes_before = page.evaluate("() => document.querySelectorAll('#explore-relationship-graph svg g').length")
        # Focus a ring-1 neighbor node and expand 2nd-hop connections
        page.evaluate("""() => {
            const chip = Array.from(document.querySelectorAll('#explore-relationship-graph button')).find(b => /Goochland|Cochise|Kemmerly/i.test(b.textContent));
            if (chip) chip.click();
        }""")
        page.wait_for_timeout(120)
        if page.locator('#graph-expand-node-btn').count() > 0:
            page.click('#graph-expand-node-btn')
            page.wait_for_timeout(150)
        nodes_after = page.evaluate("() => document.querySelectorAll('#explore-relationship-graph svg g').length")
        exp["graphNodesBefore"] = nodes_before
        exp["graphNodesAfter"] = nodes_after
        if screenshots_dir:
            page.locator("#town-explore").scroll_into_view_if_needed()
            page.wait_for_timeout(120)
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_graph_1440.png"), full_page=False)

        # Verify persistent filters carry into Maps and Reels
        page.evaluate("() => syncExploreToMaps()")
        page.wait_for_timeout(200)
        exp["persistsToMaps"] = page.evaluate("""() => {
            const bar = document.getElementById('persistent-explore-filter-bar');
            return !!(bar && bar.textContent.includes('Data centers') && state.mapTopic === 'Data centers');
        }""")
        page.evaluate("() => syncExploreToReels()")
        page.wait_for_timeout(200)
        exp["persistsToReels"] = page.evaluate("""() => {
            const bar = document.getElementById('persistent-explore-filter-bar');
            return !!(bar && bar.textContent.includes('Data centers'));
        }""")

        # Open Notion-style Entity Page (Topic + Person)
        page.goto(f"{base_url}#entity/topic/data-centers", wait_until="networkidle")
        page.wait_for_timeout(200)
        exp["entityTopicOk"] = page.evaluate("""() => {
            const root = document.getElementById('entity-page-root');
            const txt = root ? root.textContent : '';
            return !!(root && txt.includes('Data centers') && txt.includes('Bidirectional Connections') && txt.includes('Recorded Decisions') && document.documentElement.scrollWidth <= window.innerWidth);
        }""")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_entity_topic_1440.png"), full_page=False)

        page.goto(f"{base_url}#entity/person/chair-guy-kemmerly", wait_until="networkidle")
        page.wait_for_timeout(200)
        exp["entityPersonOk"] = page.evaluate("""() => {
            const root = document.getElementById('entity-page-root');
            const txt = root ? root.textContent : '';
            return !!(root && txt.includes('Chair Guy Kemmerly') && txt.includes('Bidirectional Connections') && document.documentElement.scrollWidth <= window.innerWidth);
        }""")
        metrics["explore_and_entities"] = exp

        check(exp["present"] and exp["dedicatedPage"] and not exp["overflow"], "explore_desktop: dedicated #explore page missing or overflows")
        check(exp["sparkCards"] >= 4 and exp["sparkSvgs"] >= 4 and exp["connectionsTab"] == "Connections" and exp["timeLabel"] == "Any time",
              f"explore_desktop: sparkline cards / Connections / Any time check failed (cards={exp['sparkCards']}, svgs={exp['sparkSvgs']}, tab={exp['connectionsTab']!r}, time={exp['timeLabel']!r})")
        check(exp["geoSteps"] == ["block", "tract", "zip", "city", "county", "state", "national"],
              f"explore_desktop: 7-step geo hierarchy incomplete ({exp['geoSteps']})")
        check(exp["groupBtns"] == ["topic", "org", "business", "person", "place", "time"],
              f"explore_desktop: Group-by controls incomplete ({exp['groupBtns']})")
        check(exp["publicOrgGroupOk"] and exp["businessGroupOk"] and exp["peopleGroupOk"] and exp["optgroupsOk"],
              f"explore_desktop: Public org / Business / Official & speaker separation failed (public={exp['publicOrgGroupOk']}, biz={exp['businessGroupOk']}, people={exp['peopleGroupOk']}, optgroups={exp['optgroupsOk']})")
        check(exp["viewBtns"] == ["list", "map", "timeline", "graph"],
              f"explore_desktop: List/Map/Timeline/Graph switcher incomplete ({exp['viewBtns']})")
        check(exp["hasUniversalSelects"], "explore_desktop: universal filter controls missing")
        check(exp["timelineOk"], "explore_desktop: Timeline view missing upcoming/today/historical sections")
        check(exp["graphNodesBefore"] >= 3 and exp["graphNodesAfter"] > exp["graphNodesBefore"],
              f"explore_desktop: Relationship graph failed to expand 2nd-hop nodes ({exp['graphNodesBefore']} -> {exp['graphNodesAfter']})")
        check(exp["persistsToMaps"] and exp["persistsToReels"],
              f"explore_desktop: active Explore filters did not persist across Maps/Reels ({exp['persistsToMaps']}, {exp['persistsToReels']})")
        check(exp["entityTopicOk"] and exp["entityPersonOk"],
              f"explore_desktop: Notion-style Entity Pages failed ({exp['entityTopicOk']}, {exp['entityPersonOk']})")
        ctx.close()

        # Mobile 390px check for Dedicated Explore Page (List & Graph) + Entity Page
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"explore_mobile pageerror: {e}"))
        page.goto(f"{base_url}#explore", wait_until="networkidle")
        page.wait_for_timeout(250)
        mob_exp_list_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        mob_exp_touch = count_under44(page)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_list_390.png"), full_page=False)
        page.goto(f"{base_url}#explore/graph", wait_until="networkidle")
        page.wait_for_timeout(250)
        mob_exp_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        if screenshots_dir:
            page.locator("#town-explore").scroll_into_view_if_needed()
            page.wait_for_timeout(120)
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_explore_graph_390.png"), full_page=False)
        page.goto(f"{base_url}#entity/topic/data-centers", wait_until="networkidle")
        page.wait_for_timeout(200)
        mob_ent_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_entity_topic_390.png"), full_page=False)

        # Verify Your Town has ZERO inline Explorer widget and opens cleanly on News & Lead + Explore link
        page.evaluate("() => setView('town', { townId: 'phenix' })")
        page.wait_for_timeout(250)
        yt = page.evaluate("""() => {
            const firstNavBtn = document.querySelector('.town-jump-bar button');
            const exploreLink = document.getElementById('town-open-explore-link');
            const newsSec = document.getElementById('town-news');
            return {
                inlineExplorer: !!document.getElementById('town-explore'),
                firstJumpLabel: firstNavBtn ? firstNavBtn.textContent.trim() : '',
                hasExploreLink: !!exploreLink && /Explore Phenix City/i.test(exploreLink.textContent || ''),
                hasNewsLead: !!newsSec,
                overflow: document.documentElement.scrollWidth > window.innerWidth,
            };
        }""")
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_yourtown_390.png"), full_page=False)

        # Verify clicking Explore Phenix City › opens dedicated #explore scoped to Phenix City
        page.click("#town-open-explore-link")
        page.wait_for_timeout(200)
        yt["exploreLinkOpensTown"] = page.evaluate("""() => {
            const h2 = document.querySelector('#town-explore h2');
            return state.view === 'explore' && state.explore.place === 'phenix' && !!(h2 && /Phenix City/i.test(h2.textContent || ''));
        }""")

        metrics["explore_mobile_390"] = {
            "exploreListOverflow": mob_exp_list_overflow,
            "exploreListUnder44": mob_exp_touch["under44"],
            "exploreOverflow": mob_exp_overflow,
            "entityOverflow": mob_ent_overflow,
            "yourTown": yt,
        }
        check(not mob_exp_list_overflow and mob_exp_touch["under44"] == 0, f"explore_mobile_390: Explore List overflows or has <44px controls ({mob_exp_touch})")
        check(not mob_exp_overflow, "explore_mobile_390: horizontal overflow in Explore Graph at 390px")
        check(not mob_ent_overflow, "explore_mobile_390: horizontal overflow on Entity Page at 390px")
        check(not yt["inlineExplorer"] and yt["firstJumpLabel"] == "News & Lead" and yt["hasExploreLink"] and yt["hasNewsLead"] and not yt["overflow"] and yt["exploreLinkOpensTown"],
              f"your_town_390: Your Town must not embed inline Explorer and must link cleanly to #explore ({yt})")
        ctx.close()

        # ------------------------------------------------------------------
        # 7. LOGGED-OUT REELS VIRAL MOMENTS SHOWCASE (MOBILE 390 & DESKTOP 1440)
        # ------------------------------------------------------------------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"reels_viral_390 pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"reels_viral_390 console.error: {m.text}") if m.type == "error" else None)
        page.goto(f"{base_url}#reels", wait_until="networkidle")
        page.wait_for_timeout(300)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reels_anon_390.png"), full_page=False)

        rv390 = page.evaluate("""() => {
            const box = document.getElementById('reels-viral-showcase');
            const cards = document.querySelectorAll('[data-viral-card]').length;
            const watchAll = document.getElementById('viral-watch-all-btn');
            const infoBtn = document.getElementById('viral-info-btn');
            return {
                present: !!box,
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                lightChrome: !document.body.classList.contains('view-reels'),
                cardCount: cards,
                watchAllText: watchAll ? watchAll.textContent.trim() : '',
                hasInfoBtn: !!infoBtn,
            };
        }""")
        rv390["brokenImgs"] = broken_images(page)
        page.click("#viral-info-btn")
        page.wait_for_timeout(120)
        rv390["infoOpens"] = page.evaluate("() => !!document.getElementById('viral-moments-info-note')")
        # Tap card #2 (Ravenna, OH) -> opens Reels player with official YouTube link & Back button
        page.click('[data-viral-card="2"]')
        page.wait_for_timeout(200)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reels_viral_player_390.png"), full_page=False)
        rv390["playerHandoff"] = page.evaluate("""() => ({
            inPlayer: document.body.classList.contains('view-reels') && !!document.getElementById('reel-shell'),
            hasBackBtn: !!document.getElementById('reel-back-viral-btn'),
            hasOfficialYt: !!document.querySelector('a[href*="youtube.com/watch?v=MrVXTejK4kI"]'),
        })""")
        page.click("#reel-back-viral-btn")
        page.wait_for_timeout(150)
        rv390["returnsToShowcase"] = page.evaluate("() => !!document.getElementById('reels-viral-showcase') && !document.body.classList.contains('view-reels')")
        metrics["reels_viral_anon_390"] = rv390

        check(rv390["present"] and not rv390["overflow"] and rv390["lightChrome"],
              f"reels_viral_390: showcase missing, overflows, or dark chrome leaked ({rv390})")
        check(rv390["cardCount"] == 10, f"reels_viral_390: expected 10 Top 10 reel cards, got {rv390['cardCount']}")
        check(len(rv390["brokenImgs"]) == 0, f"reels_viral_390: broken viral thumbnails {rv390['brokenImgs']}")
        check(rv390["watchAllText"] == "Watch all →" and rv390["hasInfoBtn"] and rv390["infoOpens"],
              f"reels_viral_390: header controls incomplete ({rv390})")
        check(all(rv390["playerHandoff"].values()) and rv390["returnsToShowcase"],
              f"reels_viral_390: player handoff or back button failed ({rv390['playerHandoff']}, back={rv390['returnsToShowcase']})")
        ctx.close()

        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"reels_viral_1440 pageerror: {e}"))
        page.goto(f"{base_url}#reels", wait_until="networkidle")
        page.wait_for_timeout(250)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reels_anon_1440.png"), full_page=False)
        rv1440 = page.evaluate("() => ({ present: !!document.getElementById('reels-viral-showcase'), overflow: document.documentElement.scrollWidth > window.innerWidth })")
        metrics["reels_viral_anon_1440"] = rv1440
        check(rv1440["present"] and not rv1440["overflow"], f"reels_viral_1440: failed ({rv1440})")
        ctx.close()

        # ── 8. LOGGED-IN REELS: "My block" TAB & SETUP COPY (NEVER "My backyard" OR "Change tract") ──
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"reels_myblock_390 pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"reels_myblock_390 console.error: {m.text}") if m.type == "error" else None)
        page.goto(base_url, wait_until="networkidle")
        page.evaluate("""() => {
            state.user = { name: 'Jordan Lee', email: 'jordan@example.com', provider: 'Email' };
            state.backyardTract = null;
            state.reelTab = 'backyard';
            state.reelQueueOverride = null;
            setView('reels');
        }""")
        page.wait_for_timeout(220)
        if screenshots_dir:
            page.screenshot(path=str(Path(screenshots_dir) / f"{prefix}_reels_myblock_390.png"), full_page=False)
        rmb = page.evaluate("""() => {
            const tab = document.getElementById('reel-tab-backyard');
            const panel = document.getElementById('backyard-setup-panel');
            const shell = document.getElementById('reel-shell');
            const shellTxt = (shell ? shell.innerText : '');
            const heading = panel ? (panel.querySelector('h2')?.innerText || '').trim() : '';
            return {
                tabText: tab ? tab.innerText.trim() : '',
                heading,
                hasMyBackyard: /my backyard/i.test(shellTxt),
                hasTractJargon: /census tract|change tract|tract id/i.test(shellTxt),
            };
        }""")
        metrics["reels_myblock_390"] = rmb
        check(rmb["tabText"] == "My block" and rmb["heading"] == "My block" and not rmb["hasMyBackyard"] and not rmb["hasTractJargon"],
              f"reels_myblock_390: Reels must say 'My block' with no 'My backyard' or tract jargon ({rmb})")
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
    parser.add_argument("--version", help="Expected release version string (e.g. v2.9)")
    parser.add_argument("--screenshots", help="Optional directory to save screenshots")
    parser.add_argument("--prefix", default="gate", help="Filename prefix for saved screenshots")
    args = parser.parse_args()
    sys.exit(run_gate(args.version, args.screenshots, args.prefix))


if __name__ == "__main__":
    main()
