# Lectura RAG Implementation

This is the RAG (Retrieval-Augmented Generation) module extracted from **Lectura**, a study helper application I developed. This implementation provides semantic document search and retrieval capabilities used to power the knowledge base features of the application.

## Features

- **Multi-format support**: PDF, PowerPoint, Excel, CSV, code files, text, and more
- **Semantic search**: Find relevant content using natural language queries
- **Local storage**: ChromaDB for persistent vector storage
- **Fast embeddings**: Uses `all-MiniLM-L6-v2` model

## Supported File Formats

| Category | Extensions |
|----------|------------|
| Documents | `.pdf`, `.pptx`, `.odt`, `.odp`, `.rtf` |
| Spreadsheets | `.xlsx`, `.xls`, `.csv`, `.tsv`, `.ods` |
| Code | `.py`, `.js`, `.ts`, `.java`, `.cpp`, `.go`, `.rs`, `.rb` |
| Text | `.txt`, `.md`, `.log`, `.json`, `.yaml`, `.yml`, `.toml` |
| Config | `.ini`, `.cfg`, `.conf`, `.env`, `.properties` |

## Installation

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run setup (downloads embedding model)

```bash
python3 setup.py
```

This downloads the embedding model (~90MB) and initializes the database. Only needed once.

## Usage

### Interactive CLI

```bash
python3 search.py
```

This opens an interactive menu where you can:
1. Upload and index files
2. Search with natural language queries
3. View database stats
4. Clear the database

### Programmatic Usage

```python
from main import process_file
from embedder import Embedder
from vectorstore import VectorStore

# Initialize
embedder = Embedder()
vectorstore = VectorStore()

# Index a file
chunks = process_file("document.pdf")
chunks = embedder.embed_chunks(chunks)
vectorstore.add_chunks(chunks)

# Search
query_embedding = embedder.embed_query("your search query")
results = vectorstore.search(query_embedding, k=5)

for r in results:
    print(f"[{r['similarity']:.2f}] {r['text'][:100]}...")
```

## Project Structure

```
rag/
├── search.py          # Interactive CLI
├── main.py            # File router and processing
├── embedder.py        # Embedding generation (all-MiniLM-L6-v2)
├── vectorstore.py     # ChromaDB wrapper
├── chunker.py         # Text chunking
├── setup.py           # First-time setup script
├── parsers/           # File parsers
│   ├── pdf.py
│   ├── pptx.py
│   ├── excel_csv.py
│   ├── code.py
│   ├── text.py
│   ├── odt.py
│   ├── odp.py
│   ├── ods.py
│   └── rtf.py
├── chroma_db/         # Vector database (gitignored)
└── requirements.txt
```

## How It Works

1. **Parse**: Files are converted to markdown using format-specific parsers
2. **Chunk**: Content is split into semantic chunks (~350 words each)
3. **Embed**: Chunks are converted to 384-dimensional vectors
4. **Store**: Vectors are stored in ChromaDB with metadata
5. **Search**: Queries are embedded and matched against stored vectors using cosine similarity
