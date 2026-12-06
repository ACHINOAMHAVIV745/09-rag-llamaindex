import os
from netfree_unstrict_ssl import unstrict_ssl
unstrict_ssl()

import os
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

load_dotenv()

pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])

if not pc.has_index("first"):
    pc.create_index(
        name="first",
        dimension=1024,       # matches Cohere embed-english-v3.0
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )
    print("index created")
else:
    print("index already exists")

print(pc.list_indexes().names())