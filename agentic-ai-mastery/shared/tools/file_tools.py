"""Reusable file tools for agents."""
import os
from crewai.tools import tool

@tool("read file")
def read_file(file_path: str) -> str:
    """Read the content of a file."""
    if not os.path.isfile(file_path):
        return f"Error: File '{file_path}' does not exist."
    with open(file_path, 'r') as file:
        file_out = file.read()
        return file_out[:6500] if len(file_out) > 6500 else file_out

@tool("Write file")
def write_file(file_path: str, content: str) -> str:
    try:
        os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
        with open(file_path, 'w') as file:
            file.write(content)
        return f"Wrote {len(content)} chars to {file_path}"
    except Exception as e:
        return f"Error writing to file: {str(e)}"


@tool("list directory")
def list_directory(path: str = ".") -> str:
    """List files in a directory."""
    try:
        return "\n".join(
            f"  {i} ({os.path.getsize(os.path.join(path,i)):,}b)"
            if os.path.isfile(os.path.join(path,i)) else f"  {i}/"
            for i in sorted(os.listdir(path))
        ) or "Empty"
    except Exception as e:
        return f"Error: {e}"

@tool("search in file")
def search_in_file(filepath: str, term: str) -> str:
    """Search for a term in a file. Returns matching lines."""
    try:
        matches = []
        with open(filepath) as f:
            for n, line in enumerate(f, 1):
                if term.lower() in line.lower():
                    matches.append(f"  L{n}: {line.rstrip()}")
        return f"{len(matches)} matches:\n" + "\n".join(matches[:20]) if matches else "No matches"
    except Exception as e:
        return f"Error: {e}"   