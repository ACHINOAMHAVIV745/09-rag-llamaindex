import truststore
truststore.inject_into_ssl()

import gradio as gr
from workflow import DocsRAGWorkflow

workflow = DocsRAGWorkflow(timeout=90, verbose=True)


async def chat(message, history):
    result = await workflow.run(query=message)

    text = result["answer"]
    if result["sources"]:
        text += "\n\n**Sources:**\n" + "\n".join(f"- {s}" for s in result["sources"])
    text += f"\n\n_route: {result['route']}_"
    return text


gr.ChatInterface(fn=chat, title="Agentic Docs RAG").launch()