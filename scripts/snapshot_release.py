#!/usr/bin/env python3
"""
CommunityOne Navigator — Release Snapshot & Version Archive Generator.

Builds immutable live HTML snapshots under ./versions/<tag>/index.html directly
from git commits and generates ./versions/index.html so any past release can be
opened and tested on GitHub Pages.

Usage:
  python3 scripts/snapshot_release.py
"""

from __future__ import annotations

import html
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSIONS_DIR = REPO_ROOT / "versions"
REPO_SLUG = "jcbowyer/navigator-homepage-prototype"

LATEST_VERSION = "v2.28"

# Ordered newest-first. `sha: None` represents the current live index.html (HEAD / working copy).
RELEASES = [
    {
        "tag": "v2.28",
        "sha": None,
        "date": "2027-01-01",
        "badge": "Latest",
        "title": "Service First, Donate After Value: Unified 1-Step Registration, Local Decisions First & 1-Step My Block",
        "summary": (
            "Unified all signup paths into ONE fast (<30s) registration process with weekly email built in, "
            "carried searched/browsed towns automatically with zero re-asking, removed all separate plain-email "
            "front doors and developer OAuth providers (GitHub removed; Email + Google/Facebook only), "
            "put local decisions first on signed-out Home with viral/national below, upgraded My Block to "
            "true 1-step setup that is never empty for fresh members, clearly labeled Demo sign-in, and "
            "standardized Donate on one processor (PayPal Giving Fund, one-time default) shown only after value."
        ),
        "highlights": [
            "ONE registration process only: email + Google/Facebook (GitHub removed), searched/browsed town carried automatically, Sunday Weekly built in, Demo sign-in clearly labeled",
            "Signed-out Home puts fresh dated local decisions FIRST, with Top 10 Reels & national highlights below",
            "Logged-in lands on My Block with real records (never empty for fresh members), 1-step inline block setup, and visible Weekly status/manage on desktop & mobile",
            "Donate only after value (post-registration, after reading a record, Mission & footers), never in header, using ONE working processor (PayPal Giving Fund, one-time default)",
        ],
    },
    {
        "tag": "v2.27",
        "sha": "345c4bc",
        "date": "2027-01-01",
        "badge": None,
        "title": "Logged-In Default = Feed → My Block + Clean Your Town (No Inline Explorer)",
        "summary": (
            "Made Feed → My block the default landing view whenever a user signs in, registers, "
            "or reloads an active session, and removed the oversized inline Civic Explorer widget "
            "from the top of Your Town so every town edition opens directly on News & Lead, "
            "Meetings, Events, Officials, and Taxes with a compact 'Explore <Town> ›' link to the "
            "dedicated #explore page. Also tightened mobile padding on the Connections tab."
        ),
        "highlights": [
            "Signing in, completing registration, or reloading while logged in now opens directly on Feed → My block",
            "My block renders practical local answers (Property, Taxes, Services, Next hearing) + strictly local decisions above the fold",
            "Removed the inline Civic Explorer ('Explore across the U.S.') from Your Town; Your Town now opens cleanly on News & Lead with a compact 'Explore <Town> ›' link",
            "Polished mobile padding on the Explorer 'Connections' tab and verified all checks across desktop & 390px mobile",
        ],
    },
    {
        "tag": "v2.26",
        "sha": "04df04a",
        "date": "2027-01-01",
        "badge": None,
        "title": "Civic Explorer Taxonomy: Separate Public Orgs, Businesses & Officials/Speakers",
        "summary": (
            "Clearly separated Public bodies & agencies from Businesses, utilities & applicants (and "
            "Nonprofits & civic groups), and replaced the confusing generic 'Person' grouping with "
            "'Official & speaker' split into Elected officials vs. Public speakers & municipal staff. "
            "Removed fake aggregate rows ('Full Council (15 members)', 'Three Planning Commissioners', "
            "'Full body / Public docket'), stopped attaching arbitrary officials to future upcoming "
            "events, added role/place subtitles and distinct color badges on every card, and grouped "
            "Explorer filter dropdowns with clean <optgroup> sections."
        ),
        "highlights": [
            "Separate 'Public org' vs. 'Business' group-by tabs and color-coded badges (Public body, Business, Nonprofit / Civic)",
            "Real businesses (Flock Safety Inc., SpaceX, Alabama Power Company, ABC Investments Inc.) linked directly to their decisions",
            "'Official & speaker' replaces 'Person' — split cleanly into Elected officials vs. Public speakers & staff with role & town",
            "Zero fake aggregate people ('Full Council', 'Full body / Public docket') and <optgroup>-organized filter selects",
        ],
    },
    {
        "tag": "v2.25",
        "sha": "cc1c3eb",
        "date": "2027-01-01",
        "badge": None,
        "title": "Clean 'Explore by person, place or date ›' Link Below Topics + Footer Explore Link",
        "summary": (
            "Replaced the boxed Explorer callout card on Home with the clean, lightweight teal "
            "underlined link 'Explore by person, place or date ›' sitting directly underneath the "
            "What people are talking about topic list (and below the signed-in feed), and added "
            "'Explore' to both desktop and mobile footer navigation."
        ),
        "highlights": [
            "Replaced the boxed Home Explorer card with a crisp 'Explore by person, place or date ›' link directly under the topic list",
            "Added 'Explore' link to both desktop and mobile footer navigation",
            "Full Sparkline Civic Explorer remains on its own dedicated #explore page",
        ],
    },
    {
        "tag": "v2.24",
        "sha": "f2ee469",
        "date": "2027-01-01",
        "badge": None,
        "title": "Dedicated Civic Explorer Page (#explore) Linked Cleanly from Home (Signed-Out & Logged-In)",
        "summary": (
            "Moved the full Civic Explorer off the Home page onto its own dedicated #explore page "
            "(renderExploreView) and kept Home clean and lightweight with 1-tap links to open it: "
            "a compact 'Open Explorer →' link card on both signed-out and signed-in Home, above-the-fold "
            "'Explorer →' links in the Hero and 'Latest decisions near you' header, and 'Civic Explorer →' "
            "at the top of the desktop right-rail Explore box."
        ),
        "highlights": [
            "Full Sparkline Civic Explorer now lives on its own dedicated #explore page (with ← Back to Home)",
            "Home stays clean and uncluttered (zero inline multi-filter panel and zero random meetings on signed-out Home)",
            "Clear 1-tap Explorer links on both signed-out and signed-in Home (Hero, compact Explorer card, feed header, and right rail)",
            "Verified across 1440x900, 390x844, and 360x800 with zero overflow and zero sub-44px mobile controls",
        ],
    },
    {
        "tag": "v2.23",
        "sha": "24a36e4",
        "date": "2027-01-01",
        "badge": None,
        "title": "Direct 1-Tap Explorer Links Above the Fold (Signed-Out & Logged-In Home + Right Rail)",
        "summary": (
            "Added prominent 1-tap Explorer jump links right above the fold on both signed-out Home "
            "(Hero 'Explorer ↓' link beside 'Get weekly email') and signed-in Home ('Explorer ↓' in "
            "the 'Latest decisions near you' header), plus promoted 'Civic Explorer (List · Map · "
            "Timeline · Connections)' to the #1 link in the desktop right-rail Explore box."
        ),
        "highlights": [
            "Above-the-fold 'Explorer ↓' link in the signed-out Hero on both desktop and mobile (fits on one row at 390px)",
            "Above-the-fold 'Explorer ↓' link in signed-in Home's 'Latest decisions near you' header",
            "Civic Explorer promoted to the #1 link in the desktop right-rail Explore card",
            "Zero random unrelated town meetings or Next Meetings on signed-out Home",
        ],
    },
    {
        "tag": "v2.22",
        "sha": "117e16d",
        "date": "2027-01-01",
        "badge": None,
        "title": "Home Civic Explorer with Sparkline Topic Cards (Logged-In & Signed-Out)",
        "summary": (
            "Removed random unrelated towns' meetings and Next Meetings from signed-out Home and "
            "placed the upgraded Capacities + Notion + Airtable Civic Explorer directly on Home for "
            "both signed-out and signed-in visitors. Features the Any time dropdown, full-width "
            "List | Map | Timeline | Connections view tabs, Group by (Topic, Person, Organization, "
            "Place, Time) teal pills, and amber-top grouped summary cards with decision counts, "
            "newest dates, inline mini teal bar sparklines, and tap-to-expand records."
        ),
        "highlights": [
            "Removed random unrelated towns' meetings & Next Meetings from signed-out Home",
            "Unified Civic Explorer now lives directly on Home for both signed-out and signed-in users",
            "Amber-top grouped summary cards with mini teal activity bar sparklines, decision counts, Newest date, and tap-to-expand records",
            "Full-width List | Map | Timeline | Connections tabs + Any time selector + Group by pills + 7-step geo scope",
        ],
    },
    {
        "tag": "v2.21",
        "sha": "11931b9",
        "date": "2027-01-01",
        "badge": None,
        "title": "Top 10 Reels: Lighter Hollow Green-Outlined Numbers at Bottom-Left",
        "summary": (
            "Moved the Top 10 Reels rank numerals (1-10) to the classic bottom-left position flush "
            "with each portrait poster and lightened them into airy hollow mint-white (#f2faf8) "
            "numerals with crisp CommunityOne green (#0f766e) outlines sitting cleanly in front of "
            "the poster's left edge, keeping the editorial mint-to-white card, Playfair serif titles, "
            "and green bottom view pills."
        ),
        "highlights": [
            "Lighter hollow mint-white numerals (#f2faf8) with crisp CommunityOne green (#0f766e) outlines",
            "Positioned cleanly at the bottom-left flush with each poster edge (never covering speaker faces or centered titles)",
            "Verified across signed-out Home and Reels at 1440x900 and 390x844 with zero overflow or sub-44px controls",
        ],
    },
    {
        "tag": "v2.20",
        "sha": "fdabf9a",
        "date": "2027-01-01",
        "badge": None,
        "title": "Top 10 Reels: Editorial Mint-White Card, Solid Green & White-Outlined Numbers & Green Tags",
        "summary": (
            "Refined the Top 10 Reels shelf on signed-out Home and Reels to match the calm editorial "
            "CommunityOne green-and-white look: soft mint-to-white card container, #0f766e editorial "
            "heading, bold solid CommunityOne teal-green (#0f766e) rank numerals (1-10) with thick "
            "crisp white outlines sitting cleanly in front at the top-left of each portrait poster, "
            "Playfair Display serif poster titles, solid #0f766e bottom view tags, and clean city/date "
            "captions underneath."
        ),
        "highlights": [
            "Solid CommunityOne green (#0f766e) rank numerals (1..10) with thick white outlines sitting cleanly in front at top-left",
            "Soft mint-to-white editorial card container with Playfair serif poster titles and solid #0f766e bottom tags",
            "Full 10 verified public meeting clips on both signed-out Home and signed-out Reels",
        ],
    },
    {
        "tag": "v2.19",
        "sha": "44c0967",
        "date": "2027-01-01",
        "badge": None,
        "title": "Top 10 Reels Polish: Top-Left Rank Overlays & CommunityOne Brand Tag Palette",
        "summary": (
            "Moved the Top 10 Reels rank numerals (1-10) onto the top-left foreground (z-20) of each "
            "poster card so ranks never get clipped behind cards or crowd titles at the bottom, and "
            "replaced the harsh Netflix red tag badges with a harmonious CommunityOne civic brand "
            "palette (teal, bright mint-teal, warm amber, terracotta, slate, cyan-teal, and olive)."
        ),
        "highlights": [
            "Rank numerals (1..10) now overlay cleanly in front at the top-left corner of each poster card",
            "Replaced red tags with a cohesive CommunityOne civic brand palette tuned to the dark espresso card",
            "Verified across signed-out Home & Reels at 1440x900 and 390x844 with zero clipped controls",
        ],
    },
    {
        "tag": "v2.18",
        "sha": "dda95c9",
        "date": "2027-01-01",
        "badge": None,
        "title": "Signed-Out Home & Reels: Netflix-Style Top 10 Reels (Number + Title + Tag)",
        "summary": (
            "Added the full 10-clip 'Top 10 Reels in the U.S.' shelf directly at the top of the "
            "signed-out Home Feed (and on signed-out Reels) using the Netflix Top-10 Number + "
            "Title + Tag format: giant outlined rank numerals (1-10) tucked behind portrait live "
            "council chamber posters with bold overlaid titles and centered crimson topic tags. "
            "All 10 clips are sourced from open-navigator's curated_viral_reel_seed.csv (Chicago, "
            "Ravenna, Pasadena, Worcester, Pemberton, Gun Barrel City, Broken Arrow, Memphis, "
            "Houston ISD, and Long Beach) with 1-tap playback and official YouTube recording links."
        ),
        "highlights": [
            "Top 10 Reels shelf now appears right on signed-out Home above Recent local decisions (and on signed-out Reels)",
            "Netflix Top-10 card format: giant outlined rank numeral (1..10) + portrait chamber poster with bold overlaid title + bottom tag pill",
            "Expanded from 8 to all 10 verified real public meeting clips from curated_viral_reel_seed.csv with cropped chamber frames",
        ],
    },
    {
        "tag": "v2.17",
        "sha": "07670c9",
        "date": "2027-01-01",
        "badge": None,
        "title": "Clean Account Profile Menu (Zero Scrollbar, No Redundant Links)",
        "summary": (
            "Trimmed the bloated account profile dropdown and guest Sign-in popover down to true "
            "account essentials so the menu fits cleanly with zero vertical scrollbar and Sign out "
            "always visible. Removed the redundant 3-column stats bar (Saved/Topics/Alerts) and "
            "duplicate/footer links (Saved Decisions, Our Town Weekly & Alerts, Chat & Contact, "
            "About & Mission), keeping My Town, Weekly Newsletter toggle, Manage towns & topics, "
            "desktop Donate, and Sign out."
        ),
        "highlights": [
            "Zero vertical scrollbar in the profile dropdown — Sign out is always immediately visible",
            "Removed duplicate 3-column stat bar and redundant header/footer links (Saved Decisions, Chat & Contact, About & Mission)",
            "Kept only core account controls: My Town (+ Change), Weekly Newsletter (+ Turn on/off), Manage towns & topics, desktop Donate, and Sign out",
        ],
    },
    {
        "tag": "v2.16",
        "sha": "da0e1c8",
        "date": "2027-01-01",
        "badge": None,
        "title": "Default Home Page Restored to Full Home Feed (Desktop & Mobile)",
        "summary": (
            "Restored the full scrollable Home Feed as the default landing experience on signed-out "
            "Home (matching registered Home and keeping the uncluttered top header with no top-menu "
            "Donate). Below the compact search & weekly-email hero, visitors immediately land in "
            "'Recent local decisions' with topic/split-vote filter tabs and full photo-backdrop "
            "decision cards, paired with Next Meetings, 'What people are talking about' (6 verified "
            "national topics), and 'Unlock My Block' in the desktop right rail and inline mobile stream."
        ),
        "highlights": [
            "Default Home opens directly into the scrollable Home Feed ('Recent local decisions') with photo-backdrop cards and topic filter tabs",
            "First decision headline, town, and vote outcome sit cleanly above the fold on both desktop (1440x900) and mobile (390x844)",
            "Desktop right rail and mobile inline stream surface Next Meetings, 6 verified 'What people are talking about' topics, and Unlock My Block without duplicating the Hero weekly email form",
        ],
    },
    {
        "tag": "v2.15",
        "sha": "03ee01e",
        "date": "2027-01-01",
        "badge": None,
        "title": "Reels Copy Consistency: Rename 'My backyard' Tab & Setup Screen to 'My block'",
        "summary": (
            "Replaced every remaining user-facing 'My backyard' and 'Census tract' / 'Change tract' "
            "label inside Reels and the block-setup confirmation/toasts with consistent plain 'My block' "
            "and 'Change my block' copy while keeping home addresses strictly unstored and preserving "
            "persisted preferences. Added a Playwright gate check to prevent 'My backyard' regressions."
        ),
        "highlights": [
            "Reels top header tab now says 'My block' (matching Home, Explore, and What you follow)",
            "Reels block setup screen, active clip badge, button, and toasts use plain 'My block' / 'Change my block' wording with zero 'Census tract' jargon",
            "Added automated release_gate.py check blocking 'My backyard' or 'Change tract' copy in Reels",
        ],
    },
    {
        "tag": "v2.14",
        "sha": "cc30e39",
        "date": "2027-01-01",
        "badge": None,
        "title": "Logged-Out Reels: Viral Moments Ranked Dark Showcase with Official Recordings",
        "summary": (
            "Redesigned the signed-out Reels landing view into the bold dark 'Viral moments' ranked "
            "showcase shelf (matching the Netflix Top-10 reference design): warm espresso-burgundy card "
            "over crisp light navigation chrome, 'Viral moments' serif header with (i) info note and "
            "'Watch all ->' button, and 8 numbered portrait cards sourced directly from open-navigator's "
            "verified curated_viral_reel_seed.csv (Chicago, Ravenna, Pasadena, Worcester, Pemberton, "
            "Gun Barrel City, Broken Arrow, Memphis) with cropped real council chamber frames, verified "
            "view counts, dates, and 1-tap handoff into the swipe player + official YouTube timestamps."
        ),
        "highlights": [
            "Signed-out Reels opens on the dark 'Viral moments' ranked shelf (1..8) over clean light header/bottom-nav chrome",
            "8 verified public meeting clips from open-navigator's curated_viral_reel_seed.csv with cropped official council chamber stills",
            "Tapping any card or 'Watch all ->' opens the full swipe player with official YouTube timestamp links and a 1-tap '<- Viral' return button",
        ],
    },
    {
        "tag": "v2.13",
        "sha": "aa06e8a",
        "date": "2027-01-01",
        "badge": None,
        "title": "Connected Civic Knowledge Graph: Explore Workspace, Notion Entity Pages & Expandable Graph",
        "summary": (
            "Implemented the unified Capacities + Notion + Airtable information architecture while "
            "preserving Home · Reels · Your Town · Maps navigation: added the Explore workspace inside "
            "Your Town (#explore) with a 7-step Geographic Hierarchy (My block -> Tract -> ZIP -> City -> "
            "County -> State -> National), simultaneous universal filters (Topic, Person, Organization, "
            "Place, Time), Group-by controls, and 4 views (List, Map, Civic Calendar & Historical Timeline, "
            "and Capacities-style Expandable Relationship Graph); added Notion-style Entity Pages "
            "(#entity/<type>/<slug>) with aggregated counts and bidirectional backlinks; and persisted "
            "active Explore filters across Reels and Maps."
        ),
        "highlights": [
            "Universal simultaneous filters (Topic, Person, Organization, Place, Time) + 7-step Geographic Hierarchy ladder",
            "Four synced views in Explore: Grouped List, Affected-Places Map, Upcoming+Historical Civic Timeline, and 2nd-hop Expandable Relationship Graph",
            "Notion-style Entity Pages for Topics, People, Organizations & Places with real aggregated counts and bidirectional backlinks, plus persistent filters across Reels & Maps",
        ],
    },
    {
        "tag": "v2.12",
        "sha": "a61b41c",
        "date": "2026-12-30",
        "badge": None,
        "title": "Verified Donate Links (PayPal Giving Fund Nationwide + ASK_STATES Zeffy Rule)",
        "summary": (
            "Removed every broken Every.org link across the mockup and wired all Donate links to "
            "CommunityOne's verified production URLs matching open-navigator's charitable-solicitation "
            "state rules: PayPal Giving Fund (charity 5964215) with required disclosure everywhere and "
            "for signed-out visitors, plus 0%-fee Zeffy only in registered ASK_STATES (AL, IA, ID, MO, "
            "NE, SD, TX). Preserved the uncluttered top header with zero header Donate links."
        ),
        "highlights": [
            "Removed all broken Every.org URLs across footers, post-conversion cards, Reels, and Weekly email previews",
            "Verified PayPal Giving Fund default nationwide with required charity disclosure",
            "State-aware Zeffy gating matching givingStates.ts (AL, IA, ID, MO, NE, SD, TX only) verified by release_gate.py",
        ],
    },
    {
        "tag": "v2.11",
        "sha": "63f35fb",
        "date": "2026-12-29",
        "badge": None,
        "title": "Cleaner Top Header (No Top-Menu Donate) & Plain 'Find my block' Copy",
        "summary": (
            "Removed Donate from both desktop and mobile top headers so the top menu stays uncluttered "
            "and the CommunityOne logo never clips on narrow phones (keeping Donate with its impact "
            "statement in the footer, profile menu, and profile cards). Replaced technical 'Find tract' "
            "and 'sample Census tract' labels across My Block with plain 'Find my block', 'Save my block', "
            "and readable neighborhood sample chips while still keeping home addresses strictly unstored."
        ),
    },
    {
        "tag": "v2.10",
        "sha": "1857f1d",
        "date": "2026-12-29",
        "badge": "Milestone",
        "title": "My Block Practical Answers, Strictly Local Decisions Near You & Donate Impact Line",
        "summary": (
            "Aligned the entire experience and release gate to the agreed product constitution: "
            "kept the focused single-viewport Anonymous Home (banner, search, plain-email Weekly, "
            "6 verified national topics) and elevated Registered Home with a compact My Block "
            "practical-answers card (Property & Zoning, Where Your Taxes Go, Services, Next Hearing — "
            "census tract only, never storing home addresses), a strictly local 'Latest decisions near "
            "you' feed with zero unrelated out-of-state backfill, clearer Weekly benefits + 1-click "
            "status/management, a concise Donate impact statement in the footer and profile, and "
            "My Block value messaging in Sign in / Register."
        ),
        "highlights": [
            "My Block practical card on Registered Home: Property & Zoning, Taxes, Services & Next Hearing (census tract only)",
            "Latest decisions near you shows ONLY genuinely relevant local records (removed unrelated out-of-state backfill)",
            "Clear Donate impact statement + My Block registration pitch + agreed-requirements release gate",
        ],
    },
    {
        "tag": "v2.9",
        "sha": "6fd42be",
        "date": "2026-12-29",
        "badge": None,
        "title": "Focused Signed-Out Home: Simple Call to Action & 6 National Topics (No Random Local News)",
        "summary": (
            "Simplified the signed-out homepage to match the calm, single-viewport focus of Claude v63: "
            "removed random irrelevant local news cards and the right rail for signed-out visitors, "
            "leading purely with the search bar (+ 1-tap Use my location), plain-email Get weekly email "
            "and See a sample email CTAs, and one clean 'What people are talking about' card featuring "
            "6 verified national topics (Data centers, License plate cameras, Short-term rentals, Gun "
            "control, Pickleball, Water fluoridation). Preserved the end-to-end Sunday email preview + "
            "one-click unsubscribe flow, 1-click Donate, quiet Sign in, 57px mobile headers, 0 sub-44px "
            "mobile targets, and the local-first logged-in feed."
        ),
        "highlights": [
            "Signed-out Home fits in one calm viewport: Hero search + Get weekly email + 6-topic 'What people are talking about' card (no random local news)",
            "Plain-email Weekly + delivered Sunday email preview + working one-click unsubscribe + resubscribe preserved end-to-end",
            "Logged-in Home keeps local-first My town feed, 57px mobile header, above-the-fold 1-tap Weekly & 0 sub-44px targets",
        ],
    },
    {
        "tag": "v2.8",
        "sha": "89da99a",
        "date": "2026-12-29",
        "badge": None,
        "title": "End-to-End Weekly Email + Unsubscribe, Single-Row 57px Mobile Header & Zero Sub-44px Mobile Targets",
        "summary": (
            "Closed the remaining UX and conversion gaps toward 9/10 across all four views and added "
            "a complete end-to-end Weekly email experience: subscribe (plain email for anon, 1-tap for "
            "logged-in) -> open realistic delivered Sunday email addressed to your inbox -> click "
            "one-click unsubscribe in the email footer -> confirmed unsubscribed with 1-click "
            "resubscribe. Also removed the duplicate desktop hero Weekly CTA, added 1-tap Use my "
            "location preview in search, shrank the mobile logged-in header from 115px to 57px with "
            "expandable search, surfaced 1-tap Weekly + Edit follows directly on the My town banner, "
            "and eliminated every sub-44px touch target on mobile."
        ),
        "highlights": [
            "End-to-end Weekly email lifecycle: subscribe -> delivered email preview -> working one-click unsubscribe -> resubscribe",
            "Mobile logged-in header cut from 115px to 57px + 1-tap Weekly above the fold + 0 mobile touch targets under 44px",
            "Zero duplicate desktop Weekly offers + 1-tap Use my location local preview without forcing sign-up",
        ],
    },
    {
        "tag": "v2.7",
        "sha": "6c2af00",
        "date": "2026-12-29",
        "badge": None,
        "title": "Release-Gated Polish: Logged-in My Town & Weekly Above Fold, Tighter 390px Feed & Automated Regression Gate",
        "summary": (
            "First release gated by scripts/release_gate.py and versions/SCORECARD.md so future "
            "updates cannot regress. Moved the logged-in My Town + 1-tap Weekly + Donate card to the "
            "top of the desktop right rail so logged-in conversion beats anonymous above the fold, "
            "added 1-click Donate to the mobile logged-in profile card, and tightened the signed-out "
            "Recent local decisions heading row so 'All meetings →' no longer wraps onto a second "
            "line at 390px (bringing the full first decision card and source above the bottom bar)."
        ),
        "highlights": [
            "Automated Playwright release gate (scripts/release_gate.py) + versioned scorecard (versions/SCORECARD.md) blocking regressions",
            "Desktop logged-in: My Town + 1-tap Weekly + Donate moved to top of right rail (above the fold)",
            "Mobile 390px anon: single-row Recent local decisions header keeps the entire first card + source above the bottom nav",
        ],
    },
    {
        "tag": "v2.6",
        "sha": "d726595",
        "date": "2026-12-29",
        "badge": None,
        "title": "Regression Fix & Simplification: Feed First, Plain-Email Weekly, Quiet Sign In & One-Click Donate",
        "summary": (
            "Fixed the Dec 29 regression without adding bloat: removed the stale clipped quote wall "
            "from signed-out Home and restored fresh Nov–Dec 2026 decision examples first (followed by "
            "Next meetings and Weekly email), demoted Sign in from a solid dark button to a quiet text "
            "link, replaced the anon Weekly social wall with a plain email + one button form (free, "
            "weekly, unsubscribe anytime, never saying 'your town's' before a town is known), added "
            "one-click Donate links in the header, footer, and logged-in profile, labeled full-meeting "
            "timestamps honestly ('Jump to 52:40 in meeting'), and unified all version labels to v2.6."
        ),
        "highlights": [
            "Feed first: fresh Nov–Dec 2026 local decision examples above the fold, then Next meetings and plain-email Weekly",
            "Sign in demoted to a quiet text link; Search + Get weekly email are the clear anon primaries",
            "Plain-email Weekly (no account/social wall for anon, 1 tap for logged-in) + 1-click Donate in header, footer & profile",
        ],
    },
    {
        "tag": "v2.5",
        "sha": "f947b0b",
        "date": "2026-12-29",
        "badge": None,
        "title": "Unified First-Time Registration Flow Across Google, Facebook, GitHub & Email",
        "summary": (
            "Fixed the confusing Register/Sign-in split by unifying Step 1 into a single 'Sign in or "
            "create your account' modal (Google, Facebook, GitHub + Email/Password) with per-provider "
            "first-time account tracking. The first time someone uses ANY provider (Google, Facebook, "
            "GitHub, or Email — from header, Weekly CTA, Following, or Chat), they always complete "
            "Step 2 registration (Name, Towns to follow, 68 searchable Topics, and Our Town Weekly "
            "newsletter opt-in). Returning users on a registered provider sign straight in."
        ),
        "highlights": [
            "First-time sign-in with ANY provider (Google, Facebook, GitHub, or Email) always prompts Step 2 registration",
            "Step 2 collects Name, Towns/Counties to follow, searchable 68 standard Topics, and Our Town Weekly newsletter toggle",
            "Returning users on an already-registered provider/email sign straight in without re-prompting",
        ],
    },
    {
        "tag": "v2.4",
        "sha": "d83c241",
        "date": "2026-12-28",
        "badge": None,
        "title": "Email Registration + Guided Towns, 68-Topic & Newsletter Onboarding",
        "summary": (
            "Added full email + password registration and sign-in alongside Google, Facebook, and "
            "GitHub across the auth modal, header dropdown, Weekly email cards, Following gate, and "
            "Chat sign-in. Upgraded Step 2 registration onboarding so every new account is prompted to "
            "pick towns/counties to follow, search & select from all 68 standard topics, and toggle "
            "Our Town Weekly newsletter delivery to their registered account email (no separate email box)."
        ),
        "highlights": [
            "Email + password Register & Sign in tabs with inline validation alongside Google, Facebook & GitHub",
            "Step 2 registration prompts for (1) towns/counties to follow, (2) searchable 68 standard topics, and (3) Our Town Weekly newsletter toggle",
            "Respects Weekly Email Rules: uses registered account email with zero extra email boxes; pre-checked only from Weekly CTA, opt-in otherwise",
        ],
    },
    {
        "tag": "v2.3",
        "sha": "83de99a",
        "date": "2026-12-28",
        "badge": None,
        "title": "All 68 Standard Topics on 'What People Say at Meetings' with Live Verified Counts",
        "summary": (
            "Expanded 'What people say at meetings' (#said) from 3 hardcoded topics to all 68 official "
            "CommunityOne standard topics with real verified meeting counts from communityone.com/api/search "
            "(Dec 28, 2026) and 21 additional verified meeting_passage transcript excerpts across 15 more "
            "topics. Added a scrollable featured standard-topic rail, an inline searchable & sortable "
            "'All 68 topics' drawer, real-count topic banners, and honest empty-excerpt states."
        ),
        "highlights": [
            "All 68 official standard topics (matching Home, What you follow, and Maps) with real communityone.com meeting counts",
            "Searchable & sortable 'All 68 topics' drawer (Standard order / Most meetings / A–Z) with >= 44px touch targets",
            "21 additional verified meeting_passage spoken excerpts (Battery storage, Solar farms, Water fluoridation, Guns, etc.)",
        ],
    },
    {
        "tag": "v2.2",
        "sha": "858910d",
        "date": "2026-12-28",
        "badge": None,
        "title": "9+ Polish: 44px Touch Targets, Mobile Quote Clearance & 1-Tap In-Feed Weekly Strip",
        "summary": (
            "Closed every remaining usability and conversion gap from the v2.1 audit: tightened "
            "signed-out hero and quote-carousel spacing so the full first quote card clears the "
            "mobile bottom tab bar and pulls Recent decisions into view on desktop, added a right-edge "
            "fade mask to the quote carousel, raised all remaining controls (mobile Search, switcher "
            "tabs, Play clip, Source, carousel arrows, notice buttons) to >= 44px touch targets, and "
            "added a slim, dismissible 1-tap Weekly toggle strip after card 2 for signed-in users with Weekly off."
        ),
        "highlights": [
            "First signed-out quote card now clears the 390px bottom nav completely; soft right-edge fade mask on carousel",
            "All primary interactive controls raised to >= 44px (mobile Search, switcher tabs, Play clip, Source, carousel arrows)",
            "Slim, dismissible 1-tap Weekly toggle strip for logged-in users with Weekly off (zero email inputs)",
        ],
    },
    {
        "tag": "v2.1",
        "sha": "fc1a4c3",
        "date": "2026-12-28",
        "badge": None,
        "title": "Registered Home Redesign: 3-Tab Switcher (My block / My town / National) & Full-Bleed Photo Hero Cards",
        "summary": (
            "Redesigned the registered Home feed to jump straight into content like Facebook, X, and "
            "Claude v52: removed the redundant marketing H1, added an adaptive 3-segment switcher "
            "(My block | My town / My towns / My topics | National) with privacy-first Census tract "
            "support, upgraded all decision cards to high-contrast full-bleed photo hero cards with "
            "clean Details / Save / Share + Source footers, and balanced desktop right-rail Reels (2-up) + Coming Up."
        ),
        "highlights": [
            "Straight-to-feed registered Home with My block | My town / My towns / My topics | National switcher",
            "Full-bleed dark-scrimmed photo hero decision cards showing 2 cards per desktop viewport",
            "Clean dark-teal My town banner + compact Stockbridge nearby fallback + balanced 2-card right-rail Reels",
        ],
    },
    {
        "tag": "v2.0",
        "sha": "72babe7",
        "date": "2026-12-28",
        "badge": None,
        "title": "Consistent Always-Populated Feed (Signed-In & Signed-Out) + Maps 'Meetings & Votes'",
        "summary": (
            "Fixed the empty signed-in Following feed (e.g., Stockbridge, GA) by replacing giant "
            "empty-topic boxes with a compact real-count bar and clearly labeled nearby/U.S. decision "
            "cards right below; added the same consistent scrollable national feed below the 3-bubbles "
            "card and quote carousel on signed-out Home; renamed Maps 'Local Gov' to 'Meetings & Votes'; "
            "added desktop quote carousel arrows; and compacted the mobile Sample Your Town banner."
        ),
        "highlights": [
            "Signed-in Following never shows a dead empty screen — compact notice + clearly labeled nearby & U.S. feed",
            "Signed-out Home flows seamlessly from 3-bubbles card + quote carousel into the consistent scrollable decision feed",
            "Maps 'Local Gov' button renamed to plain-English 'Meetings & Votes' + tighter mobile Your Town sample banner",
        ],
    },
    {
        "tag": "v1.9",
        "sha": "50f86fb",
        "date": "2026-12-28",
        "badge": None,
        "title": "Anonymous Your Town: Live Interactive Sample Edition (Tuscaloosa, AL) Instead of Blur Wall",
        "summary": (
            "Replaced the blurred sign-in wall on anonymous Your Town with a full, live, unblurred "
            "Sample Town Edition (Tuscaloosa, AL) topped by a crisp 'Sample town edition · Not saved' "
            "banner with 'Set your own town →', 'Try another town…', and 'Use my location' controls — "
            "eliminating the duplicate search input and letting guests explore every section freely."
        ),
        "highlights": [
            "Full interactive Tuscaloosa, AL sample edition visible immediately when signed out",
            "Clean non-blocking Sample banner with Set your own town, Try another town, and Use my location",
            "Exactly 1 visible search box on Your Town (in header), zero blur walls, nothing auto-saved",
        ],
    },
    {
        "tag": "v1.8",
        "sha": "cc54ae9",
        "date": "2026-12-28",
        "badge": None,
        "title": "Classic 3-Bubbles 'What People Say' Card, Peeking Quote/Reels Carousel & Version Pill",
        "summary": (
            "Matched the classic homepage aesthetic on signed-out Home: iconic 3-bubbles "
            "'What people say at meetings' link card, horizontal peeking spoken quote cards with "
            "'Hear it at <timestamp>' (Reels) and 'See the meeting' actions + 'Watch Reels (13) →', "
            "plain AI & captions transparency note, and an in-flow 'Version 1.8 · Dec 28 · See all' pill."
        ),
        "highlights": [
            "Iconic 3-bubbles graphic & teal left-border link card for What people say at meetings",
            "Peeking horizontal quote carousel with direct Hear it (Reels) & See the meeting links",
            "Clean in-flow Version Archive pill below the AI transparency note",
        ],
    },
    {
        "tag": "v1.7",
        "sha": "c1878ce",
        "date": "2026-12-28",
        "badge": None,
        "title": "Clean Link Cards on Signed-Out Home (What People Say + Reels)",
        "summary": (
            "Replaced the inline entity bar chart on signed-out Home with stacked link cards for "
            "'What people say at meetings', 'Watch Reels from local meetings', Maps, and Sample Weekly."
        ),
        "highlights": [
            "Stacked link cards for National What People Say + Watch Reels",
            "Compact Maps and Sample Weekly cards below",
            "Zero random town cards on signed-out Home",
        ],
    },
    {
        "tag": "v1.6",
        "sha": "9a47dae",
        "date": "2026-12-28",
        "badge": None,
        "title": "Anonymous Home: Inline National 'What People Are Talking About' Hub",
        "summary": (
            "Removed random small-town decision cards (like Goochland County) from signed-out Home "
            "and added an inline national entity-bar preview linking into 'What people say at meetings'."
        ),
        "highlights": [
            "Zero random town cards or events on signed-out Home",
            "Inline Google/Microsoft/Amazon/Meta/Flock bar preview & topic links",
            "Signed-in Home preserved with user's own town feed, Reels, and Weekly controls",
        ],
    },
    {
        "tag": "v1.5",
        "sha": "3450b34",
        "date": "2026-12-28",
        "badge": None,
        "title": "National Topic Strip on Signed-Out Home + Live Version Archive",
        "summary": (
            "Added the 'What people are talking about nationally' topic filter strip above the "
            "signed-out decision feed and launched the browsable /versions/ release archive."
        ),
        "highlights": [
            "National topic filter pills with real counts across all records",
            "Topic badges on decision cards & 'Upcoming · Nationwide' events rail",
            "Launched /versions/ archive with v0.5 Classic Topic Bubbles through v1.4",
        ],
    },
    {
        "tag": "v1.4",
        "sha": "0179ce7",
        "date": "2026-12-28",
        "badge": None,
        "title": "Simplified Signed-Out Home, Single Search Box & Sample Issue Page",
        "summary": (
            "ESPN/Patch-style signed-out Home with dark town photo banner, exactly one search box "
            "per page, one primary 'Get your town's weekly email' offer, a dedicated Sample Issue "
            "page built from real Tuscaloosa records, and full reload persistence."
        ),
        "highlights": [
            "Dark municipal hall banner with photo credit & prominent search input",
            "Dedicated Sample Issue preview page with real votes and meetings",
            "Reload persistence for signed-in users, followed town, and Weekly toggle",
        ],
    },
    {
        "tag": "v1.3",
        "sha": "50ac723",
        "date": "2026-12-28",
        "badge": None,
        "title": "Frosted Overlays, Blurred Your Town Backdrop & Profile Weekly Status",
        "summary": (
            "Restored frosted-glass overlays and blurred Your Town sample backdrop behind the "
            "guest gate, added default town selection after setup, Brand Kit event badges, and "
            "My Town + Our Town Weekly status with one-tap toggle inside the Profile menu."
        ),
        "highlights": [
            "Profile dropdown & Home rail show My Town and Weekly on/off toggle",
            "Frosted guest overlays over real blurred town preview",
            "Brand Kit badges for upcoming public meetings and civic events",
        ],
    },
    {
        "tag": "v1.2",
        "sha": "49501f9",
        "date": "2026-12-28",
        "badge": None,
        "title": "Principal-UX Declutter & Gated Personalization",
        "summary": (
            "Stripped guest setup clutter from Home, established a clean 6-step decision card "
            "hierarchy, gated personalization cleanly behind registration with an optional "
            "1-screen onboarding, and moved preferences into Profile."
        ),
        "highlights": [
            "Browsing stays free & public; personalization starts on registration",
            "Streamlined 6-step decision cards with progressive disclosure",
            "Optional post-signup town & topics step with zero preselected defaults",
        ],
    },
    {
        "tag": "v1.1",
        "sha": "38c2139",
        "date": "2026-12-28",
        "badge": None,
        "title": "Account-Only Weekly Email Rules",
        "summary": (
            "Enforced all 7 Weekly Email rules: account registration required, zero standalone "
            "email input boxes anywhere, prompt-gated activation only from the Weekly button, "
            "and always-available 'Turn it off' control."
        ),
        "highlights": [
            "Removed every plain email input field across desktop and mobile",
            "Signing in for non-weekly reasons never auto-subscribes",
            "One-tap toggle and 'Turn it off' while signed in",
        ],
    },
    {
        "tag": "v1.0",
        "sha": "43d8121",
        "date": "2026-12-28",
        "badge": None,
        "title": "Post-6-Judge Review Polish & Data Corrections",
        "summary": (
            "Corrected the Goochland roll-call vote attribution (Kemmerly & Dean), populated "
            "Tuscaloosa's town page with real decisions and meetings, put decisions first in "
            "search, fixed mobile modal overlap, and enforced 44px touch targets."
        ),
        "highlights": [
            "Verified roll-call vote names against official records",
            "Populated Tuscaloosa town page & decisions-first search ordering",
            "44px minimum touch targets & mobile bottom-nav spacing fixes",
        ],
    },
    {
        "tag": "v0.9",
        "sha": "7e21ad3",
        "date": "2026-12-27",
        "badge": None,
        "title": "'What People Say at Meetings' — Speakers & Entity Charts",
        "summary": (
            "Added speaker attribution labels (officials with role, public as first name + last "
            "initial, PII scrubbed), horizontal bar charts for companies/organizations and "
            "public figures named in transcripts, and inline clip playback."
        ),
        "highlights": [
            "Everyone / Officials / Staff / Public filters + official search",
            "Separate bar charts for Companies & Organizations vs. Public Figures",
            "Report wrong name control & privacy-safe transcript display",
        ],
    },
    {
        "tag": "v0.8",
        "sha": "e68d7ef",
        "date": "2026-12-27",
        "badge": None,
        "title": "Geographic City Shapes, Numbered Pins & Click-to-Reels Topic Map",
        "summary": (
            "Upgraded the Topic Map with geographic city silhouettes, numbered location pins "
            "linked to matching legend labels, clear Officials view, and one-click jump back "
            "into filtered Reels."
        ),
        "highlights": [
            "Geographic city shapes with numbered pins matched to labels",
            "Dedicated Map & Officials views inside the Reels workspace",
            "Click any topic, pin, or official to return to Reels filtered",
        ],
    },
    {
        "tag": "v0.7",
        "sha": "8db2498",
        "date": "2026-12-27",
        "badge": None,
        "title": "Real Albers USA SVG Maps Explorer (51 States & 67 AL Counties)",
        "summary": (
            "Replaced the square tile grid with a true Albers USA SVG choropleth map covering "
            "all 50 states + DC, 67 Alabama county polygons, 22 Census ACS metrics, and civic "
            "topic & officials map layers."
        ),
        "highlights": [
            "True Albers projection SVG map with state & county drilldown",
            "22 Census ACS socioeconomic metrics alongside civic decision layers",
            "Officials & data center site overlays",
        ],
    },
    {
        "tag": "v0.6",
        "sha": "84ce554",
        "date": "2026-12-27",
        "badge": None,
        "title": "Docked Desktop Reels + Topic Map Workspace & Officials Coalition Map",
        "summary": (
            "Unified desktop Reels and the Topic Map into a single split workspace with a docked "
            "live video player and added an interactive Officials & Votes coalition map."
        ),
        "highlights": [
            "Side-by-side Reels player and interactive Topic Map on desktop",
            "Officials & Votes coalition graph showing voting alignment",
            "Game-style toggleable map overlay that keeps default Reels clean",
        ],
    },
    {
        "tag": "v0.5",
        "sha": "b113d87",
        "date": "2026-12-27",
        "badge": "Topic Bubbles",
        "title": "Expandable Topic Bubbles & 2-Hr Meeting Visual Navigator",
        "summary": (
            "The classic interactive Topic Bubbles release: outer-level visual bubble clusters "
            "across meetings using everyday framing, expandable topic bubbles, a 2-hour meeting "
            "spline brush scrubber, and jump-to-moment Reels playback."
        ),
        "highlights": [
            "Expandable Topic Bubbles visualizer clustering issues across meetings",
            "Everyday-language framing & 2-hour meeting spline brush navigator",
            "Classic light civic layout with full meeting heatmaps & Reels",
        ],
    },
]


