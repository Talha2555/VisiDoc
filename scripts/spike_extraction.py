import fitz

doc = fitz.open('attention_is_all_you_need.pdf')
for i in range(len(doc)):
    page = doc[i]
    text = page.get_text()
    if "Figure 1" in text or "Transformer - model architecture" in text or "Transformer architecture" in text:
        print(f"Found 'Figure 1' on page {i+1}")
        images = page.get_images(full=True)
        print(f"Number of embedded images found via get_images(): {len(images)}")
        for img in images:
            print("Image details:", img)
        break
