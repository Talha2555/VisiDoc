import httpx
import re

url = "http://localhost:3000/test-render"
r = httpx.get(url, timeout=60.0)

print(f"HTTP Status: {r.status_code}")
assert r.status_code == 200, f"Page load failed: {r.status_code}"

html = r.text
root_match = re.search(r'<div id="test-markdown-root">([\s\S]*?)<\/div>\s*<\/main>', html)

if not root_match:
    # Try finding the content directly
    print("Could not isolate test-markdown-root, printing matching HTML segment:")
    for line in html.splitlines():
        if "Transformer" in line:
            print(line)
else:
    dom_content = root_match.group(1).strip()
    print("\n==================================================")
    print("ACTUAL RENDERED HTML / DOM OUTPUT FROM NEXT.JS:")
    print("==================================================")
    print(dom_content)
    
    print("\n==================================================")
    print("MARKDOWN SANITIZATION & DOM ASSERTIONS:")
    print("==================================================")
    has_strong = "<strong" in dom_content
    has_ul = "<ul" in dom_content
    has_li = "<li" in dom_content
    has_button = "<button" in dom_content
    has_raw_double_stars = "**" in dom_content
    has_raw_bullet_asterisk = "* " in dom_content
    
    print(f"1. <strong> tags rendered for bold text: {has_strong}")
    print(f"2. <ul> and <li> tags rendered for bullet lists: {has_ul and has_li}")
    print(f"3. <button> interactive chips rendered for citations: {has_button}")
    print(f"4. Literal '**' symbols appearing in rendered output: {has_raw_double_stars}")
    print(f"5. Literal '* ' bullet markers appearing in rendered output: {has_raw_bullet_asterisk}")
    
    assert has_strong, "Expected <strong> tags"
    assert has_ul and has_li, "Expected list tags"
    assert has_button, "Expected button citations"
    assert not has_raw_double_stars, "Literal ** found"
    assert not has_raw_bullet_asterisk, "Literal * found"
    print("\n[+] SECTION 4 ALL TESTS COMPLETED SUCCESSFULLY!")
