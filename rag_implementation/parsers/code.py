"""
Code parser module using Tree-sitter.
Provides deep code understanding through AST parsing for AI automation.
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Union, Optional, List, Dict, Any
from datetime import datetime
import uuid

from tree_sitter_languages import get_parser
import tree_sitter

from parsers.schemas import ParsedDocument


# MIME type mappings
MIME_TYPES = {
    '.py': 'text/x-python', '.js': 'application/javascript',
    '.ts': 'application/typescript', '.java': 'text/x-java',
    '.cpp': 'text/x-c++src', '.go': 'text/x-go',
    '.rs': 'text/x-rust', '.rb': 'text/x-ruby',
}

# Language mappings
LANGUAGE_MAP = {
    '.py': 'python', '.js': 'javascript', '.ts': 'typescript',
    '.java': 'java', '.cpp': 'cpp', '.go': 'go',
    '.rs': 'rust', '.rb': 'ruby',
}


def get_language_from_extension(file_ext: str) -> Optional[str]:
    """Get tree-sitter language name from file extension."""
    return LANGUAGE_MAP.get(file_ext.lower())


def extract_node_text(node: tree_sitter.Node, code_bytes: bytes) -> str:
    """Extract text content from a tree-sitter node."""
    return code_bytes[node.start_byte:node.end_byte].decode('utf8', errors='replace')


def extract_docstring_python(node: tree_sitter.Node, code_bytes: bytes) -> Optional[str]:
    """Extract docstring from Python function/class."""
    if node.type in ['function_definition', 'class_definition']:
        for child in node.children:
            if child.type == 'block':
                for stmt in child.children:
                    if stmt.type == 'expression_statement':
                        for expr_child in stmt.children:
                            if expr_child.type == 'string':
                                text = extract_node_text(expr_child, code_bytes)
                                return text.strip('"""').strip("'''").strip('"').strip("'").strip()
    return None


def query_python_functions(root_node: tree_sitter.Node, code_bytes: bytes) -> List[Dict[str, Any]]:
    """Extract function definitions from Python code."""
    functions = []

    def traverse(node):
        if node.type == 'function_definition':
            func_data = {
                'name': None,
                'line_start': node.start_point[0] + 1,
                'line_end': node.end_point[0] + 1,
                'parameters': [],
                'return_type': None,
                'docstring': None,
                'is_async': False,
            }

            for child in node.children:
                if child.type == 'identifier':
                    func_data['name'] = extract_node_text(child, code_bytes)
                elif child.type == 'parameters':
                    for param in child.children:
                        if param.type == 'identifier':
                            func_data['parameters'].append({'name': extract_node_text(param, code_bytes)})

            func_data['docstring'] = extract_docstring_python(node, code_bytes)

            if func_data['name']:
                functions.append(func_data)

        for child in node.children:
            traverse(child)

    traverse(root_node)
    return functions


def query_python_classes(root_node: tree_sitter.Node, code_bytes: bytes) -> List[Dict[str, Any]]:
    """Extract class definitions from Python code."""
    classes = []

    def traverse(node):
        if node.type == 'class_definition':
            class_data = {
                'name': None,
                'line_start': node.start_point[0] + 1,
                'line_end': node.end_point[0] + 1,
                'docstring': None,
                'methods': [],
            }

            for child in node.children:
                if child.type == 'identifier':
                    class_data['name'] = extract_node_text(child, code_bytes)
                elif child.type == 'block':
                    for stmt in child.children:
                        if stmt.type == 'function_definition':
                            for m_child in stmt.children:
                                if m_child.type == 'identifier':
                                    class_data['methods'].append(extract_node_text(m_child, code_bytes))
                                    break

            class_data['docstring'] = extract_docstring_python(node, code_bytes)

            if class_data['name']:
                classes.append(class_data)

        for child in node.children:
            if child.type != 'function_definition':
                traverse(child)

    traverse(root_node)
    return classes


def query_python_imports(root_node: tree_sitter.Node, code_bytes: bytes) -> List[Dict[str, Any]]:
    """Extract import statements from Python code."""
    imports = []

    def traverse(node):
        if node.type == 'import_statement':
            for child in node.children:
                if child.type == 'dotted_name':
                    imports.append({'module': extract_node_text(child, code_bytes), 'type': 'import'})
        elif node.type == 'import_from_statement':
            module_name = None
            for child in node.children:
                if child.type == 'dotted_name' and not module_name:
                    module_name = extract_node_text(child, code_bytes)
            if module_name:
                imports.append({'module': module_name, 'type': 'from_import'})

        for child in node.children:
            traverse(child)

    traverse(root_node)
    return imports


