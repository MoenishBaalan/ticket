
import re
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError
)

from notify import send_ntfy, send_telegram, send_email


# ============================================================
# CONFIGURATION
# ============================================================

PAGE_WAIT_SECONDS = 8

TARGET_DATE = "2026-12-17"
TARGET_DATE_COMPACT = TARGET_DATE.replace("-", "")

STATE_FILE = Path("seen_shows.json")

PAGES = [
    {
        "name": "Rakki Cinemas - OMR, Kelambakkam",
        "short_name": "Rakki",
        "platform": "BookMyShow",
        "url": (
            "https://in.bookmyshow.com/cinemas/chennai/"
            "rakki-cinemas-omr-kelambakkam/"
            f"buytickets/RAKK/{TARGET_DATE_COMPACT}"
        ),
    },
    {
        "name": "Vettri Theatres - Chrompet",
        "short_name": "Vettri",
        "platform": "TicketNew",
        "url": (
            "https://ticketnew.com/movies/ponneri/"
            "vettri-theatres-rgb-laser-chrompet-chennai-c/"
            f"4891?fromdate={TARGET_DATE}"
        ),
    },
    {
        "name": "Vettri Theatres - Chrompet",
        "short_name": "Vettri",
        "platform": "District",
        "url": (
            "https://www.district.in/movies/"
            "vettri-theatres-rgb-laser-chrompet-chennai-CD4891"
            f"?fromdate={TARGET_DATE}"
        ),
    },
]


# ============================================================
# STATE MANAGEMENT
# ============================================================

def load_seen():

    if not STATE_FILE.exists():
        return set()

    try:
        data = json.loads(
            STATE_FILE.read_text(encoding="utf-8")
        )

        return set(data)

    except (json.JSONDecodeError, OSError, TypeError):

        print("Could not read alert history. Starting fresh.")

        return set()


def save_seen(seen):

    STATE_FILE.write_text(
        json.dumps(sorted(seen), indent=4),
        encoding="utf-8"
    )


# ============================================================
# NOTIFICATIONS
# ============================================================

def send_alert(message, alert_type):

    print("\n" + "=" * 65)
    print("AVENGERS: DOOMSDAY -", alert_type)
    print("=" * 65)

    print(message)

    print("=" * 65)

    channels = [
        ("ntfy", send_ntfy),
        ("Telegram", send_telegram),
        ("Gmail", send_email),
    ]

    for channel_name, function in channels:

        try:

            function(message)

            print(
                channel_name,
                ": notification function completed"
            )

        except Exception as error:

            print(
                channel_name,
                ": notification failed:",
                error
            )


# ============================================================
# RAKKI STATUS TRACKING
# ============================================================

def update_rakki_status(config, status, seen):

    if status is None:
        return

    prefix = (
        f"RAKKI_STATUS|{config['short_name']}|{TARGET_DATE}|"
    )

    previous_status = None

    for item in list(seen):

        if item.startswith(prefix):

            previous_status = item[len(prefix):]

            seen.remove(item)

    if previous_status == status:

        seen.add(prefix + status)

        return

    seen.add(prefix + status)

    save_seen(seen)

    status_messages = {

        "blocked": (
            "BookMyShow returned HTTP 403. "
            "Cloudflare is restricting automated access."
        ),

        "date_unavailable": (
            "BookMyShow opened, but December 17, 2026 "
            "was not detected in the date selector."
        ),

        "error": (
            "The Rakki BookMyShow page could not be checked. "
            "Availability is unknown."
        ),

        "accessible": (
            "The Rakki BookMyShow page is accessible and "
            "December 17, 2026 has been detected."
        )
    }

    if status in ["blocked", "date_unavailable", "error"]:

        message = (

            "RAKKI MONITORING WARNING\n\n"

            f"Theatre: {config['name']}\n"

            f"Platform: {config['platform']}\n"

            f"Target date: {TARGET_DATE}\n\n"

            f"Status: {status.upper()}\n\n"

            f"Details: {status_messages[status]}\n\n"

            "Rakki remains mandatory in the monitor, "
            "but its availability cannot currently be confirmed.\n\n"

            f"Check manually:\n{config['url']}"

        )

        send_alert(
            message,
            "RAKKI STATUS WARNING"
        )

    elif status == "accessible":

        if previous_status in [
            "blocked",
            "date_unavailable",
            "error"
        ]:

            message = (

                "RAKKI MONITORING RESTORED\n\n"

                f"Theatre: {config['name']}\n"

                f"Platform: {config['platform']}\n"

                f"Target date: {TARGET_DATE}\n\n"

                "BookMyShow is accessible and the target "
                "date has been detected.\n\n"

                "Normal movie listing and booking checks "
                "will now continue.\n\n"

                f"Check here:\n{config['url']}"

            )

            send_alert(
                message,
                "RAKKI MONITORING RESTORED"
            )


