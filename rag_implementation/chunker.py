"""
Markdown chunking module using MarkdownHeaderTextSplitter with fallback to RecursiveCharacterTextSplitter.
"""

import time
import re
import logging
from typing import List, Dict, Any
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)


def count_words(text: str) -> int:
    """Counts words in text."""
    return len(text.split())


def get_page_numbers(
    char_start: int, char_end: int, page_markers: dict, total_pages: int
) -> tuple[int, int]:
    """Determines which pages a chunk spans based on character positions."""
    if not page_markers:
        return 1, 1

    page_start = 1
    page_end = total_pages

    for pos, page in sorted(page_markers.items()):
        if char_start < pos:
            break
        page_start = page

    for pos, page in sorted(page_markers.items()):
        if char_end <= pos:
            page_end = page - 1
            break
        page_end = page

    return page_start, max(page_start, page_end)


def extract_header_text(header_line: str) -> str:
    """Extract the header text without the # symbols."""
    match = re.match(r'^#+\s*(.+)$', header_line)
    if match:
        return match.group(1).strip()
    return header_line.strip()


def build_header_hierarchy_with_titles(
    chunks: List[Dict[str, Any]], markdown_text: str
) -> Dict[int, Dict[str, Any]]:
    """
    Builds a map of chunk positions to header information including titles.
    """
    header_map = {}

    current_headers = {
        level: {"index": None, "title": None} for level in range(1, 7)
    }

    for chunk in chunks:
        chunk_idx = chunk['chunk_index']
        content = chunk['text'].strip()

        if content.startswith('#'):
            lines = content.split('\n')
            first_line = lines[0].strip()

            level = 0
            for char in first_line:
                if char == '#':
                    level += 1
                else:
                    break

            if 1 <= level <= 6:
                header_text = extract_header_text(first_line)

                for lvl in range(level + 1, 7):
                    current_headers[lvl] = {"index": None, "title": None}

                level_prefix = f"H{level}^"
                current_headers[level] = {"index": chunk_idx, "title": level_prefix + header_text}

                parent_indices = []
                parent_titles = []
                for lvl in range(1, level):
                    if current_headers[lvl]["index"] is not None:
                        parent_indices.append(current_headers[lvl]["index"])
                        parent_titles.append(current_headers[lvl]["title"])

                header_map[chunk_idx] = {
                    'level': level,
                    'parent_indices': parent_indices,
                    'parent_titles': parent_titles,
                    'is_header': True,
                    'header_text': header_text
                }
            else:
                parent_indices = []
                parent_titles = []
                for lvl in range(1, 7):
                    if current_headers[lvl]["index"] is not None:
                        parent_indices.append(current_headers[lvl]["index"])
                        parent_titles.append(current_headers[lvl]["title"])

                header_map[chunk_idx] = {
                    'level': None,
                    'parent_indices': parent_indices,
                    'parent_titles': parent_titles,
                    'is_header': False,
                    'header_text': None
                }
        else:
            parent_indices = []
            parent_titles = []
            for lvl in range(1, 7):
                if current_headers[lvl]["index"] is not None:
                    parent_indices.append(current_headers[lvl]["index"])
                    parent_titles.append(current_headers[lvl]["title"])

            header_map[chunk_idx] = {
                'level': None,
                'parent_indices': parent_indices,
                'parent_titles': parent_titles,
                'is_header': False,
                'header_text': None
            }

    return header_map


def validate_sibling_contiguity(chunks: List[Dict[str, Any]]) -> bool:
    """Validates that sibling chunks are contiguous in the chunk list."""
    from collections import defaultdict
    chunk_groups = defaultdict(list)

    for i, chunk in enumerate(chunks):
        orig_id = chunk['original_chunk_id']
        chunk_groups[orig_id].append((i, chunk))

    issues_found = False
    for orig_id, chunk_list in chunk_groups.items():
        if len(chunk_list) > 1:
            chunk_list.sort(key=lambda x: x[0])
            indices = [x[0] for x in chunk_list]

            for i in range(1, len(indices)):
                if indices[i] != indices[i-1] + 1:
                    logger.warning(f"Non-contiguous siblings for chunk {orig_id}: {indices}")
                    issues_found = True
                    break

            for idx, (chunk_idx, chunk) in enumerate(chunk_list):
                if chunk['sentence_sibling_index'] != idx:
                    logger.warning(f"Incorrect sibling index for chunk {chunk_idx}")
                    issues_found = True

    return not issues_found


