import truststore
truststore.inject_into_ssl()

import json
import os
from datetime import date

from llama_index.core.postprocessor import SimilarityPostprocessor
from dotenv import load_dotenv
from pinecone import Pinecone
from llama_index.core import VectorStoreIndex, get_response_synthesizer
from llama_index.core.llms import ChatMessage
from llama_index.core.program import LLMTextCompletionProgram
from llama_index.core.prompts import PromptTemplate
from llama_index.core.schema import NodeWithScore
from llama_index.core.selectors import LLMSingleSelector
from llama_index.core.tools import ToolMetadata
from llama_index.core.workflow import (
    Workflow, step, Event, StartEvent, StopEvent, Context,
)
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.llms.cohere import Cohere
from llama_index.vector_stores.pinecone import PineconeVectorStore

from schema import StructuredQuery
from structured_store import load_items, run_query

load_dotenv()

INDEX_NAME = "first"
NAMESPACE = "md-docs"
LLM_MODEL = "command-a-03-2025"

TOP_K = 5
MIN_SCORE = 0.3
MAX_ATTEMPTS = 2
MIN_QUERY_LEN = 3

# the two options the router chooses between
ROUTES = [
    ToolMetadata(
        name="semantic",
        description=(
            "Semantic search over the documentation text. Best for open questions about how "
            "something works, how to install or run, explanations and general descriptions."
        ),
    ),
    ToolMetadata(
        name="structured",
        description=(
            "Structured lookup over extracted decisions, rules and warnings. Best for questions "
            "asking for a full list (all decisions, every warning), the latest / current version "
            "of a rule or decision, or anything limited to a time range (last week, last month)."
        ),
    ),
]

QUERY_PROMPT = PromptTemplate(
    "Today is {today}.\n"
    "Translate the user question into a structured query over extracted project items "
    "(decisions, rules, warnings).\n"
    "- 'sensitive', 'risky', 'do not touch', 'fragile' mean item_type = warnings.\n"
    "- Set keyword ONLY for a specific technical topic (e.g. rtl, db, auth, color). "
    "Never use words that just describe the item type (sensitive, warning, decision, rule, change) "
    "as the keyword. If there is no specific topic, keyword must be null.\n"
    "Question: {query}"
)

STRUCTURED_ANSWER_PROMPT = PromptTemplate(
    "Answer the question using ONLY the items below (JSON). They are sorted newest first.\n"
    "Item types: 'warnings' are the items marked as sensitive / risky / fragile / do-not-touch; "
    "'decisions' are technical decisions; 'rules' are guidelines developers must follow.\n"
    "The items were already filtered to match the question: mention EVERY item, do not drop any. "
    "Mention dates where relevant.\n"
    "If an item says it supersedes an older one, treat the newer one as the valid one.\n\n"
    "Items:\n{items}\n\n"
    "Question: {query}\n"
    "Answer:"
)


# ---------- Events ----------
class RouteEvent(Event):
    query: str


class QueryEvent(Event):
    query: str


class RetrievedEvent(Event):
    nodes: list[NodeWithScore]


class RetryEvent(Event):
    reason: str


class SynthesizeEvent(Event):
    nodes: list[NodeWithScore]


class StructuredQueryEvent(Event):
    query: str


class StructuredResultEvent(Event):
    results: list[dict]


