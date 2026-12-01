import os
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from pypdf import PdfReader
import chromadb
from google import genai

load_dotenv()

app = FastAPI(title="RAG Knowledge Assistant")

# Allow React frontend (localhost:5173 or 3000) to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1. Initialize Gemini Client & Local Vector Store (ChromaDB)
ai_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
chroma_client = chromadb.PersistentClient(path="./vector_db")
collection = chroma_client.get_or_create_collection(name="knowledge_base")

EMBED_MODEL = "text-embedding-004"
LLM_MODEL = "gemini-2.0-flash"


# Helper: Split long text into overlapping chunks
def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


# Helper: Convert text into vector embedding
def get_embedding(text: str):
    response = ai_client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
    )
    return response.embeddings[0].values


# PIPELINE 1: Vector Ingestion Endpoint
@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    text = ""
    if file.filename.endswith(".pdf"):
        reader = PdfReader(file.file)
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
    elif file.filename.endswith((".txt", ".md")):
        content = await file.read()
        text = content.decode("utf-8")
    else:
        raise HTTPException(status_code=400, detail="Only PDF, TXT, or MD files supported.")

    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(status_code=400, detail="Document is empty.")

    ids, embeddings, documents, metadatas = [], [], [], []
    for idx, chunk in enumerate(chunks):
        ids.append(f"{file.filename}chunk{idx}")
        embeddings.append(get_embedding(chunk))
        documents.append(chunk)
        metadatas.append({"source": file.filename, "chunk": idx})

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas,
    )
    return {"message": f"Successfully indexed {len(chunks)} chunks from {file.filename}"}


# PIPELINE 2 & 3: Vector Retrieval + LLM Generation Endpoint
class QueryRequest(BaseModel):
    question: str
    top_k: int = 5  # Can set up to 10 as written in your notes


@app.post("/ask")
async def ask_question(req: QueryRequest):
    # Step 1: Embed user question
    query_vector = get_embedding(req.question)

    # Step 2: Semantic Search in Vector Store
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=req.top_k,
    )

    retrieved_docs = results["documents"][0] if results["documents"] else []
    retrieved_meta = results["metadatas"][0] if results["metadatas"] else []

    if not retrieved_docs:
        return {"answer": "No documents uploaded yet. Please upload a file first.", "sources": []}

    context = "\n\n---\n\n".join(retrieved_docs)
    sources = list({meta["source"] for meta in retrieved_meta})

    # Step 3: Call External LLM with User Question + RAG Context
    prompt = f"""You are a helpful, accurate assistant. Answer the user's question using ONLY the context provided below.
If the answer is not present in the context, state clearly that you do not have that information in the uploaded documents.

Context:
{context}

User Question: {req.question}
"""
    llm_response = ai_client.models.generate_content(
        model=LLM_MODEL,
        contents=prompt,
    )

    return {
        "answer": llm_response.text,
        "sources": sources,
    }
