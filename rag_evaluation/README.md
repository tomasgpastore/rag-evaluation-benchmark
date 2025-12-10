# RAG Evaluation Benchmark

A comparative evaluation of three question-answering approaches on domain-specific cryptography content: **LLM-Only**, **RAG-Naive**, and **RAG-Agent**.

## Overview

This evaluation tests how well different RAG (Retrieval-Augmented Generation) strategies perform on 127 multiple-choice questions from a graduate-level Cryptography & Security course at USF. The questions cover topics including hash functions, public-key cryptography, digital signatures, lattice-based crypto, and post-quantum cryptography.

## Results Summary

| Approach | Accuracy | Correct | Avg Time | Total Tokens |
|----------|----------|---------|----------|--------------|
| **LLM-Only** | 82.61% | 114/138 | 6.08s | 69,921 |
| **RAG-Naive** | **90.58%** | **125/138** | **4.99s** | 396,383 |
| **RAG-Agent** | 84.78% | 117/138 | 14.30s | 1,501,852 |

### Key Findings

1. **RAG-Naive achieves the best accuracy** (+7.97% over LLM baseline)
2. **RAG-Naive is also the fastest** (-18% time compared to LLM-only)
3. **Agent approach has the highest token cost** (21.8x baseline) with lower accuracy than RAG-Naive
4. Simple single-retrieval RAG outperforms iterative agent search for this Q&A task

## Three Evaluation Modes

### 1. LLM-Only (Baseline)
- Direct question to GPT model with no external context
- Tests the model's internal knowledge of cryptography

### 2. RAG-Naive
- Single retrieval using the question as the search query
- Top 10 most relevant chunks provided as context
- One-shot answer generation

### 3. RAG-Agent
- Iterative search capability (up to 10 iterations)
- Agent decides when to search and what queries to use
- Can refine searches based on results before answering

## Dataset

- **127 questions** across 11 quizzes
- **18 PDF lecture materials** (~15 MB total)
- Topics: Cryptography fundamentals, hash functions, digital signatures, ECC, lattice-based systems, post-quantum crypto, and more

## Project Structure

```
rag_evaluation/
├── README.md              # This file
├── eval.py                # Main evaluation script
├── index.py               # PDF indexing script
├── query.py               # Query interface
├── parser.py              # PDF parser
├── chunker.py             # Text chunking
├── embedder.py            # Embedding functions
├── questions.json         # 127 quiz questions with answers
├── Data/                  # 18 PDF lecture materials
├── eval_results/          # Evaluation results
│   ├── llm_results.json
│   ├── rag_results.json
│   ├── agent_results.json
│   └── final_report.json
└── chroma_db/             # Vector database (generated)
```

## Replicating the Evaluation

### Prerequisites

```bash
pip install chromadb openai sentence-transformers pypdf
```

### Step 1: Set up your OpenAI API key

```bash
export OPENAI_API_KEY='your-openai-api-key'
```

### Step 2: Index the PDF documents

```bash
python index.py
```

This will parse all PDFs in the `Data/` folder and create a ChromaDB vector database with embeddings.

### Step 3: Run the evaluation

Run all three evaluation modes:
```bash
python eval.py all
```

Or run individual modes:
```bash
python eval.py llm      # LLM-only baseline
python eval.py rag      # RAG-naive
python eval.py agent    # RAG-agent
```

Use `--force` to re-run even if results already exist:
```bash
python eval.py all --force
```

### Step 4: View results

Results are saved in `eval_results/` directory:
- `llm_results.json` - LLM-only results
- `rag_results.json` - RAG-naive results
- `agent_results.json` - RAG-agent results
- `final_report.json` - Combined report

## Technical Configuration

| Component | Value |
|-----------|-------|
| LLM Model | GPT-5-mini |
| Embedding Model | all-MiniLM-L6-v2 (384 dim) |
| Vector Database | ChromaDB |
| Chunk Size | 1000 characters |
| Retrieval Top-K | 10 chunks |
| Max Agent Iterations | 10 |

## Detailed Results

Full per-question results with predicted vs actual answers, timing, and token usage are available in the `eval_results/` JSON files.

For a detailed breakdown of error patterns and cost-benefit analysis, see [PRESENTATION_REPORT.md](PRESENTATION_REPORT.md).