# ============================================================
# COMMON HELPERS
# ============================================================

def contains_target_movie(text):

    text = (text or "").lower()

    return (
        "avengers" in text
        and "doomsday" in text
    )


def contains_showtime(text):

    if not text:
        return False

    patterns = [

        r"\b\d{1,2}:\d{2}\s*(?:am|pm)\b",

        r"\b\d{1,2}\s*(?:am|pm)\b",

        r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b",

    ]

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in patterns
    )


def has_booking_link(url):

    url = (url or "").lower()

    return any(
        word in url
        for word in [
            "buytickets",
            "seat-layout",
            "booking",
            "checkout",
            "booknow",
        ]
    )


def listing_key(config):

    return (
        f"LISTED|{config['platform']}|"
        f"{config['short_name']}|{TARGET_DATE}"
    )


def booking_key(config, candidate):

    return (
        f"BOOKING_OPEN|{config['platform']}|"
        f"{config['short_name']}|{TARGET_DATE}|"
        f"{candidate['booking_url']}|"
        f"{candidate['showtime']}"
    )


def safe_diagnostics(page, response):

    print("Response URL:", response.url)

    try:
        print("Page title:", page.title())
    except Exception:
        pass

    try:

        body = page.locator("body").inner_text(timeout=5000)

        print(
            "Page text preview:",
            body[:400].replace("\n", " ")
        )

    except Exception:
        pass

    try:

        headers = response.headers

        for name in [
            "server",
            "content-type",
            "cf-ray",
            "x-cache",
        ]:

            if name in headers:

                print(
                    f"{name}: {headers[name]}"
                )

    except Exception:
        pass


# ============================================================
# RAKKI DATE SELECTOR DIAGNOSTICS
# ============================================================

def diagnose_rakki_dates(page):

    print("\n--- RAKKI DATE SELECTOR DIAGNOSTICS ---")

    try:

        data = page.evaluate("""
        () => {

            const elements = Array.from(
                document.querySelectorAll(
                    'button, a, [role="button"], [role="tab"]'
                )
            );

            return elements.map(el => ({

                text: (el.innerText || "").trim(),

                aria: el.getAttribute("aria-label") || "",

                href: el.getAttribute("href") || "",

                disabled:
                    el.disabled === true ||
                    el.getAttribute("aria-disabled") === "true"

            })).filter(item => {

                return /dec|december|17|date|calendar/i.test(
                    item.text + " " +
                    item.aria + " " +
                    item.href
                );

            }).slice(0, 60);
        }
        """)

        if not data:
            print("No date selector elements identified.")

        for item in data:
            print(item)

    except Exception as error:

        print("Date diagnostic error:", error)