def git_show_file(sha: str, filepath: str = "index.html") -> str:
    return subprocess.check_output(
        ["git", "show", f"{sha}:{filepath}"],
        cwd=REPO_ROOT,
    ).decode("utf-8")


def rewrite_asset_paths(source_html: str) -> str:
    """Rewrite root-relative paths so files inside ./versions/<tag>/ load root assets cleanly."""
    out = source_html
    replacements = [
        ("./story-photos/", "../../story-photos/"),
        ("./data/", "../../data/"),
        ("./communityone_logo.svg", "../../communityone_logo.svg"),
        ("./tailwindcss.min.js", "../../tailwindcss.min.js"),
        (
            "https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/",
            "../../story-photos/",
        ),
    ]
    for old, new in replacements:
        out = out.replace(old, new)
    return out


def build_archive_banner(rel: dict) -> str:
    tag = html.escape(rel["tag"])
    sha = html.escape(rel["sha"])
    date = html.escape(rel["date"])
    title = html.escape(rel["title"])
    return (
        f'\n<div id="c1-archive-banner" role="region" aria-label="Archived prototype version" '
        f'style="flex-shrink:0;position:relative;z-index:9999;background:#0F172A;color:#F8FAFC;'
        f'font-family:\'Plus Jakarta Sans\',system-ui,-apple-system,sans-serif;font-size:13px;'
        f'line-height:1.35;padding:7px 14px;border-bottom:1px solid #334155;'
        f'display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 14px;">'
        f'<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;min-width:0;">'
        f'<span style="display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;'
        f'background:#0F766E;color:#FFFFFF;font-weight:700;font-size:11.5px;letter-spacing:0.02em;">'
        f'Archive {tag}</span>'
        f'<span style="color:#E2E8F0;font-weight:600;">{title}</span>'
        f'<span style="color:#94A3B8;font-size:12px;">({date} &middot; {sha})</span>'
        f'</div>'
        f'<div style="display:flex;align-items:center;gap:10px;flex-shrink:0;">'
        f'<a href="../" style="color:#99F6E4;font-weight:600;text-decoration:none;white-space:nowrap;'
        f'padding:4px 8px;border-radius:6px;background:rgba(255,255,255,0.08);">'
        f'&larr; All versions</a>'
        f'<a href="../../" style="color:#0F172A;background:#F8FAFC;font-weight:700;text-decoration:none;'
        f'white-space:nowrap;padding:4px 10px;border-radius:6px;">'
        f'Open latest ({html.escape(LATEST_VERSION)}) &rarr;</a>'
        f'<button type="button" aria-label="Hide archive banner" '
        f'onclick="document.getElementById(\'c1-archive-banner\').remove()" '
        f'style="background:transparent;border:none;color:#94A3B8;cursor:pointer;font-size:16px;'
        f'line-height:1;padding:2px 6px;">&times;</button>'
        f'</div>'
        f'</div>\n'
    )


