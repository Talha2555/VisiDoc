from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

def chunk_text_blocks(extracted_blocks: list[dict], document_id: str) -> list[Document]:
    """
    Chunks extracted text blocks into semantic chunks using Tiktoken length approximation.
    Each chunk will contain metadata linking it to the document and page.
    
    Args:
        extracted_blocks: list of dicts with 'text' and 'page_number'
        document_id: UUID of the source document
        
    Returns:
        list of langchain Documents ready for embedding
    """
    # Initialize the text splitter for ~500-800 tokens and 150 overlap
    text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        chunk_size=600,
        chunk_overlap=150,
        separators=["\n\n", "\n", ".", " ", ""]
    )
    
    docs = []
    
    # We create a LangChain Document for each block, then split them.
    # Alternatively, we could concatenate blocks from the same page, but since blocks
    # usually map to paragraphs or sections, we can let the chunker handle splitting long blocks.
    # If we want chunks to cross block boundaries, we need to join blocks first.
    # Since blocks are sorted, we can join all blocks for a page, then split.
    
    page_texts = {}
    for block in extracted_blocks:
        if block.get("type", "text") == "text":
            page = block['page_number']
            if page not in page_texts:
                page_texts[page] = []
            page_texts[page].append(block['text'])
        
    for page, texts in page_texts.items():
        page_content = "\n\n".join(texts)
        doc = Document(
            page_content=page_content,
            metadata={"document_id": document_id, "page_number": page}
        )
        # Split the document into chunks
        chunks = text_splitter.split_documents([doc])
        docs.extend(chunks)
        
    return docs
