
from playwright.sync_api import sync_playwright

PAGES = {
    "BookMyShow_Rakki": (
        "https://in.bookmyshow.com/movies/chennai/"
        "avengers-doomsday/buytickets/ET00526287/20261217"
    ),
    "TicketNew_Vettri": (
        "https://ticketnew.com/movies/ponneri/"
        "vettri-theatres-rgb-laser-chrompet-chennai-c/4891"
    ),
    "District_Vettri": (
        "https://www.district.in/movies/"
        "vettri-theatres-rgb-laser-chrompet-chennai-CD4891"
    )
}

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    for name, url in PAGES.items():
        print("\n" + "=" * 55)
        print("CHECKING:", name)

        try:
            response = page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=45000
            )

            page.wait_for_timeout(5000)

            print("HTTP STATUS:",
                  response.status if response else "Unknown")
            print("PAGE TITLE:", page.title())
            print("FINAL URL:", page.url)

            text = page.locator("body").inner_text(
                timeout=15000
            )

            filename = name + "_debug.txt"

            with open(filename, "w", encoding="utf-8") as file:
                file.write(text)

            page.screenshot(
                path=name + "_debug.png",
                full_page=True
            )

            print("SAVED:", filename)
            print("MOVIE FOUND:",
                  "doomsday" in text.lower())
            print("THEATRE FOUND:",
                  "vettri" in text.lower()
                  or "rakki" in text.lower())

            print("\nPAGE TEXT PREVIEW:")
            print(text[:1200])

        except Exception as error:
            print("ERROR:", error)

    browser.close()

print("\nDIAGNOSTIC COMPLETED")
