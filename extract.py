import truststore
truststore.inject_into_ssl()

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from llama_index.core.node_parser import MarkdownNodeParser
from llama_index.core.prompts import PromptTemplate
from llama_index.llms.cohere import Cohere

from prepare import load_documents
from schema import ExtractedItems

load_dotenv()

OUTPUT_FILE = Path("structured/items.json")
LLM_MODEL = "command-r-plus"
MIN_SECTION_CHARS = 40          # skip sections that are only a title
SECONDS_BETWEEN_CALLS = 3.5     # stay under the Cohere trial rate limit

PROMPT = PromptTemplate(
    "You extract structured information from documentation written by AI coding tools.\n"
    "Read the section below and extract every technical decision, rule/guideline and warning it contains.\n"
    "Only extract what is explicitly written. If the section contains none of them, return empty lists.\n\n"
    "Section: {anchor}\n"
    "---\n{text}\n---"
)

ID_PREFIX = {"decisions": "dec", "rules": "rule", "warnings": "warn"}


def section_anchor(section):
    """The section heading, e.g. '## Auth middleware - severity: HIGH'."""
    first_line = section.get_content().strip().splitlines()[0]
    if first_line.startswith("#"):
        return first_line
    return section.metadata.get("header_path", "/")


def main():
    llm = Cohere(api_key=os.environ["COHERE_API_KEY"], model=LLM_MODEL)

    documents = load_documents()
    sections = MarkdownNodeParser().get_nodes_from_documents(documents)
    print(f"{len(sections)} sections to scan\n")

    sources = {}   # tool -> {file path -> file info}
    items = {"decisions": [], "rules": [], "warnings": []}

    for i, section in enumerate(sections, 1):
        meta = section.metadata
        tool = meta["tool"]
        abs_path = meta["file_path"]
        rel_path = os.path.relpath(abs_path).replace("\\", "/")

        # remember every source file (for the "sources" part of the JSON)
        sources.setdefault(tool, {})[rel_path] = {
            "path": rel_path,
            "last_modified": meta.get("last_modified_date"),
            "hash": "sha256:" + hashlib.sha256(Path(abs_path).read_bytes()).hexdigest(),
        }

        text = section.get_content()
        if len(text.strip()) < MIN_SECTION_CHARS:
            continue

        anchor = section_anchor(section)
        print(f"[{i}/{len(sections)}] {tool} | {rel_path} | {anchor}")

        try:
            extracted = llm.structured_predict(ExtractedItems, PROMPT, anchor=anchor, text=text)
        except Exception as e:
            print(f"    extraction failed: {e}")
            continue

        # add id + source to every item (the code knows the source, not the LLM)
        source = {"tool": tool, "file": rel_path, "anchor": anchor}
        for kind in items:
            for obj in getattr(extracted, kind):
                item = obj.model_dump()
                item["id"] = f"{ID_PREFIX[kind]}-{len(items[kind]) + 1:03d}"
                item["source"] = source
                item["observed_at"] = item.get("date") or meta.get("last_modified_date")
                items[kind].append(item)

        time.sleep(SECONDS_BETWEEN_CALLS)

    output = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [
            {"tool": tool, "files": list(files.values())}
            for tool, files in sources.items()
        ],
        "items": items,
    }

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nsaved to {OUTPUT_FILE}:")
    for kind, lst in items.items():
        print(f"  {kind}: {len(lst)}")


if __name__ == "__main__":
    main()