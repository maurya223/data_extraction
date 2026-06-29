from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json


# =========================
# FETCH HTML
# =========================
def get_html(url):

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=60000
        )

        page.wait_for_timeout(3000)

        html = page.content()
        browser.close()

    return html


# =========================
# JSON-LD EXTRACTION
# =========================
def extract_json_ld(soup):

    products = []

    scripts = soup.find_all("script", type="application/ld+json")

    for script in scripts:

        try:
            if not script.string:
                continue

            data = json.loads(script.string)

            if isinstance(data, dict):
                if data.get("@type") == "Product":
                    products.append(data)

            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("@type") == "Product":
                        products.append(item)

        except Exception:
            pass

    return products


# =========================
# OPEN GRAPH EXTRACTION
# =========================
def extract_og_tags(soup):

    og_data = {}

    for tag in soup.find_all("meta", property=True):
        prop = tag.get("property")
        if prop and prop.startswith("og:"):
            og_data[prop] = tag.get("content")

    return og_data


# =========================
# AMAZON FALLBACKS
# =========================
def amazon_fallback(soup, data):

    # Brand
    if not data["brand"]:
        brand = soup.select_one("#bylineInfo")
        if brand:
            data["brand"] = brand.get_text(strip=True)

    # Image
    if not data["image"]:
        img = soup.select_one("#landingImage")
        if img:
            data["image"] = img.get("src")

    # Category
    if not data["category"]:
        crumbs = soup.select("#wayfinding-breadcrumbs_feature_div a")
        if crumbs:
            data["category"] = " > ".join(
                c.get_text(strip=True) for c in crumbs
            )

    # Price fallback
    if not data["price"]:
        price = soup.select_one("span.a-price span.a-offscreen")
        if price:
            data["price"] = price.get_text(strip=True)

    return data


# =========================
# MAIN EXTRACTOR
# =========================
def extract_product(url):

    html = get_html(url)
    soup = BeautifulSoup(html, "html.parser")

    data = {
        "title": None,
        "description": None,
        "brand": None,
        "category": None,
        "image": None,
        "price": None
    }

    # =========================
    # JSON-LD BASE EXTRACTION
    # =========================
    products = extract_json_ld(soup)

    if products:

        product = products[0]

        data["title"] = product.get("name")
        data["description"] = product.get("description")
        data["category"] = product.get("category")

        # BRAND
        brand = product.get("brand")
        if isinstance(brand, dict):
            data["brand"] = brand.get("name")
        elif isinstance(brand, str):
            data["brand"] = brand

        # IMAGE
        image = product.get("image")
        if isinstance(image, list) and image:
            data["image"] = image[0]
        elif isinstance(image, str):
            data["image"] = image

        # PRICE (IMPORTANT FIX)
        offers = product.get("offers")

        if isinstance(offers, dict):
            data["price"] = offers.get("price")

        elif isinstance(offers, list) and offers:
            data["price"] = offers[0].get("price")

    # =========================
    # FALLBACKS
    # =========================
    data = amazon_fallback(soup, data)

    # TITLE fallback
    if not data["title"] and soup.title:
        data["title"] = soup.title.text.strip()

    # DESCRIPTION fallback
    if not data["description"]:
        desc = soup.find("meta", attrs={"name": "description"})
        if desc:
            data["description"] = desc.get("content")

    # OG IMAGE fallback
    og_tags = extract_og_tags(soup)
    if not data["image"]:
        data["image"] = og_tags.get("og:image")

    return data


# =========================
# RUNNER
# =========================
if __name__ == "__main__":

    url = input("Enter product URL: ")

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    result = extract_product(url)

    print(json.dumps(result, indent=4, ensure_ascii=False))