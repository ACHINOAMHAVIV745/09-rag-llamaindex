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
from llama_index.core.program import LLMTextCompletionProgram
from llama_index.llms.cohere import Cohere

from prepare import load_documents
from schema import ExtractedItems

load_dotenv()

OUTPUT_FILE = Path("structured/items.json")
LLM_MODEL = "command-a-03-2025"
MIN_SECTION_CHARS = 40          # skip sections that are only a title
SECONDS_BETWEEN_CALLS = 4       # trial key: max 20 calls per minute
RATE_LIMIT_WAIT = 60            # if we still hit the limit, wait a full minute

PROMPT = """You extract structured information from documentation files written by AI coding tools.

Extract only items that are explicitly written in the section:
- decisions: a technical choice that was made (technology, approach, design, database/schema change).
- rules: an instruction developers must follow ("must", "always", "never", "only ... allowed", naming conventions).
- warnings: something sensitive, fragile, risky or "do not touch". If the section heading mentions a severity (LOW/MEDIUM/HIGH) or the text warns about what can break, extract it as a WARNING (with that severity), not as a rule.
Do NOT extract plain lists of shell commands, folder descriptions or general product descriptions.
Every item must be a full object with all its fields, not a plain string.
If nothing fits, return empty lists.

Section: {anchor}
---
{text}
---
"""

ID_PREFIX = {"decisions": "dec", "rules": "rule", "warnings": "warn"}


def section_anchor(section):
    """The section heading, e.g. '## Auth middleware - severity: HIGH'."""
    first_line = section.get_content().strip().splitlines()[0]
    if first_line.startswith("#"):
        return first_line
    return section.metadata.get("header_path", "/")


def extract_with_retry(program, anchor, text):
    """One LLM call. On rate limit (429) waits and tries once more."""
    for attempt in range(2):
        try:
            return program(anchor=anchor, text=text)
        except Exception as e:
            if "429" in str(e) and attempt == 0:
                print(f"    rate limit - waiting {RATE_LIMIT_WAIT}s and retrying")
                time.sleep(RATE_LIMIT_WAIT)
                continue
            print(f"    extraction failed: {str(e)[:200]}")
            return None


def main():
    if not os.getenv("COHERE_API_KEY"):
        print("COHERE_API_KEY is missing in .env - stopping.")
        return

    llm = Cohere(api_key=os.environ["COHERE_API_KEY"], model=LLM_MODEL, temperature=0)

    # Structured Data Extraction: the schema is sent inside the prompt,
    # and the answer is parsed and validated into ExtractedItems
    program = LLMTextCompletionProgram.from_defaults(
        output_cls=ExtractedItems,
        prompt_template_str=PROMPT,
        llm=llm,
    )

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

        extracted = extract_with_retry(program, anchor, text)
        time.sleep(SECONDS_BETWEEN_CALLS)   # always wait, also after a failure

        if extracted is None:
            continue

        source = {"tool": tool, "file": rel_path, "anchor": anchor}
        for kind in items:
            for obj in getattr(extracted, kind):
                item = obj.model_dump()
                item["id"] = f"{ID_PREFIX[kind]}-{len(items[kind]) + 1:03d}"
                item["source"] = source
                item["observed_at"] = item.get("date") or meta.get("last_modified_date")
                items[kind].append(item)

        found = sum(len(getattr(extracted, k)) for k in items)
        print(f"    found {found} items")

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