import fitz

def extract_text_from_pdf(filepath: str) -> list[dict]:
    """
    Extracts text from a PDF file using PyMuPDF.
    Yields a list of dictionaries, where each dictionary represents a block of text
    with its corresponding page number.
    
    Returns:
        list[dict]: [{'text': '...', 'page_number': 1}, ...]
    """
    doc = fitz.open(filepath)
    extracted_data = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Use blocks sorted by reading order
        blocks = page.get_text("blocks", sort=True)
        
        for b in blocks:
            # b[6] == 0 means it's a text block
            if b[6] == 0:
                text = b[4].strip()
                if text:
                    extracted_data.append({
                        "text": text,
                        "page_number": page_num + 1
                    })
                    
    doc.close()
    return extracted_data
