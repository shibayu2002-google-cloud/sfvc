import functions_framework
from playwright.sync_api import sync_playwright
import json
import subprocess
import os

# --- 起動時に一度だけブラウザをインストールする ---
try:
    # 既にインストール済みか確認し、なければインストール
    subprocess.run(["playwright", "install", "chromium"], check=True)
    # ブラウザ実行に必要なOSライブラリもインストール（GCF環境で必須）
    subprocess.run(["playwright", "install-deps"], check=True)
except Exception as e:
    print(f"Playwright setup warning: {e}")

@functions_framework.http
def get_notes(request):
    url = request.args.get('url', 'https://help.salesforce.com/s/articleView?id=release-notes.salesforce_release_notes.htm&release=96&type=5')
    
    results = []

    with sync_playwright() as p:
        # GCF環境で安定させるための重要なオプション
        # --disable-gpu と --single-process を追加
        browser = p.chromium.launch(
            headless=True, 
            args=[
                "--no-sandbox", 
                "--disable-setuid-sandbox", 
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--single-process" 
            ]
        )
        context = browser.new_context()
        page = context.new_page()
        
        try:
            page.goto(url, timeout=90000)
            page.wait_for_selector("div.title", timeout=30000)
            
            # 既存の解析ロジック（ここからは以前と同じ）
            exclude_find_aria_level = 0
            links = page.query_selector_all("div.toc-content-container ul > li")
            for li in links:
                a_tag = li.query_selector("a")
                if a_tag:
                    title = a_tag.inner_text().strip()
                    href = a_tag.get_attribute("href") or ""
                    aria_level_raw = li.get_attribute("aria-level")
                    aria_level = int(aria_level_raw) if aria_level_raw else 1
                    
                    full_href = f"https://help.salesforce.com{href}" if href.startswith("/s/") else href
                    results.append({
                        "level": aria_level,
                        "title": title,
                        "url": full_href,
                        "is_leaf": "●" if "/s/articleView?" in href else "-",
                    })
                    
        except Exception as e:
            return json.dumps({"status": "error", "error": str(e)}), 500, {'Content-Type': 'application/json'}
        finally:
            browser.close()

    return json.dumps(results, ensure_ascii=False), 200, {'Content-Type': 'application/json'}
