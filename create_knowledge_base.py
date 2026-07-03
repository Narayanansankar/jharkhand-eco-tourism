import os
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OllamaEmbeddings

# --- Configuration ---
KNOWLEDGE_BASE_DIR = 'knowledge_base'
VECTOR_STORE_PATH = 'vector_store'
OLLAMA_MODEL = "mistral:7b" # Use a model that fits your system's RAM

def create_and_save_vector_store():
    """
    Reads documents from the knowledge base, creates embeddings,
    and saves the FAISS vector store to a local directory.
    This script needs to be run only once, or whenever the knowledge base is updated.
    """
    print("Starting the creation of the vector store...")
    
    if not os.path.exists(KNOWLEDGE_BASE_DIR):
        print(f"Error: Knowledge base directory '{KNOWLEDGE_BASE_DIR}' not found.")
        return

    loader = DirectoryLoader(KNOWLEDGE_BASE_DIR, glob="**/*.txt", loader_cls=TextLoader, show_progress=True)
    documents = loader.load()
    
    if not documents:
        print("No .txt documents found in the knowledge base directory.")
        return

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=200)
    texts = text_splitter.split_documents(documents)

    print(f"Creating embeddings for {len(texts)} text chunks using '{OLLAMA_MODEL}'.")
    print("This process might take several minutes depending on your system...")
    
    try:
        embeddings = OllamaEmbeddings(model=OLLAMA_MODEL)
        vector_store = FAISS.from_documents(texts, embeddings)
        vector_store.save_local(VECTOR_STORE_PATH)
        print(f"✅ Vector store created and saved successfully at: '{VECTOR_STORE_PATH}'")
    except Exception as e:
        print(f"\n--- AN ERROR OCCURRED ---")
        print(f"Error: {e}")
        print("Troubleshooting:")
        print("1. Make sure Ollama is running.")
        print(f"2. Ensure the model '{OLLAMA_MODEL}' is downloaded (run 'ollama pull {OLLAMA_MODEL}').")
        print("3. Check if your system has enough RAM to run the model.")

if __name__ == '__main__':
    create_and_save_vector_store()