def inject_banner(source_html: str, banner_html: str) -> str:
    match = re.search(r"<body\b[^>]*>", source_html, flags=re.IGNORECASE)
    if not match:
        return banner_html + source_html
    idx = match.end()
    return source_html[:idx] + banner_html + source_html[idx:]


def write_snapshots() -> int:
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for rel in RELEASES:
        sha = rel["sha"]
        if not sha:
            continue
        raw = git_show_file(sha, "index.html")
        rewritten = rewrite_asset_paths(raw)
        stamped = inject_banner(rewritten, build_archive_banner(rel))
        out_dir = VERSIONS_DIR / rel["tag"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(stamped, encoding="utf-8")
        count += 1
    return count


def build_index_page() -> str:
    cards_html = []
    for rel in RELEASES:
        tag = html.escape(rel["tag"])
        is_latest = rel["sha"] is None
        href = "../" if is_latest else f"./{rel['tag']}/"
        date = html.escape(rel["date"])
        title = html.escape(rel["title"])
        summary = html.escape(rel["summary"])
        sha_label = "HEAD (main)" if is_latest else html.escape(rel["sha"])
        commit_url = (
            f"https://github.com/{REPO_SLUG}/commits/main"
            if is_latest
            else f"https://github.com/{REPO_SLUG}/commit/{rel['sha']}"
        )

        badge_html = ""
        if rel.get("badge") == "Latest":
            badge_html = (
                '<span style="display:inline-flex;align-items:center;padding:3px 10px;'
                'border-radius:999px;background:#0F766E;color:#FFFFFF;font-size:12px;'
                'font-weight:700;">Latest live</span>'
            )
        elif rel.get("badge"):
            badge_html = (
                f'<span style="display:inline-flex;align-items:center;padding:3px 10px;'
                f'border-radius:999px;background:#FEF3C7;color:#92400E;border:1px solid #FDE68A;'
                f'font-size:12px;font-weight:700;">{html.escape(rel["badge"])}</span>'
            )

        bullets = "".join(
            f'<li style="margin:4px 0;color:#334155;">{html.escape(item)}</li>'
            for item in rel.get("highlights", [])
        )

        card_border = "2px solid #0F766E" if is_latest else "1px solid #E2E8F0"
        card_bg = "#F0FDFA" if is_latest else "#FFFFFF"
        if rel.get("badge") == "Topic Bubbles":
            card_border = "1.5px solid #D97706"
            card_bg = "#FFFBEB"

        cards_html.append(f"""
      <article class="rel-card" style="background:{card_bg};border:{card_border};border-radius:16px;padding:20px 22px;box-shadow:0 1px 3px rgba(15,23,42,0.05);">
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
          <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
            <span style="display:inline-flex;align-items:center;padding:3px 11px;border-radius:999px;background:#0F172A;color:#FFFFFF;font-size:13px;font-weight:800;letter-spacing:0.01em;">{tag}</span>
            {badge_html}
            <span style="font-size:13px;color:#64748B;font-weight:500;">{date}</span>
            <a href="{commit_url}" target="_blank" rel="noopener noreferrer" style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#475569;text-decoration:none;background:#F1F5F9;padding:2px 7px;border-radius:6px;border:1px solid #E2E8F0;">{sha_label}</a>
          </div>
          <a href="{href}" class="open-btn" style="display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;padding:0 16px;border-radius:10px;background:{'#0F766E' if is_latest else '#1E293B'};color:#FFFFFF;font-size:14px;font-weight:700;text-decoration:none;white-space:nowrap;">
            {'Open latest' if is_latest else f'Open {tag}'} &rarr;
          </a>
        </div>
        <h2 style="font-family:'Newsreader',Georgia,serif;font-size:22px;line-height:1.25;font-weight:700;color:#0F172A;margin:0 0 8px 0;">{title}</h2>
        <p style="font-size:15px;line-height:1.55;color:#334155;margin:0 0 12px 0;">{summary}</p>
        <ul style="margin:0;padding-left:20px;font-size:14px;line-height:1.45;">
          {bullets}
        </ul>
      </article>""")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Version Archive — CommunityOne Navigator Prototype</title>
  <link rel="icon" type="image/svg+xml" href="../communityone_logo.svg" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,600;0,6..72,700;1,6..72,400&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: #F8FAFC;
      color: #0F172A;
      font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif;
      -webkit-font-smoothing: antialiased;
    }}
    .open-btn:hover {{ opacity: 0.92; }}
    .quick-pill {{
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0 15px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 700;
      text-decoration: none;
    }}
    @media (max-width: 640px) {{
      .hero-title {{ font-size: 28px !important; }}
      .rel-card {{ padding: 16px !important; }}
    }}
  </style>
