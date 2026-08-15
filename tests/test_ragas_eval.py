import os
import sys
import time
import json
import asyncio
import requests
import uuid
from datasets import Dataset
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Append project root to sys.path so we can import backend packages
sys.path.append("/app")

# Stub langchain_community.chat_models.vertexai because standard langchain-community on this custom platform is missing it
from unittest.mock import MagicMock
sys.modules['langchain_community.chat_models.vertexai'] = MagicMock()

# Import models to match database schema
from backend.db.models import Base, Document, User
from backend.core.config import settings

BASE_URL = "http://localhost:8000/api"
PASSWORD = "testpassword123"

# Ragas Evaluator configurations
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from ragas.llms import LangchainLLMWrapper
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas import evaluate
from ragas.metrics import faithfulness, context_recall, context_precision

async def get_document_details() -> tuple[dict, dict]:
    """Queries PostgreSQL database to discover document UUIDs and owner emails."""
    print("Connecting to database at:", settings.DATABASE_URL)
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    pdf_info = None
    video_info = None
    
    # We specify the exact document IDs containing Qdrant chunks to avoid choosing empty duplicate runs
    target_pdf_id = uuid.UUID("9d9a45d8-ef2e-4288-a070-9b9718ba66d2")
    target_video_id = uuid.UUID("581aa4d1-8ceb-44ab-8d53-459c1b86823f")
    
    async with async_session() as session:
        # Search for PDF document
        result = await session.execute(
            select(Document, User)
            .join(User, Document.user_id == User.id)
            .filter(Document.id == target_pdf_id)
        )
        row = result.first()
        if row:
            doc, user = row
            pdf_info = {"id": str(doc.id), "email": user.email}
            print(f"Discovered PDF Document ID: {pdf_info['id']} owned by {pdf_info['email']}")

        # Search for Video document
        result = await session.execute(
            select(Document, User)
            .join(User, Document.user_id == User.id)
            .filter(Document.id == target_video_id)
        )
        row = result.first()
        if row:
            doc, user = row
            video_info = {"id": str(doc.id), "email": user.email}
            print(f"Discovered Video Document ID: {video_info['id']} owned by {video_info['email']}")
            
    await engine.dispose()
    return pdf_info, video_info

def get_auth_token(email: str) -> str:
    """Authenticates with the API and returns access token."""
    print(f"Authenticating user {email}...")
    resp = requests.post(f"{BASE_URL}/auth/login", data={"username": email, "password": PASSWORD})
    if resp.status_code != 200:
        raise RuntimeError(f"Login failed for {email}: {resp.status_code} {resp.text}")
    
    token = resp.json()["access_token"]
    print(f"Authentication successful for {email}, token acquired.")
    return token

