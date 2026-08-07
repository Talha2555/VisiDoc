import fitz
import io
from PIL import Image
import pytesseract

doc = fitz.open('attention_is_all_you_need.pdf')
page = doc[2] # page 3 (0-indexed 2)
images = page.get_images(full=True)
xref = images[0][0]
base_image = doc.extract_image(xref)
image_bytes = base_image["image"]

img = Image.open(io.BytesIO(image_bytes))
text = pytesseract.image_to_string(img)
print(f"Extracted text length: {len(text)}")
print(f"Text:\n{text}")