def rakki_target_date_visible(page):

    try:

        result = page.evaluate("""
        () => {

            const targetPatterns = [

                /17\\s*dec/i,
                /dec\\s*17/i,
                /17th\\s*dec/i,
                /17\\s*december/i,
                /december\\s*17/i,
                /2026-12-17/i,
                /20261217/i

            ];

            const elements = Array.from(
                document.querySelectorAll(
                    'button, a, [role="button"], [role="tab"], time'
                )
            );

            return elements.some(el => {

                const text = [

                    el.innerText || "",
                    el.getAttribute("aria-label") || "",
                    el.getAttribute("datetime") || "",
                    el.getAttribute("data-date") || "",
                    el.getAttribute("href") || ""

                ].join(" ");

                return targetPatterns.some(pattern =>
                    pattern.test(text)
                );

            });
        }
        """)

        return bool(result)

    except Exception as error:

        print(
            "Could not verify Rakki target date:",
            error
        )

        return False


# ============================================================
# SHARED MOVIE DETECTION
# ============================================================

def extract_movie_entries(page, config):

    theatre = config["short_name"]

    script = """
    (anchors, theatreName) => {

        const results = [];

        const timePattern =
            /\\b\\d{1,2}:\\d{2}\\s*(am|pm)?\\b|\\b\\d{1,2}\\s*(am|pm)\\b/i;

        const bookingPattern =
            /buytickets|seat-layout|booking|checkout|booknow/i;

        const schedulePattern =
            /showtime|show-time|schedule|cinema|screening|session|show-list/i;

        for (const anchor of anchors) {

            const label = (
                (anchor.innerText || "") + " " +
                (anchor.getAttribute("aria-label") || "") + " " +
                (anchor.getAttribute("href") || "")
            ).toLowerCase();

            if (
                !label.includes("avengers") ||
                !label.includes("doomsday")
            ) {
                continue;
            }

            let node = anchor;
            let best = null;

            for (let level = 0; level < 10 && node; level++) {

                const excluded = node.closest(
                    "footer, #bottom-seo-content, " +
                    "[class*='seo'], [class*='footer']"
                );

                if (excluded) {
                    break;
                }

                const text = (node.innerText || "").trim();

                const classInfo = (
                    (node.className &&
                    typeof node.className === "string"
                        ? node.className
                        : "") + " " +
                    (node.id || "")
                ).toLowerCase();

                const links = Array.from(
                    node.querySelectorAll("a")
                );

                const bookingLink = links.find(a =>
                    bookingPattern.test(a.href || "")
                );

                const hasTime = timePattern.test(text);

                const hasTheatre = text.toLowerCase().includes(
                    theatreName.toLowerCase()
                );

                const hasScheduleClass =
                    schedulePattern.test(classInfo);

                const hasScheduleEvidence =
                    hasTime ||
                    Boolean(bookingLink) ||
                    hasScheduleClass;

                if (
                    text.length > 0 &&
                    text.length < 3500 &&
                    (
                        hasTheatre ||
                        hasScheduleEvidence
                    )
                ) {

                    best = {

                        text: text,

                        theatreMatch: hasTheatre,

                        scheduleEvidence: hasScheduleEvidence,

                        bookingUrl: bookingLink
                            ? bookingLink.href
                            : "",

                        movieUrl: anchor.href || "",

                        classInfo: classInfo

                    };

                    if (text.length < 1200) {
                        break;
                    }
                }

                node = node.parentElement;
            }

            if (best) {
                results.push(best);
            }
        }

        return results;
    }
    """

    return page.locator("a").evaluate_all(
        script,
        theatre
    )


# ============================================================
# PLATFORM DETECTION
# ============================================================

def find_candidates(page, config):

    entries = extract_movie_entries(
        page,
        config
    )

    listing_found = False
    booking_candidates = []

    for item in entries:

        text = item.get("text", "")

        if not contains_target_movie(text):
            continue

        # Require actual theatre association.
        # Generic movie cards and footer mentions are excluded.

        if not item.get("theatreMatch"):
            continue

        booking_url = item.get("bookingUrl", "")

        has_time = contains_showtime(text)

        has_booking = has_booking_link(booking_url)

        listing_found = True

        if has_time and has_booking:

            time_match = re.search(

                r"\b\d{1,2}:\d{2}\s*(?:am|pm)?\b"
                r"|\b\d{1,2}\s*(?:am|pm)\b",

                text,

                re.IGNORECASE

            )

            showtime = (
                time_match.group(0)
                if time_match
                else "Time shown in listing"
            )

            booking_candidates.append({

                "show_text": text[:1000],

                "booking_url": booking_url,

                "showtime": showtime,

            })

    unique = {}

    for candidate in booking_candidates:

        key = (
            candidate["booking_url"],
            candidate["showtime"]
        )

        unique[key] = candidate

    return listing_found, list(unique.values())


