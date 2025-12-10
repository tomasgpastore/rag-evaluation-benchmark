# RAG Evaluation Benchmark Report
## Comparing LLM-Only vs RAG vs Agent Approaches

**Course:** Cryptography & Security
**Date:** November 2025
**Model:** GPT-5-mini
**Dataset:** 127 questions from 11 quizzes (18 PDF lecture materials)

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      EVALUATION PIPELINE                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │   18 PDFs    │───>│   Parser     │───>│   Chunker    │      │
│  │ (Lectures)   │    │  (pypdf)     │    │ (1000 chars) │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
│                                                 │               │
│                                                 v               │
│                      ┌──────────────────────────────────┐      │
│                      │     Embedding Model              │      │
│                      │   all-MiniLM-L6-v2 (384 dim)     │      │
│                      └──────────────────────────────────┘      │
│                                                 │               │
│                                                 v               │
│                      ┌──────────────────────────────────┐      │
│                      │     Vector Database              │      │
│                      │   ChromaDB (295 chunks)          │      │
│                      └──────────────────────────────────┘      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Components:
- **PDF Parser:** pypdf for text extraction
- **Chunker:** 1000 character chunks with paragraph-aware splitting
- **Embeddings:** all-MiniLM-L6-v2 (384 dimensions, local)
- **Vector DB:** ChromaDB with 295 indexed chunks
- **LLM:** GPT-5-mini via OpenAI API

---

## 2. Three Evaluation Modes

### Mode 1: LLM-Only (Baseline)
- Direct question to GPT-5-mini
- No external context provided
- Tests model's internal knowledge

### Mode 2: RAG-Naive
- Single retrieval using question as query
- Top 10 most relevant chunks provided as context
- One-shot answer generation

### Mode 3: RAG-Agent
- Iterative search capability (up to 10 iterations)
- Agent decides when to search and what queries to use
- Can refine searches based on results
- Answers when confident

---

## 3. Results Summary

### Accuracy Comparison

| Metric | LLM-Only | RAG-Naive | RAG-Agent |
|--------|----------|-----------|-----------|
| **Accuracy** | 82.61% | **90.58%** | 87.68% |
| **Correct** | 114/138 | **125/138** | 121/138 |
| **Wrong** | 24 | **13** | 17 |

### Performance Metrics

| Metric | LLM-Only | RAG-Naive | RAG-Agent |
|--------|----------|-----------|-----------|
| **Avg Time/Question** | 6.08s | **4.99s** (-18%) | 14.47s (+138%) |
| **Total Tokens** | 69,921 | 396,383 (5.7x) | 1,526,536 (21.8x) |
| **Avg Iterations** | 1 | 1 | 2.50 |

### Key Findings

1. **RAG-Naive achieves best accuracy** (+7.97% over baseline)
   - Simple retrieval outperforms complex agent approach
   - Context helps ground answers in course material

2. **RAG-Naive is fastest** (-18% time vs baseline)
   - Parallel embedding lookup is efficient
   - Single LLM call with context

3. **Agent has highest token cost** (21.8x baseline)
   - Multiple search iterations
   - Cumulative context in conversation
   - Average 2.5 iterations per question

4. **Agent accuracy lower than RAG-Naive** (-2.9%)
   - May over-search and get confused
   - Sometimes fails to produce valid answer

---

## 4. Detailed Error Analysis

### Questions Missed by Each Model

| Question | LLM | RAG | Agent | Topic |
|----------|:---:|:---:|:-----:|-------|
| quiz11_q3 | X | | X | MUM-HORS balls-in-bins |
| quiz11_q5 | X | | | MUM-HORS bitmap storage |
| quiz11_q7 | | | | Hardware HBS (multi-select) |
| quiz11_q8 | X | | | PUKO msk |
| quiz1_q12 | X | | | Hash terminology |
| quiz2_q13 | X | | | Order of 3 mod 8 |
| quiz3_q1 | | | | PKC vs symmetric |
| quiz3_q10 | | | | DSA vs Schnorr |
| quiz3_q3 | | | | ElGamal y1 component |
| quiz3_q5 | | | X | ElGamal decryption |
| quiz3_q6 | X | | X | Schnorr step 2 |
| quiz3_q7 | X | X | | Schnorr step 3 |
| quiz3_q8 | | | | Schnorr step 1 variable |
| quiz4_q3 | X | | X | Sudoku complexity |
| quiz4_q4 | X | | X | P=NP implications |
| quiz4_q6 | X | | | CVP vs SVP hardness |
| quiz6_q2 | X | X | | LWE/MLWE/RLWE ordering |
| quiz7_q9 | | X | X | BAF limitation |
| quiz8_q2 | | | | RSA probabilistic (multi) |
| quiz8_q5 | | | | RSA properties (multi) |
| quiz8_q8 | X | | | RSA vs Schnorr/ElGamal |
| quiz9_q6 | X | | X | Real-time signature |
| quiz9_q7 | | | | Bloom filters |
| quiz9_q8 | | | | TVPD-HORS security level |
| quiz9_q9 | X | | | OHBF first operation |

**Legend:** X = Correct, blank = Wrong

### Error Patterns:
- **LLM struggles with:** Specific lecture content (HORS, PUKO, BAF)
- **RAG struggles with:** Multi-select questions, nuanced comparisons
- **Agent struggles with:** Sometimes over-searches, parsing failures

---

## 5. Cost-Benefit Analysis

| Approach | Accuracy Gain | Time Cost | Token Cost | Recommended For |
|----------|--------------|-----------|------------|-----------------|
| LLM-Only | Baseline | Baseline | Baseline | Quick estimates |
| RAG-Naive | **+7.97%** | **-18%** | +467% | **Best overall** |
| RAG-Agent | +5.07% | +138% | +2083% | Complex reasoning |

### ROI Analysis:
- **RAG-Naive:** Best accuracy/cost ratio
- **Agent:** Only justified for complex multi-step reasoning
- **LLM-Only:** Acceptable when speed matters most

---

## 6. Conclusions

1. **RAG significantly improves factual accuracy** on domain-specific questions
2. **Simple RAG outperforms agentic RAG** for straightforward Q&A
3. **Agent approach is overkill** for multiple-choice format
4. **Token efficiency matters** - 21.8x cost increase for marginal gains

### Recommendations:
- Use **RAG-Naive** for production Q&A systems
- Reserve **Agent** for open-ended research tasks
- Consider **hybrid approach**: RAG-Naive first, Agent for failures

---

## 7. Technical Details

### Embedding Model
- **Model:** all-MiniLM-L6-v2
- **Dimensions:** 384
- **Type:** Sentence Transformer (local)
- **Speed:** ~100ms per query

### Retrieval Settings
- **Top-K:** 10 chunks per query
- **Chunk Size:** 1000 characters
- **Total Indexed:** 295 chunks from 18 PDFs

### LLM Settings
- **Model:** GPT-5-mini
- **Temperature:** Default (1.0)
- **Response Format:** JSON structured output
- **Max Agent Iterations:** 10

---

*Generated: November 2025*