def run_evaluation(pdf_info: dict, video_info: dict):
    # 1. Get login tokens for both owners
    pdf_token = get_auth_token(pdf_info["email"])
    video_token = get_auth_token(video_info["email"])

    # 2. Define evaluation queries and ground-truth references
    eval_queries = [
        # PDF Queries
        {
            "type": "pdf",
            "document_id": pdf_info["id"],
            "token": pdf_token,
            "query": "How many attention heads (h) were used in the base Transformer model?",
            "ground_truth": "The base Transformer model uses 8 attention heads (h)."
        },
        {
            "type": "pdf",
            "document_id": pdf_info["id"],
            "token": pdf_token,
            "query": "Based on Figure 2, what are the three inputs to the Scaled Dot-Product Attention?",
            "ground_truth": "The three inputs to the Scaled Dot-Product Attention are Query (Q), Key (K), and Value (V)."
        },
        {
            "type": "pdf",
            "document_id": pdf_info["id"],
            "token": pdf_token,
            "query": "What is the BLEU score achieved by the English-to-German translation model in the paper?",
            "ground_truth": "On the English-to-German translation task, the Transformer base model achieves a BLEU score of 27.3, and the big model achieves a BLEU score of 28.4."
        },
        {
            "type": "pdf",
            "document_id": pdf_info["id"],
            "token": pdf_token,
            "query": "Look at the model architecture in Figure 1. What components are shown on the left side (the encoder block)?",
            "ground_truth": "The left side of Figure 1 shows the encoder block, which consists of a stack of N = 6 identical layers, each containing a Multi-Head Attention sub-layer followed by a Position-wise Fully Connected Feed-Forward Network, with residual connections and layer normalization."
        },
        # Video/Audio Queries
        {
            "type": "video",
            "document_id": video_info["id"],
            "token": video_token,
            "query": "What does JFK say about choosing to go to the moon?",
            "ground_truth": "While JFK does not explicitly mention 'choosing' to go to the moon in this video segment, he notes that 'the eyes of the world now look into space, to the moon and to the planets beyond,' and states that 'the exploration of space will go ahead, whether we join in it or not,' declaring that 'this generation does not intend to founder in the backwash of the coming age of space.'"
        },
        {
            "type": "video",
            "document_id": video_info["id"],
            "token": video_token,
            "query": "Look closely at the keyframes: How many microphones are visible on the podium? And what is the exact color and pattern of the tie worn by the person standing immediately to JFK's right?",
            "ground_truth": "There are 4 microphones visible on the podium (three clustered together and one separate gooseneck microphone). The person standing immediately to JFK's right is wearing a solid dark tie with no pattern."
        }
    ]

    # 3. Query the chat API with cache bypass
    questions = []
    answers = []
    contexts = []
    ground_truths = []

    print("\n--- QUERYING CHAT API (Bypassing Cache) ---")
    for i, q in enumerate(eval_queries):
        print(f"\nQuery {i+1}/6 ({q['type'].upper()}): '{q['query']}'")
        payload = {
            "document_id": q["document_id"],
            "query": q["query"],
            "bypass_cache": True
        }
        
        headers = {"Authorization": f"Bearer {q['token']}"}
        
        t0 = time.time()
        resp = requests.post(f"{BASE_URL}/chat/", json=payload, headers=headers)
        duration = time.time() - t0
        
        if resp.status_code != 200:
            print(f"Error querying endpoint: {resp.status_code} - {resp.text}")
            continue
            
        data = resp.json()
        ans = data.get("answer", "")
        ctx = data.get("retrieved_contexts", [])
        
        print(f"Response ({duration:.2f}s): {ans[:150]}...")
        print(f"Retrieved context chunks: {len(ctx)}")
        
        questions.append(q["query"])
        answers.append(ans)
        contexts.append(ctx)
        ground_truths.append(q["ground_truth"])
        
        # Sleep to avoid quota limits during LLM generation
        time.sleep(2)

    # 4. Initialize Ragas models
    print("\n--- INITIALIZING RAGAS EVALUATION MODELS ---")
    from langchain_core.rate_limiters import InMemoryRateLimiter
    
    # 0.25 requests per second = max 1 request every 4 seconds, smoothing bursts
    rate_limiter = InMemoryRateLimiter(
        requests_per_second=0.25,
        check_every_n_seconds=0.1,
        max_bucket_size=1
    )
    evaluator_llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite", 
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.0,
        rate_limiter=rate_limiter
    )
    evaluator_embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-2-preview", 
        google_api_key=settings.GEMINI_API_KEY
    )
    
    ragas_llm = LangchainLLMWrapper(evaluator_llm)
    ragas_embeddings = LangchainEmbeddingsWrapper(evaluator_embeddings)

    # Attach models to metrics
    faithfulness.llm = ragas_llm
    context_recall.llm = ragas_llm
    context_precision.llm = ragas_llm

    metrics = [faithfulness, context_recall, context_precision]
    
    from ragas.run_config import RunConfig
    run_config = RunConfig(timeout=600, max_workers=1, max_retries=10, max_wait=60)

    # Helper function for incremental writing
    os.makedirs("data", exist_ok=True)
    report_path = "data/ragas_eval_results.json"

    def write_incremental_report(current_sample_scores, total_count):
        summary = {
            "faithfulness": 0.0,
            "context_recall": 0.0,
            "context_precision": 0.0
        }
        valid_samples = 0
        for item in current_sample_scores:
            if "scores" in item:
                valid_samples += 1
                for k in summary:
                    summary[k] += item["scores"][k]
        if valid_samples > 0:
            for k in summary:
                summary[k] /= valid_samples

        report_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "completed_samples": len(current_sample_scores),
            "total_samples": total_count,
            "status": "completed" if len(current_sample_scores) == total_count else "in_progress",
            "summary": summary,
            "results": current_sample_scores
        }
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2)
        print(f"-> Incremental checkpoint saved to {report_path} ({len(current_sample_scores)}/{total_count} samples)")

    # 5. Run Ragas evaluations sample-by-sample (Rate Limiting + Incremental Persistence)
    print("\n--- RUNNING RAGAS METRICS ---")
    sample_scores = []
    
    for i in range(len(questions)):
        print(f"\n==================================================")
        print(f"Evaluating sample {i+1}/{len(questions)}: {questions[i]}")
        print(f"==================================================")
        
        # Prepare a dataset of 1 sample
        single_dict = {
            "question": [questions[i]],
            "contexts": [contexts[i]],
            "answer": [answers[i]],
            "ground_truth": [ground_truths[i]]
        }
        dataset = Dataset.from_dict(single_dict)
        
        try:
            res = evaluate(
                dataset=dataset,
                metrics=metrics,
                run_config=run_config
            )
            # Convert EvaluationResult to pandas DataFrame to safely read scores
            df = res.to_pandas()
            scores_dict = {
                "sample_index": i + 1,
                "question": questions[i],
                "answer": answers[i],
                "contexts": contexts[i],
                "ground_truth": ground_truths[i],
                "scores": {
                    "faithfulness": float(df.iloc[0].get("faithfulness", 0.0)),
                    "context_recall": float(df.iloc[0].get("context_recall", 0.0)),
                    "context_precision": float(df.iloc[0].get("context_precision", 0.0))
                }
            }
            print("Scores:", json.dumps(scores_dict["scores"], indent=2))
            sample_scores.append(scores_dict)
        except Exception as e:
            print(f"Error evaluating sample {i+1}: {e}")
            sample_scores.append({
                "sample_index": i + 1,
                "question": questions[i],
                "answer": answers[i],
                "contexts": contexts[i],
                "ground_truth": ground_truths[i],
                "error": str(e)
            })
            
        # Incremental write immediately after every sample completes
        write_incremental_report(sample_scores, len(questions))

        # Rate-limiting delay between sample evaluations
        if i + 1 < len(questions):
            print("Sleeping 5 seconds before next sample to avoid rate limits...")
            time.sleep(5)

    # 6. Final summary print
    print("\n==================================================")
    print("--- FINAL EVALUATION COMPLETE ---")
    print("==================================================")
    with open(report_path, "r", encoding="utf-8") as f:
        final_report = json.load(f)
    print(json.dumps(final_report["summary"], indent=2))
    print(f"\nFinal report saved to: {report_path}")

if __name__ == "__main__":
    # Run postgres lookup in a temporary event loop
    pdf_info, video_info = asyncio.run(get_document_details())
    if not pdf_info or not video_info:
        print("Error: Could not find targeted documents in PostgreSQL DB.")
        sys.exit(1)
        
    # Run the main Ragas evaluation pipeline synchronously in the main thread
    run_evaluation(pdf_info, video_info)