# ============================================================
# PAGE CHECKING
# ============================================================

def inspect_page(
    browser,
    config,
    bookmyshow_context=None
):

    platform = config["platform"]
    theatre = config["name"]

    print("\n" + "=" * 65)
    print(f"CHECKING: {platform} - {theatre}")
    print("=" * 65)

    page = None

    try:

        if platform == "BookMyShow":

            if bookmyshow_context is None:

                print("BookMyShow context unavailable.")

                return False, [], "error"

            page = bookmyshow_context.new_page()

        else:

            page = browser.new_page()

        response = page.goto(

            config["url"],

            wait_until="domcontentloaded",

            timeout=45000

        )

        if response is None:

            print("No HTTP response received.")

            return (
                False,
                [],
                "error" if platform == "BookMyShow" else None
            )

        print("HTTP status:", response.status)

        if response.status == 403:

            print("ACCESS RESTRICTED: HTTP 403.")
            print("Rakki availability cannot be determined.")

            safe_diagnostics(page, response)

            return False, [], "blocked"

        if response.status >= 400:

            print("Website error:", response.status)

            return (
                False,
                [],
                "error" if platform == "BookMyShow" else None
            )

        page.wait_for_timeout(
            PAGE_WAIT_SECONDS * 1000
        )

        try:
            print("Page title:", page.title())
        except Exception:
            pass

        # Rakki target-date verification.

        if platform == "BookMyShow":

            diagnose_rakki_dates(page)

            if not rakki_target_date_visible(page):

                print(
                    "TARGET DATE NOT VERIFIED:",
                    TARGET_DATE
                )

                print(
                    "The page may be showing today's schedule."
                )

                print(
                    "No December 17 alert will be generated."
                )

                return False, [], "date_unavailable"

            print(
                "Target date evidence detected:",
                TARGET_DATE
            )

        # Movie and booking detection.

        listing_found, booking_candidates = find_candidates(
            page,
            config
        )

        if listing_found:

            print(
                "MOVIE LISTING DETECTED "
                "in a theatre-specific candidate."
            )

        else:

            print(
                "No theatre-specific movie listing detected."
            )

        if booking_candidates:

            print(
                "BOOKING DETECTED:",
                len(booking_candidates),
                "potential showtime(s)"
            )

            for candidate in booking_candidates:

                print("Showtime:", candidate["showtime"])
                print("Booking link:", candidate["booking_url"])

        else:

            print(
                "No confirmed showtime and booking link detected."
            )

        return (
            listing_found,
            booking_candidates,
            "accessible" if platform == "BookMyShow" else None
        )

    except PlaywrightTimeoutError:

        print("ERROR: Page loading timed out.")

        return (
            False,
            [],
            "error" if platform == "BookMyShow" else None
        )

    except Exception as error:

        print("ERROR:", error)

        return (
            False,
            [],
            "error" if platform == "BookMyShow" else None
        )

    finally:

        if page is not None:

            try:
                page.close()
            except Exception:
                pass


# ============================================================
# ALERT PROCESSING
# ============================================================

