from llama_index.utils.workflow import draw_all_possible_flows
from workflow import DocsRAGWorkflow

draw_all_possible_flows(DocsRAGWorkflow, filename="workflow_flow.html")
print("saved workflow_flow.html")