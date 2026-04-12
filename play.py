from playwright.sync_api import sync_playwright

url = "https://wuzzuf.net/jobs/p/luvpc5dis6fu-oracle-developer-e-business-suite-blue-bell-egypt-alexandria-egypt"  # copy any job URL from your logs

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    page.goto(url)
    page.wait_for_timeout(5000)  # wait 5 seconds

    # Save full HTML
    with open("debug_job.html", "w", encoding="utf-8") as f:
        f.write(page.content())

    print("Done! Check debug_job.html")
    browser.close()