def extract_code_structure(tree: tree_sitter.Tree, code_bytes: bytes, language: str) -> Dict[str, Any]:
    """Extract structured information from code AST."""
    root_node = tree.root_node

    structure = {
        'language': language.capitalize(),
        'lines': root_node.end_point[0] + 1,
        'bytes': len(code_bytes),
    }

    if language == 'python':
        structure['functions'] = query_python_functions(root_node, code_bytes)
        structure['classes'] = query_python_classes(root_node, code_bytes)
        structure['imports'] = query_python_imports(root_node, code_bytes)
    else:
        structure['functions'] = []
        structure['classes'] = []
        structure['imports'] = []

    return structure


def format_code_as_markdown(code_text: str, structure: Dict, file_name: str, language: str) -> str:
    """Format code and structure as markdown."""
    lines = [f"# Code: {file_name}\n", "## Metadata"]
    lines.append(f"- **Language**: {structure.get('language', language.capitalize())}")
    lines.append(f"- **Lines**: {structure.get('lines', 0)}")
    lines.append(f"- **Functions**: {len(structure.get('functions', []))}")
    lines.append(f"- **Classes**: {len(structure.get('classes', []))}\n")

    imports = structure.get('imports', [])
    if imports:
        lines.append("## Imports")
        for imp in imports[:10]:
            lines.append(f"- `{imp['type']} {imp['module']}`")
        lines.append("")

    lines.append("## Structure\n")

    for cls in structure.get('classes', []):
        lines.append(f"### Class: {cls['name']} (lines {cls['line_start']}-{cls['line_end']})")
        if cls.get('methods'):
            lines.append(f"Methods: {', '.join(cls['methods'])}")
        if cls.get('docstring'):
            lines.append(f"> {cls['docstring']}\n")

    for func in structure.get('functions', []):
        params = ', '.join([p['name'] for p in func.get('parameters', [])])
        lines.append(f"### Function: {func['name']}({params}) (lines {func['line_start']}-{func['line_end']})")
        if func.get('docstring'):
            lines.append(f"> {func['docstring']}\n")

    lines.append(f"## Full Code\n```{language}\n{code_text}\n```")
    return "\n".join(lines)


def convert_code_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    extract_deep_structure: bool = True
) -> ParsedDocument:
    """
    Convert code files to markdown with Tree-sitter AST parsing.

    Args:
        source: File path or BytesIO stream
        file_name: Optional file name
        source_type: Source identifier
        extract_deep_structure: Enable AST extraction

    Returns:
        ParsedDocument with code structure
    """
    start_time = time.time()
    print(f"Starting code parsing with Tree-sitter...")

    file_path = None
    file_size = None
    file_created = None
    file_modified = None

    if isinstance(source, BytesIO):
        source.seek(0)
        code_bytes = source.read()
        file_size = len(code_bytes)
        if file_name is None:
            file_name = "code.txt"
    elif isinstance(source, (str, Path)):
        source_path = Path(source)
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name
        with open(source_path, 'rb') as f:
            code_bytes = f.read()
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"
    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    file_ext = Path(file_name).suffix.lower()
    language = get_language_from_extension(file_ext)
    mime_type = MIME_TYPES.get(file_ext, 'text/plain')

    if not language:
        print(f"Unsupported extension '{file_ext}', treating as text")
        language = 'text'
        extract_deep_structure = False

    code_text = code_bytes.decode('utf-8', errors='replace')

    structure = {}
    if extract_deep_structure and language != 'text':
        try:
            print(f"Parsing {language} code...")
            # Get parser for this language
            parser = get_parser(language)
            tree = parser.parse(code_bytes)
            structure = extract_code_structure(tree, code_bytes, language)
            print(f"  Functions: {len(structure.get('functions', []))}")
            print(f"  Classes: {len(structure.get('classes', []))}")
            print(f"  Imports: {len(structure.get('imports', []))}")
        except Exception as e:
            print(f"Warning: Tree-sitter failed: {e}")
            import traceback
            traceback.print_exc()
            extract_deep_structure = False

    if extract_deep_structure and structure:
        markdown_content = format_code_as_markdown(code_text, structure, file_name, language)
    else:
        markdown_content = f"# Code: {file_name}\n\n```{language}\n{code_text}\n```"
        structure = {'language': language.capitalize(), 'lines': len(code_text.splitlines())}

    total_time = time.time() - start_time
    num_chars = len(code_text)

    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "code",
        "source": source_type,
        "mime_type": mime_type,
        "metadata": {
            "size_bytes": file_size,
            "created_at": file_created,
            "modified_at": file_modified,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": structure if extract_deep_structure else None,
            "images": [],
            "captions": [],
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_chars // 4,
            "parser": "code_parser_v1.0_treesitter",
            "parsing_time_sec": total_time,
        },
    }

    print(f"Code parsing completed in {total_time:.3f}s")
    print(f"File: {file_name} ({language}), {len(code_text.splitlines())} lines")

    return parsed_document
