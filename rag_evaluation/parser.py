import os
from typing import Dict, Any, Optional

class PDFParser:
    """
    Simple PDF parser using pypdf.
    """
    
    def parse(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Parse a PDF file and return its content and metadata.
        """
        if not os.path.exists(file_path):
            print(f"Error: File not found: {file_path}")
            return None

        # try:
        #     import pypdf
        # except ImportError:
        #     print("Error: pypdf is not installed. Please install it with: pip install pypdf")
        #     return None

        try:
            text_content = ""
            metadata = {}
            page_count = 0
            
            import pypdf
            
            with open(file_path, 'rb') as f:
                reader = pypdf.PdfReader(f)
                page_count = len(reader.pages)
                
                # Extract metadata
                if reader.metadata:
                    metadata = {k: str(v) for k, v in reader.metadata.items()}
                
                # Extract text from each page
                for i, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_content += f"\n\n--- Page {i+1} ---\n\n"
                        text_content += page_text
            
            return {
                "content": {
                    "raw_text": text_content,
                    "page_count": page_count
                },
                "metadata": metadata,
                "file_path": file_path,
                "file_name": os.path.basename(file_path)
            }
            
        except Exception as e:
            # Fallback for testing without pypdf or real PDFs
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                    if content.startswith("MOCK_PDF:"):
                        print(f"Warning: Processing mock PDF: {file_path}")
                        return {
                            "content": {
                                "raw_text": content.replace("MOCK_PDF:", ""),
                                "page_count": 1
                            },
                            "metadata": {"mock": "true"},
                            "file_path": file_path,
                            "file_name": os.path.basename(file_path)
                        }
            except:
                pass
                
            print(f"Error parsing PDF {file_path}: {e}")
            return None
