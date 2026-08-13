import asyncio
import os
import langsmith as ls
from langsmith import traceable

# Configure dummy env to allow LangSmith client to initialize without errors
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "dummy"

@traceable(run_type="chain")
async def my_pipeline():
    print("Calling set_run_metadata with dict...")
    try:
        ls.set_run_metadata({"cache_status": "hit_l1"})
        print(" -> Success with dict!")
    except Exception as e:
        print(f" -> Error with dict: {type(e).__name__} - {e}")
        
    print("\nCalling set_run_metadata with kwargs...")
    try:
        ls.set_run_metadata(cache_status="hit_l1")
        print(" -> Success with kwargs!")
    except Exception as e:
        print(f" -> Error with kwargs: {type(e).__name__} - {e}")

async def main():
    await my_pipeline()

if __name__ == "__main__":
    asyncio.run(main())