</head>
<body>
  <header style="background:#FFFFFF;border-bottom:1px solid #E2E8F0;position:sticky;top:0;z-index:20;">
    <div style="max-width:960px;margin:0 auto;padding:10px 16px;display:flex;align-items:center;justify-content:space-between;gap:12px;">
      <a href="../" style="display:inline-flex;align-items:center;gap:10px;text-decoration:none;color:#0F172A;min-height:44px;">
        <img src="../communityone_logo.svg" alt="CommunityOne" style="width:28px;height:28px;display:block;" />
        <span style="font-weight:800;font-size:16px;letter-spacing:-0.01em;">CommunityOne <span style="color:#0F766E;">Navigator</span></span>
      </a>
      <a href="../" class="quick-pill" style="background:#0F766E;color:#FFFFFF;">
        &larr; Back to latest ({html.escape(LATEST_VERSION)})
      </a>
    </div>
  </header>

  <div style="background:#CCFBF1;border-bottom:1px solid #99F6E4;color:#115E59;font-size:13.5px;">
    <div style="max-width:960px;margin:0 auto;padding:8px 16px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">
      <span>A nonprofit, nonpartisan navigator for your local government.</span>
      <span style="font-weight:700;">{len(RELEASES)} interactive releases archived</span>
    </div>
  </div>

  <main style="max-width:960px;margin:0 auto;padding:28px 16px 56px 16px;">
    <section style="margin-bottom:24px;">
      <p style="font-size:12.5px;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;color:#0F766E;margin:0 0 6px 0;">Release History</p>
      <h1 class="hero-title" style="font-family:'Newsreader',Georgia,serif;font-size:36px;line-height:1.15;font-weight:700;color:#0F172A;margin:0 0 10px 0;">Navigator Prototype Versions</h1>
      <p style="font-size:15.5px;line-height:1.55;color:#475569;margin:0 0 18px 0;max-width:720px;">
        Every milestone release is saved as its own live, runnable page from the real git tag so you can compare designs side by side or revisit earlier ideas at any time.
      </p>
      <div style="display:flex;flex-wrap:wrap;gap:10px;">
        <a href="../" class="quick-pill" style="background:#0F766E;color:#FFFFFF;">Open Latest ({html.escape(LATEST_VERSION)}) &rarr;</a>
        <a href="./v0.5/" class="quick-pill" style="background:#FEF3C7;color:#92400E;border:1px solid #F59E0B;">Jump to Classic Topic Bubbles (v0.5) &rarr;</a>
        <a href="https://github.com/{REPO_SLUG}/tags" target="_blank" rel="noopener noreferrer" class="quick-pill" style="background:#FFFFFF;color:#1E293B;border:1px solid #CBD5E1;">View Git Tags on GitHub &nearr;</a>
      </div>
    </section>

    <section aria-label="Archived releases" style="display:flex;flex-direction:column;gap:16px;">
      {"".join(cards_html)}
    </section>
  </main>

  <footer style="border-top:1px solid #E2E8F0;background:#FFFFFF;padding:18px 16px;font-size:13px;color:#64748B;">
    <div style="max-width:960px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">
      <span>CommunityOne &middot; 501(c)(3) Nonprofit &middot; Nonpartisan Civic Archive</span>
      <span>Snapshots generated via <code>scripts/snapshot_release.py</code></span>
    </div>
  </footer>
</body>
</html>
"""


def main() -> int:
    count = write_snapshots()
    index_html = build_index_page()
    (VERSIONS_DIR / "index.html").write_text(index_html, encoding="utf-8")
    print(f"Generated {count} archived snapshots + versions/index.html ({len(RELEASES)} total releases).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
