import os
import shutil
import gc
from contextlib import asynccontextmanager 
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel, Field
from typing import List, Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import io
import json

from google.cloud import vision
from pdf2image import convert_from_bytes
from PIL import Image

from langchain_core.runnables import Runnable, RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_text_splitters import RecursiveCharacterTextSplitter


load_dotenv()
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "service_account_key.json"

POPPLER_BIN_PATH = os.getenv("POPPLER_BIN_PATH", r"C:\Program Files\poppler-25.11.0\Library\bin")

llm: Optional[ChatGoogleGenerativeAI] = None
embeddings: Optional[GoogleGenerativeAIEmbeddings] = None
chain: Optional[Runnable] = None 
vision_client: Optional[vision.ImageAnnotatorClient] = None
vector_store: Optional[Chroma] = None

# LIFESPAN
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Запуск
    print("--- LIFESPAN: Starting up... ---")
    
    global llm, embeddings, vision_client
    
    api_key = os.getenv("GOOGLE_API_KEY") 
    if not api_key:
        print("STARTUP ERROR: Google Gemini API key not found.")
    else:
        print("Loading Embeddings & LLM...")
        embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001", google_api_key=api_key)
        llm = ChatGoogleGenerativeAI(model="models/gemini-pro-latest", google_api_key=api_key)
    
    try:
        vision_client = vision.ImageAnnotatorClient()
        print("--- Google Cloud Vision client ready ---")
    except Exception as e:
        print(f"STARTUP ERROR: Could not connect to Cloud Vision: {e}")
    
    # Тут сервер починає працювати і приймати запити
    yield 
    
    # Вимкнення
    print("--- LIFESPAN: Shutting down... ---")
    global chain, vector_store
    
    # Чистика пам'яті
    chain = None
    vector_store = None
    gc.collect()
    print("--- Resources cleaned up ---")

# Pydantic Моделі
class QueryRequest(BaseModel):
    question: str
class QueryResponse(BaseModel):
    answer: str

class Resume(BaseModel):
    name: str = Field(description="The full name of the applicant")
    email: str = Field(description="The email address of the applicant")
    skills: List[str] = Field(description="A list of 3-5 key technical skills")
    years_of_experience: int = Field(description="Total years of professional experience")

# Передаю lifespan
app = FastAPI(
    title="OCR & RAG Document API",
    lifespan=lifespan 
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    global chain, embeddings, llm, vision_client, vector_store
    
    if not all([llm, embeddings, vision_client]):
        return JSONResponse(status_code=500, content={"message": "Server is not ready yet."})
    
    try:
        # Очищення попередніх даних
        if vector_store:
            print("Cleaning up old vector store...")
            vector_store = None
            chain = None
            gc.collect()
        
        if os.path.exists("./chroma_db_pdf"):
            try:
                shutil.rmtree("./chroma_db_pdf")
            except PermissionError:
                print("WARNING: Could not delete old DB folder (locked). Trying to overwrite...")

        print(f"File uploaded: {file.filename}")
        file_data = await file.read()
        images = []
        full_text = ""

        # OCR Логіка
        if file.content_type == "application/pdf":
            print("Processing PDF...")
            images = convert_from_bytes(file_data, poppler_path=POPPLER_BIN_PATH)
        elif file.content_type in ["image/jpeg", "image/png"]:
            print("Processing Image...")
            image = Image.open(io.BytesIO(file_data))
            images.append(image)
        else:
            return JSONResponse(status_code=400, content={"message": "Unsupported file type."})

        # Google Vision
        print(f"Sending {len(images)} images to Google Cloud Vision...")
        for i, image in enumerate(images):
            if image.mode != 'RGB': image = image.convert('RGB')
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_bytes = img_byte_arr.getvalue()
            
            gcp_image = vision.Image(content=img_bytes)
            response = vision_client.document_text_detection(image=gcp_image)
            if response.full_text_annotation:
                full_text += response.full_text_annotation.text + "\n\n"
        
        if not full_text.strip():
             return JSONResponse(status_code=400, content={"message": "OCR found no text."})

        # Розбивка
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        all_splits = text_splitter.create_documents([full_text])
        print(f"Text split into {len(all_splits)} chunks.")

        # Entity Extraction
        print("Extracting entities...")
        extraction_prompt = ChatPromptTemplate.from_template(
            """
            You are a data extraction assistant. 
            Extract fields: name, email, skills (list), years_of_experience (int).
            Return ONLY valid JSON. No markdown.
            If missing, set to null.
            Text: {extraction_text}
            """
        )
        extraction_chain = extraction_prompt | llm | StrOutputParser()
        extraction_text = " ".join([doc.page_content for doc in all_splits])[:4000]
        
        extracted_data_json = None
        try:
            raw_json = await extraction_chain.ainvoke({"extraction_text": extraction_text})
            raw_json = raw_json.replace("```json", "").replace("```", "").strip()
            data_dict = json.loads(raw_json)
            extracted_data_json = Resume(**data_dict).dict()
            print("--- Entities Extracted ---")
        except Exception as e:
            print(f"Extraction Warning: {e}")

        # RAG Setup
        vector_store = Chroma.from_documents(
            documents=all_splits,
            embedding=embeddings,
            persist_directory="./chroma_db_pdf"
        )
        retriever = vector_store.as_retriever(search_kwargs={"k": 3})
        
        rag_prompt = ChatPromptTemplate.from_template(
            """Answer based ONLY on context: {context}
            Question: {question}
            If unknown, say "I don't know"."""
        )
        def format_docs(docs):
            return "\n".join(doc.page_content for doc in docs)
            
        chain = (
            {"context": retriever | format_docs, "question": RunnablePassthrough()}
            | rag_prompt
            | llm
            | StrOutputParser()
        )
        
        print("--- RAG Chain Ready ---")
        
        return JSONResponse(status_code=200, content={
            "message": f"File '{file.filename}' processed successfully.",
            "extracted_data": extracted_data_json
        })

    except Exception as e:
        print(f"ERROR: {e}")
        return JSONResponse(status_code=500, content={"message": f"Error: {str(e)}"})


@app.get("/")
async def get_index():
    return FileResponse("index.html")

@app.get("/app.js")
async def get_app_js():
    return FileResponse("app.js")

@app.post("/query", response_model=QueryResponse)
async def query_rag(request: QueryRequest):
    global chain
    if chain is None:
        return QueryResponse(answer="Please upload a document first.")
    
    answer = await chain.ainvoke(request.question)
    return QueryResponse(answer=answer)