def chunk_markdown(
    markdown_text: str,
    metadata: dict,
    file_id: str,
    tenant_id: str,
    file_name: str,
    max_words: int = 350
) -> List[Dict[str, Any]]:
    """
    Performs chunking on markdown text using LangChain splitters.
    Uses MarkdownHeaderTextSplitter first, then RecursiveCharacterTextSplitter for oversized chunks.
    """
    start_time = time.time()
    logger.info(f"Starting markdown chunking for {file_name}, max chunk size: {max_words} words")

    headers_to_split_on = [
        ("#", "Header 1"),
        ("##", "Header 2"),
        ("###", "Header 3"),
        ("####", "Header 4"),
        ("#####", "Header 5"),
        ("######", "Header 6"),
    ]

    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False
    )

    md_docs = markdown_splitter.split_text(markdown_text)
    logger.info(f"MarkdownHeaderTextSplitter created {len(md_docs)} initial chunks")

    processed_chunks = []
    chunks_needing_recursive_split = []
    char_position = 0

    for i, doc in enumerate(md_docs):
        chunk_text = doc.page_content
        word_count = count_words(chunk_text)

        chunk_start = markdown_text.find(chunk_text, char_position)
        if chunk_start == -1:
            chunk_start = char_position
        chunk_end = chunk_start + len(chunk_text)

        page_start, page_end = get_page_numbers(
            chunk_start, chunk_end,
            metadata.get('page_markers', {}),
            metadata.get('total_pages', 1)
        )

        if word_count <= max_words:
            chunk_data = {
                "id": f"{tenant_id}:{file_id}:{len(processed_chunks)}",
                "text": chunk_text,
                "word_count": word_count,
                "char_count": len(chunk_text),
                "split_level": "markdown",
                "original_chunk_id": i,
                "chunk_index": len(processed_chunks),
                "page_start": page_start,
                "page_end": page_end,
                "headers_hierarchy": [],
                "headers_hierarchy_titles": [],
                "char_start_pos": chunk_start,
                "char_end_pos": chunk_end,
                "file_id": file_id,
                "tenant_id": tenant_id,
                "file_name": file_name,
                "total_pages": metadata.get('total_pages', 1),
                "timestamp": time.time(),
                "sentence_sibling_count": 1,
                "sentence_sibling_index": 0
            }
            processed_chunks.append(chunk_data)
        else:
            chunks_needing_recursive_split.append((i, chunk_text, chunk_start))

        char_position = chunk_end

    if chunks_needing_recursive_split:
        logger.info(f"Applying RecursiveCharacterTextSplitter to {len(chunks_needing_recursive_split)} oversized chunks")

        char_limit = max_words * 6

        recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=char_limit,
            chunk_overlap=0,
            separators=[". ", "! ", "? ", "; ", ", ", " ", ""],
            length_function=len,
            keep_separator="end"
        )

        for orig_id, text, parent_start in chunks_needing_recursive_split:
            sub_docs = recursive_splitter.split_text(text)
            total_siblings = len(sub_docs)
            local_pos = 0

            for sibling_idx, sub_text in enumerate(sub_docs):
                sub_word_count = count_words(sub_text)

                chunk_start = parent_start + text.find(sub_text, local_pos)
                chunk_end = chunk_start + len(sub_text)
                local_pos = chunk_end - parent_start

                page_start, page_end = get_page_numbers(
                    chunk_start, chunk_end,
                    metadata.get('page_markers', {}),
                    metadata.get('total_pages', 1)
                )

                chunk_data = {
                    "id": f"{tenant_id}:{file_id}:{len(processed_chunks)}",
                    "text": sub_text,
                    "word_count": sub_word_count,
                    "char_count": len(sub_text),
                    "split_level": "recursive",
                    "original_chunk_id": orig_id,
                    "chunk_index": len(processed_chunks),
                    "page_start": page_start,
                    "page_end": page_end,
                    "headers_hierarchy": [],
                    "headers_hierarchy_titles": [],
                    "char_start_pos": chunk_start,
                    "char_end_pos": chunk_end,
                    "file_id": file_id,
                    "tenant_id": tenant_id,
                    "file_name": file_name,
                    "total_pages": metadata.get('total_pages', 1),
                    "timestamp": time.time(),
                    "sentence_sibling_count": total_siblings,
                    "sentence_sibling_index": sibling_idx
                }
                processed_chunks.append(chunk_data)

    # Sort by document position
    processed_chunks.sort(key=lambda x: x["char_start_pos"])

    # Reassign IDs and indices
    for i, chunk in enumerate(processed_chunks):
        chunk["id"] = f"{tenant_id}:{file_id}:{i}"
        chunk["chunk_index"] = i

    # Validate sibling relationships
    validate_sibling_contiguity(processed_chunks)

    # Build header hierarchy
    header_map = build_header_hierarchy_with_titles(processed_chunks, markdown_text)

    for chunk in processed_chunks:
        chunk_idx = chunk['chunk_index']
        if chunk_idx in header_map:
            chunk['headers_hierarchy'] = header_map[chunk_idx]['parent_indices']
            chunk['headers_hierarchy_titles'] = header_map[chunk_idx]['parent_titles']
            if header_map[chunk_idx]['is_header']:
                chunk['is_header'] = True
                if header_map[chunk_idx]['level']:
                    chunk['header_level'] = header_map[chunk_idx]['level']
                if header_map[chunk_idx]['header_text']:
                    chunk['header_text'] = header_map[chunk_idx]['header_text']

    total_time = time.time() - start_time
    logger.info(f"Chunking completed in {total_time:.3f}s, created {len(processed_chunks)} chunks")

    return processed_chunks