# ---------- Workflow ----------
class DocsRAGWorkflow(Workflow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        embed_model = CohereEmbedding(
            api_key=os.environ["COHERE_API_KEY"],
            model_name="embed-multilingual-v3.0",
            input_type="search_query",
        )
        self.llm = Cohere(api_key=os.environ["COHERE_API_KEY"], model=LLM_MODEL)

        pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
        vector_store = PineconeVectorStore(pinecone_index=pc.Index(INDEX_NAME), namespace=NAMESPACE)
        index = VectorStoreIndex.from_vector_store(vector_store, embed_model=embed_model)

        self.retriever = index.as_retriever(similarity_top_k=TOP_K)
        self.synthesizer = get_response_synthesizer(llm=self.llm, response_mode="compact")
        self.selector = LLMSingleSelector.from_defaults(llm=self.llm)
        self.query_program = LLMTextCompletionProgram.from_defaults(
            output_cls=StructuredQuery, prompt=QUERY_PROMPT, llm=self.llm
        )
        self.items = load_items()   # None if extract.py was not run yet

    # Step 1: validate the question (no LLM)
    @step
    async def validate_query(self, ctx: Context, ev: StartEvent) -> RouteEvent | StopEvent:
        query = (ev.get("query") or "").strip()
        if len(query) < MIN_QUERY_LEN:
            return StopEvent(result={"answer": "Please type a question.", "sources": [], "route": "-"})

        await ctx.store.set("original_query", query)
        await ctx.store.set("attempts", 0)
        return RouteEvent(query=query)

    # Step 2: ROUTER - semantic or structured? (LLM)
    @step
    async def route(self, ctx: Context, ev: RouteEvent) -> QueryEvent | StructuredQueryEvent:
        if not self.items:   # no structured data yet -> semantic only
            await ctx.store.set("route", "semantic")
            return QueryEvent(query=ev.query)

        selection = await self.selector.aselect(ROUTES, ev.query)
        chosen = ROUTES[selection.ind].name
        await ctx.store.set("route", chosen)

        if chosen == "structured":
            return StructuredQueryEvent(query=ev.query)
        return QueryEvent(query=ev.query)

    # ===== Structured path =====

    # Step 3a: LLM builds a query by the schema, Python runs it on the JSON
    @step
    async def structured_query(self, ctx: Context, ev: StructuredQueryEvent) -> StructuredResultEvent | QueryEvent:
        today = date.today()
        q = await self.query_program.acall(query=ev.query, today=today.isoformat())
        print(f"    structured query: {q.model_dump()}")
        await ctx.store.set("structured_query", q.model_dump())

        results = run_query(q, self.items, today)
        if not results:   # validation: nothing found -> fall back to semantic search
            await ctx.store.set("route", "structured -> semantic (no items)")
            return QueryEvent(query=ev.query)

        return StructuredResultEvent(results=results)

    # Step 4a: answer from the structured results (LLM)
    @step
    async def structured_answer(self, ctx: Context, ev: StructuredResultEvent) -> StopEvent:
        query = await ctx.store.get("original_query")
        response = await self.llm.apredict(
            STRUCTURED_ANSWER_PROMPT,
            items=json.dumps(ev.results, ensure_ascii=False, indent=1),            query=query,
        )
        sources = sorted({
            f"{i['source']['tool']} / {i['source']['file']} {i['source']['anchor']}"
            for i in ev.results
        })
        return StopEvent(result={
            "answer": response,
            "sources": sources,
            "route": await ctx.store.get("route"),
        })

    # ===== Semantic path (same as before) =====

    @step
    async def retrieve(self, ctx: Context, ev: QueryEvent) -> RetrievedEvent:
        attempts = await ctx.store.get("attempts") + 1
        await ctx.store.set("attempts", attempts)
        nodes = await self.retriever.aretrieve(ev.query)
        return RetrievedEvent(nodes=nodes)

    @step
    async def evaluate(self, ctx: Context, ev: RetrievedEvent) -> SynthesizeEvent | RetryEvent | StopEvent:
        scores = [round(n.score or 0, 2) for n in ev.nodes]
        print(f"    retrieval scores: {scores}")
        postprocessor = SimilarityPostprocessor(similarity_cutoff=MIN_SCORE)
        good_nodes = postprocessor.postprocess_nodes(ev.nodes)
        if good_nodes:
            return SynthesizeEvent(nodes=good_nodes)

        attempts = await ctx.store.get("attempts")
        if attempts < MAX_ATTEMPTS:
            reason = "no results" if not ev.nodes else "low similarity scores"
            return RetryEvent(reason=reason)

        return StopEvent(result={
            "answer": "No relevant information was found in the documents.",
            "sources": [],
            "route": await ctx.store.get("route"),
        })

    @step
    async def rewrite_query(self, ctx: Context, ev: RetryEvent) -> QueryEvent:
        original = await ctx.store.get("original_query")
        prompt = (
            "The following question did not find good matches in a set of technical "
            f"project documentation files ({ev.reason}).\n"
            "Rewrite it as a short English search query using technical terms "
            "that would likely appear in such documentation. Return only the query.\n\n"
            f"Question: {original}"
        )
        response = await self.llm.achat([ChatMessage(role="user", content=prompt)])
        return QueryEvent(query=response.message.content.strip())

    @step
    async def synthesize(self, ctx: Context, ev: SynthesizeEvent) -> StopEvent:
        query = await ctx.store.get("original_query")
        response = await self.synthesizer.asynthesize(query, nodes=ev.nodes)
        sources = [
            f"{n.metadata.get('tool')} / {n.metadata.get('file_name')} "
            f"{n.metadata.get('header_path', '')} (score {n.score:.2f})"
            for n in ev.nodes
        ]
        return StopEvent(result={
            "answer": str(response),
            "sources": sources,
            "route": await ctx.store.get("route"),
        })