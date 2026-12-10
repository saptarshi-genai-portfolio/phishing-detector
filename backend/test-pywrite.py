from playwright.sync_api import sync_playwright

def test_browser():
    with sync_playwright() as p:
        print("Launching Chromium...")
        browser = p.chromium.launch()
        page = browser.new_page()
        
        print("Setting page content...")
        page.set_content("<h1 style='color: green;'>Playwright is working!</h1>")
        
        print("Taking screenshot...")
        page.screenshot(path="test_screenshot.png")
        
        browser.close()
        print("✅ Playwright test complete! Check for 'test_screenshot.png'.")

if __name__ == "__main__":
    test_browser()