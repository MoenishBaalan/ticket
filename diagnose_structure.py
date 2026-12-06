
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGES = {
    "ticketnew": "https://ticketnew.com/movies/ponneri/vettri-theatres-rgb-laser-chrompet-chennai-c/4891",
    "district": "https://www.district.in/movies/vettri-theatres-rgb-laser-chrompet-chennai-CD4891"
}

OUTPUT = Path("diagnostics")
OUTPUT.mkdir(exist_ok=True)


def inspect_page(page, name, url):
    print(f"\nChecking {name}...")

    response = page.goto(
        url,
        wait_until="domcontentloaded",
        timeout=60000
    )

    if response:
        print("HTTP:", response.status)

    page.wait_for_timeout(7000)

    result = page.evaluate("""
    () => {
        const elements = Array.from(
            document.querySelectorAll("body *")
        );

        const matches = [];

        for (const el of elements) {
            const text = (el.innerText || "")
                .replace(/\\s+/g, " ")
                .trim();

            if (
                text.length >= 20 &&
                text.length <= 1500 &&
                text.toLowerCase().includes("avengers") &&
                text.toLowerCase().includes("doomsday")
            ) {
                matches.push({
                    tag: el.tagName,
                    className: String(el.className || "").slice(0, 200),
                    text: text.slice(0, 1000),
                    html: el.outerHTML.slice(0, 2500)
                });
            }
        }

        const controls = Array.from(
            document.querySelectorAll(
                "a, button, [role='button']"
            )
        ).map(el => ({
            tag: el.tagName,
            text: (
                el.innerText ||
                el.getAttribute("aria-label") ||
                ""
            ).trim().slice(0, 200),
            href: el.href || ""
        })).filter(el => el.text || el.href);

        return {
            title: document.title,
            body: document.body.innerText,
            matches: matches.slice(0, 20),
            controls: controls.slice(0, 100)
        };
    }
    """)

    output_file = OUTPUT / f"{name}_diagnostic.txt"

    with output_file.open("w", encoding="utf-8") as file:
        file.write("PAGE TITLE\n")
        file.write(result["title"] + "\n\n")

        file.write("MOVIE MATCHES AND HTML\n")
        for match in result["matches"]:
            file.write("\nTAG: " + match["tag"] + "\n")
            file.write("CLASS: " + match["className"] + "\n")
            file.write("TEXT: " + match["text"] + "\n")
            file.write("HTML:\n" + match["html"] + "\n")
            file.write("-" * 70 + "\n")

        file.write("\nPAGE TEXT\n")
        file.write(result["body"])

        file.write("\n\nLINKS AND BUTTONS\n")
        for control in result["controls"]:
            file.write(str(control) + "\n")

    print("Saved:", output_file)
    print("Movie-related HTML sections:", len(result["matches"]))
    print("Page text length:", len(result["body"]))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            page = browser.new_page()

            for name, url in PAGES.items():
                try:
                    inspect_page(page, name, url)
                except Exception as error:
                    print(name, "failed:", error)

        finally:
            browser.close()


if __name__ == "__main__":
    main()
