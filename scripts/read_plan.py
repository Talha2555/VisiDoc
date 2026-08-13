import os
import glob
import sys

# Set standard output encoding to utf-8 if possible
if sys.stdout.encoding != 'utf-8':
    try:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    except Exception:
        pass

brain_dir = r"C:\Users\B.Traders\.gemini\antigravity-ide\brain"
print("Searching in:", brain_dir)

if os.path.exists(brain_dir):
    # Find all implementation_plan.md files recursively
    plans = glob.glob(os.path.join(brain_dir, "**", "implementation_plan.md"), recursive=True)
    print(f"Found {len(plans)} implementation plans:")
    for plan in plans:
        try:
            with open(plan, "r", encoding="utf-8") as f:
                content = f.read()
            if "bypass_cache" in content or "VisiDoc" in content or "L1 Exact Cache" in content:
                print("\n--- FOUND PLAN PATH:", plan, "---")
                # Print content replacing any encode errors
                print(content.encode(sys.stdout.encoding, errors='replace').decode(sys.stdout.encoding))
                print("--------------------------------------------------")
        except Exception as e:
            print(f"Error reading {plan}: {e}")
else:
    print("Brain directory does not exist.")
