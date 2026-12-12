import fitz  # PyMuPDF
from typing import List, Dict

def extract_text_with_pages(pdf_path: str) -> List[Dict]:
    """
    Extract text page by page.
    Returns list of {"page": int, "text": str}
    """
    doc = fitz.open(pdf_path)
    pages = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text").strip()
        if text:
            pages.append({
                "page": page_num + 1,
                "text": text
            })
    
    doc.close()
    return pages


def chunk_pages(pages: List[Dict], chunk_size: int = 500, overlap: int = 50) -> List[Dict]:
    """
    Split each page into smaller chunks while keeping the page number.
    """
    chunks = []
    
    for page_data in pages:
        text = page_data["text"]
        page = page_data["page"]
        
        words = text.split()
        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            chunk_text = " ".join(chunk_words)
            
            if len(chunk_text) > 30:
                chunks.append({
                    "page": page,
                    "text": chunk_text
                })
    
    return chunks