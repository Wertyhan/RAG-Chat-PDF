import os
from dotenv import load_dotenv

import shutil

from pydantic import BaseModel

from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

class QueryRequest(BaseModel):
    question: str

class QueryResponse(BaseModel):
    answer: str

app = FastAPI(
    title="RAG API",
    description="API для відповідей на питання по наданій .pdf статті",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

llm = None
embeddings = None
chain = None 
vector_store = None


@app.on_event("startup")
def startup_event():
    global llm, embeddings
    
    print("Завантаження .env...")
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY") 
    if not api_key:
        print("ПОМИЛКА: API ключ не знайдено.")
        return

    print("Завантаження Embeddings моделі...")
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/embedding-001", 
        google_api_key=api_key
    )

    print("Завантаження LLM...")
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-pro", 
        google_api_key=api_key
    )
    
    print("--- Сервер готовий до завантаження PDF ---")


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    global chain, vector_store, embeddings, llm
    
    if not llm or not embeddings:
        return JSONResponse(status_code=500, content={"message": "Сервер ще не готовий."})
    
    try:
        # Очищую стару базу даних
        if os.path.exists("./chroma_db_pdf"):
            shutil.rmtree("./chroma_db_pdf")
        
        # Зберігаю PDF тимчасово
        temp_file_path = f"./{file.filename}"
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        print(f"Завантажено файл: {file.filename}")

        # Завантажую PDF
        loader = PyPDFLoader(temp_file_path)
        docs = loader.load()

        # Розбиваю на частини
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        all_splits = text_splitter.split_documents(docs)
        
        print(f"Файл розбито на {len(all_splits)} частин.")

        # Створюю векторну базу
        vector_store = Chroma.from_documents(
            documents=all_splits,
            embedding=embeddings,
            persist_directory="./chroma_db_pdf" 
        )
        retriever = vector_store.as_retriever(search_kwargs={"k": 3})
        
        # Створюю ланцюжок
        prompt = ChatPromptTemplate.from_template(
            """Use the context provided to answer the question. 
            If you don't know the answer, just say “I don't know.”
            Question: {question}
            Context: {context}
            Answer:""")
        
        def format_docs(docs):
            return "\n".join(doc.page_content for doc in docs)

        chain = (
            {"context": retriever | format_docs, "question": RunnablePassthrough()}
            | prompt
            | llm
            | StrOutputParser()
        )
        
        print("--- Новий RAG-ланцюжок (PDF) створено! ---")
        return JSONResponse(status_code=200, content={"message": f"Файл '{file.filename}' успішно проіндексовано."})

    except Exception as e:
        print(f"Помилка при обробці PDF: {e}")
        return JSONResponse(status_code=500, content={"message": f"Помилка при обробці файлу: {e}"})

# Ендпоінти 
@app.get("/")
async def get_index():
    return FileResponse("index.html")

@app.get("/app.js")
async def get_app_js():
    return FileResponse("app.js")

# Ендпоінт для запитів
@app.post("/query", response_model=QueryResponse)
async def query_rag(request: QueryRequest):
    global chain
    if chain is None:
        return QueryResponse(answer="Помилка: Спершу завантажте PDF-файл.")

    print(f"Отримано запит: {request.question}")
    answer = await chain.ainvoke(request.question) 
    return QueryResponse(answer=answer)