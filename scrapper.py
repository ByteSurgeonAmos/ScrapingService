from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
import base64
import httpx
from urllib.parse import urljoin, urlparse

async def fetch_html_and_icon(playwright, url, timeout=30000):
    browser = await playwright.chromium.launch(headless=True)
    context = await browser.new_context()
    page = await context.new_page()
    try:
        await page.goto(url, wait_until="networkidle", timeout=timeout)
        content = await page.content()
        
        # Extract favicon URL
        favicon_url = await extract_favicon_url(page, url)
        favicon_data = None
        
        if favicon_url:
            try:
                favicon_data = await download_favicon(favicon_url)
            except Exception as e:
                print(f"Failed to download favicon: {e}")
        
        return content, favicon_data, favicon_url
    except Exception as e:
        raise Exception(f"Failed to fetch HTML from {url}: {str(e)}")
    finally:
        await context.close()
        await browser.close()

async def extract_favicon_url(page, base_url):
    """Extract favicon URL from the page"""
    try:
        # Try to find favicon in various ways
        favicon_selectors = [
            'link[rel="icon"]',
            'link[rel="shortcut icon"]', 
            'link[rel="apple-touch-icon"]',
            'link[rel="apple-touch-icon-precomposed"]'
        ]
        
        for selector in favicon_selectors:
            element = await page.query_selector(selector)
            if element:
                href = await element.get_attribute('href')
                if href:
                    return urljoin(base_url, href)
        
        # Fallback to /favicon.ico
        parsed_url = urlparse(base_url)
        default_favicon = f"{parsed_url.scheme}://{parsed_url.netloc}/favicon.ico"
        
        # Check if default favicon exists
        async with httpx.AsyncClient() as client:
            try:
                response = await client.head(default_favicon, timeout=10)
                if response.status_code == 200:
                    return default_favicon
            except:
                pass
                
        return None
    except Exception:
        return None

async def download_favicon(favicon_url):
    """Download favicon and return base64 encoded data"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(favicon_url, timeout=10)
            if response.status_code == 200:
                content_type = response.headers.get('content-type', 'image/x-icon')
                favicon_data = base64.b64encode(response.content).decode('utf-8')
                return {
                    'data': favicon_data,
                    'content_type': content_type,
                    'size': len(response.content)
                }
    except Exception as e:
        raise Exception(f"Failed to download favicon from {favicon_url}: {str(e)}")
    return None

# Keep the old function for backward compatibility
async def fetch_html(playwright, url, timeout=30000):
    content, _, _ = await fetch_html_and_icon(playwright, url, timeout)
    return content

def extract_text(html, user_id=None, favicon_data=None, favicon_url=None):
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string.strip() if soup.title and soup.title.string else "")

    meta_desc = ""
    m = soup.find("meta", attrs={"name": "description"})
    if m and m.get("content"):
        meta_desc = m["content"].strip()
    og_desc = ""
    m2 = soup.find("meta", attrs={"property": "og:description"})
    if m2 and m2.get("content"):
        og_desc = m2["content"].strip()

    headings = " ".join(h.get_text(separator=" ", strip=True) for h in soup.find_all(re.compile("^h[1-3]$")))
    paragraphs = " ".join(p.get_text(separator=" ", strip=True) for p in soup.find_all("p"))

    about_texts = []
    for candidate in soup.find_all(attrs={"id": True}):
        if "about" in candidate["id"].lower() or "mission" in candidate["id"].lower():
            about_texts.append(candidate.get_text(separator=" ", strip=True))
    for candidate in soup.find_all(attrs={"class": True}):
        classes = " ".join(candidate["class"])
        if "about" in classes.lower() or "mission" in classes.lower() or "company" in classes.lower():
            about_texts.append(candidate.get_text(separator=" ", strip=True))

    about_text = " ".join(about_texts)

    raw_text = " ".join(filter(None, [title, meta_desc, og_desc, headings, about_text, paragraphs]))
    # enhanced summary: first 400 chars with better truncation
    summary = raw_text.strip()[:400]
    if len(raw_text.strip()) > 400:
        last_space = summary.rfind(' ')
        if last_space > 300:  
            summary = summary[:last_space]
        summary += "..."

    metadata = {}
    keywords_meta = soup.find("meta", attrs={"name": "keywords"})
    if keywords_meta and keywords_meta.get("content"):
        metadata["keywords"] = keywords_meta["content"]
    
    raw_lower = raw_text.lower()
    if any(word in raw_lower for word in ["blockchain", "crypto", "cryptocurrency", "bitcoin", "ethereum", "defi"]):
        metadata["industry"] = "blockchain"
    elif any(word in raw_lower for word in ["health", "clinic", "medical", "healthcare", "hospital", "doctor"]):
        metadata["industry"] = "healthcare"
    elif any(word in raw_lower for word in ["tech", "technology", "software", "ai", "artificial intelligence", "machine learning"]):
        metadata["industry"] = "technology"
    elif any(word in raw_lower for word in ["finance", "financial", "bank", "investment", "trading"]):
        metadata["industry"] = "finance"
    elif any(word in raw_lower for word in ["education", "learning", "university", "school", "course"]):
        metadata["industry"] = "education"
    
    if user_id:
        metadata["user_id"] = user_id
    
    if favicon_data:
        metadata["favicon_content_type"] = favicon_data.get('content_type', 'image/x-icon')
        metadata["favicon_size"] = str(favicon_data.get('size', 0))
    if favicon_url:
        metadata["favicon_url"] = favicon_url

    return {
        "title": title,
        "meta_description": meta_desc or og_desc,
        "headings": headings,
        "about": about_text,
        "raw_text": raw_text,
        "summary": summary,
        "metadata": metadata,
        "user_id": user_id,  
        "favicon": favicon_data,  
        "favicon_url": favicon_url  
    }