def process_alerts(
    config,
    listing_found,
    booking_candidates,
    seen
):

    # --------------------------------------------------------
    # STAGE 1: MOVIE LISTED
    # --------------------------------------------------------

    if listing_found:

        key = listing_key(config)

        if key not in seen:

            message = (

                "AVENGERS: DOOMSDAY IS NOW LISTED!\n\n"

                f"Theatre: {config['name']}\n"

                f"Platform: {config['platform']}\n"

                f"Target date: {TARGET_DATE}\n\n"

                "The movie has appeared in a "
                "theatre-specific listing.\n\n"

                "Showtimes or booking may not be available yet.\n\n"

                f"Check here:\n{config['url']}"

            )

            send_alert(
                message,
                "MOVIE LISTED"
            )

            seen.add(key)
            save_seen(seen)

        else:

            print("Stage 1 alert already sent.")

    # --------------------------------------------------------
    # STAGE 2: BOOKING OPEN
    # --------------------------------------------------------

    for candidate in booking_candidates:

        key = booking_key(
            config,
            candidate
        )

        if key in seen:

            print(
                "Booking alert already sent:",
                candidate["showtime"]
            )

            continue

        message = (

            "AVENGERS: DOOMSDAY BOOKING IS OPEN!\n\n"

            f"Theatre: {config['name']}\n"

            f"Platform: {config['platform']}\n"

            f"Target date: {TARGET_DATE}\n\n"

            f"Showtime: {candidate['showtime']}\n\n"

            f"Show details:\n{candidate['show_text']}\n\n"

            f"BOOKING LINK:\n{candidate['booking_url']}\n\n"

            "Please verify seat availability before payment."

        )

        send_alert(
            message,
            "BOOKING OPEN"
        )

        seen.add(key)
        save_seen(seen)


# ============================================================
# MAIN MONITOR - ONE CYCLE PER GITHUB RUN
# ============================================================

def main():

    seen = load_seen()

    if not STATE_FILE.exists():
        save_seen(seen)

    print("=" * 65)
    print("AVENGERS: DOOMSDAY MOVIE MONITOR")
    print("=" * 65)

    print("\nMonitoring:")

    for config in PAGES:

        print(
            f"- {config['name']}: {config['platform']}"
        )

    print("\nTarget date:", TARGET_DATE)
    print("Schedule: Every 5 minutes through GitHub Actions")
    print("Notification channels: ntfy, Telegram, Gmail")

    print("\nAlert stages:")
    print("1. Movie listed")
    print("2. Booking open")
    print("3. Rakki access/date status warning")

    print("\nRakki is mandatory.")
    print("Repeated alerts are suppressed using saved history.")

    print("\nStarting one monitoring cycle...")

    with sync_playwright() as playwright:

        browser = None
        bookmyshow_context = None

        try:

            browser = playwright.chromium.launch(
                headless=True
            )

            bookmyshow_context = browser.new_context(
                viewport={
                    "width": 1366,
                    "height": 900
                }
            )

            print("\n" + "#" * 65)
            print("NEW CHECK CYCLE")

            print(
                "Time:",
                datetime.now(
                    ZoneInfo("Asia/Kolkata")
                ).strftime("%d-%m-%Y %I:%M:%S %p")
            )

            print("#" * 65)

            for config in PAGES:

                (
                    listing_found,
                    booking_candidates,
                    rakki_status
                ) = inspect_page(
                    browser,
                    config,
                    bookmyshow_context
                )

                if config["platform"] == "BookMyShow":

                    update_rakki_status(
                        config,
                        rakki_status,
                        seen
                    )

                process_alerts(
                    config,
                    listing_found,
                    booking_candidates,
                    seen
                )

            save_seen(seen)

            print("\n" + "=" * 65)
            print("MONITORING CYCLE COMPLETED")
            print("=" * 65)

        except Exception as error:

            print("\nMONITORING ERROR:", error)

            raise

        finally:

            if bookmyshow_context is not None:

                try:
                    bookmyshow_context.close()
                except Exception:
                    pass

            if browser is not None:

                try:
                    browser.close()
                except Exception:
                    pass

    print("\nMonitor finished.")
    print("GitHub Actions will run it again automatically.")


if __name__ == "__main__":

    main()
