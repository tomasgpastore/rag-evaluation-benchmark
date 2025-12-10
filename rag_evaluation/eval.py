"""
RAG Evaluation Script for Presentation
Compares three modes: LLM-only, RAG-naive, and RAG-agent
With rate limiting, retries, and per-model result saving for resumability.
"""

import os
import sys
import json
import time
import argparse
import chromadb
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from embedder import get_embedding_function

# Configuration
CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "pdf_documents"
MODEL_NAME = "gpt-5-mini"  # Using gpt-5-mini for evaluation
MAX_AGENT_ITERATIONS = 10
RESULTS_DIR = "./eval_results"

# Rate limiting configuration
RETRY_ATTEMPTS = 5
INITIAL_RETRY_DELAY = 2.0  # seconds
REQUEST_DELAY = 0.5  # delay between requests to avoid rate limits


class RateLimitedOpenAI:
    """OpenAI client wrapper with rate limiting and retries."""

    def __init__(self, api_key: str):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key)
        self.last_request_time = 0

    def chat_completion(self, **kwargs) -> Tuple[Any, Any]:
        """Make a chat completion request with rate limiting and retries."""
        # Enforce minimum delay between requests
        elapsed = time.time() - self.last_request_time
        if elapsed < REQUEST_DELAY:
            time.sleep(REQUEST_DELAY - elapsed)

        last_error = None
        for attempt in range(RETRY_ATTEMPTS):
            try:
                self.last_request_time = time.time()
                response = self.client.chat.completions.create(**kwargs)
                return response, None
            except Exception as e:
                last_error = e
                error_str = str(e)

                # Check if it's a rate limit error
                if "rate_limit" in error_str.lower() or "429" in error_str:
                    # Extract wait time if provided, otherwise use exponential backoff
                    delay = INITIAL_RETRY_DELAY * (2 ** attempt)

                    # Try to extract suggested wait time from error
                    if "Please try again in" in error_str:
                        try:
                            import re
                            match = re.search(r"try again in ([\d.]+)s", error_str)
                            if match:
                                delay = float(match.group(1)) + 0.5  # Add buffer
                        except:
                            pass

                    print(f"    Rate limited. Waiting {delay:.1f}s (attempt {attempt + 1}/{RETRY_ATTEMPTS})")
                    time.sleep(delay)
                else:
                    # For non-rate-limit errors, still retry but with shorter delay
                    print(f"    Error: {error_str[:100]}. Retrying in {INITIAL_RETRY_DELAY}s...")
                    time.sleep(INITIAL_RETRY_DELAY)

        return None, last_error


class Evaluator:
    def __init__(self, questions_path: str, chroma_path: str = CHROMA_PATH):
        # Load API key from environment variable
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required. Set it with: export OPENAI_API_KEY='your-key'")

        self.client = RateLimitedOpenAI(api_key)
        self.chroma_client = chromadb.PersistentClient(path=chroma_path)
        self.embedding_fn = get_embedding_function()
        self.collection = self.chroma_client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=self.embedding_fn
        )

        with open(questions_path, 'r') as f:
            self.questions = json.load(f)

        # Create results directory
        Path(RESULTS_DIR).mkdir(exist_ok=True)

    def retrieve(self, query: str, n_results: int = 20) -> List[str]:
        """Retrieve relevant document chunks."""
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        return results['documents'][0] if results['documents'] else []

    def format_question(self, q: Dict) -> str:
        """Format a question with options for the LLM."""
        options_str = "\n".join([f"{i}. {opt}" for i, opt in enumerate(q['options'])])
        multi_note = " (MULTI-SELECT: Select ALL correct answers)" if q['multi_select'] else " (SINGLE-SELECT: Select exactly ONE answer)"
        return f"Question{multi_note}:\n{q['question']}\n\nOptions:\n{options_str}"

    def get_system_prompt(self, with_context: bool = False) -> str:
        """Get the system prompt for structured JSON output."""
        base = """You are an expert assistant answering multiple-choice questions about cryptography and computer security.

IMPORTANT RESPONSE FORMAT:
- You MUST respond with valid JSON only
- For SINGLE-SELECT questions: respond with {"answer": X} where X is the index (0-based) of the correct option
- For MULTI-SELECT questions: respond with {"answer": [X, Y, ...]} where X, Y are indices of ALL correct options

Examples:
- Single select: {"answer": 2}
- Multi select: {"answer": [0, 2, 4]}

Do NOT include any explanation or text outside the JSON object."""

        if with_context:
            base += "\n\nUse the provided context to answer the question. Base your answer on the context information."
        else:
            base += "\n\nAnswer based on your knowledge of cryptography and computer security."

        return base

    def get_agent_system_prompt(self) -> str:
        """Get the system prompt for the agent mode."""
        return f"""You are an intelligent research agent answering multiple-choice questions about cryptography and security.
You have access to a SEARCH TOOL to find relevant information from course lecture materials and papers.

SEARCH STRATEGY:
- You can search up to {MAX_AGENT_ITERATIONS} times before answering
- Use DIFFERENT search queries each time to explore various angles
- Start with specific terms from the question, then try related concepts
- If first search doesn't give enough info, try synonyms, related terms, or broader/narrower queries
- Search for key technical terms, algorithm names, protocol names, or concepts mentioned in the options

WORKFLOW:
1. Analyze the question and identify key terms to search
2. Search: output {{"search": "your query"}} to find relevant information
3. Review results - if not confident, search again with a DIFFERENT query
4. Repeat until you have enough information or reach the search limit
5. When confident, provide your final answer

SEARCH TIPS:
- For "what is X" questions: search for "X definition" or "X properties"
- For comparison questions: search for each option separately
- For "which is NOT" questions: search to verify each option
- Try extracting exact technical terms from the question/options

RESPONSE FORMAT (JSON only):
- To search: {{"search": "your search query"}}
- Final answer (single-select): {{"answer": X}} where X is the 0-based index
- Final answer (multi-select): {{"answer": [X, Y, ...]}} list of all correct indices

Examples:
- {{"search": "Schnorr signature step 2 commitment"}}
- {{"search": "RSA vs ECC key size comparison"}}
- {{"answer": 2}}
- {{"answer": [0, 2, 4]}}

IMPORTANT: Respond with valid JSON only. No text outside the JSON object."""

    def parse_response(self, content: str, multi_select: bool) -> List[int]:
        """Parse LLM response to extract answer indices."""
        try:
            data = json.loads(content)

            # Handle different response formats
            if "answer" in data:
                ans = data["answer"]
                if isinstance(ans, list):
                    return [int(x) for x in ans]
                elif isinstance(ans, int):
                    return [ans]
                elif isinstance(ans, str) and ans.isdigit():
                    return [int(ans)]

            # Legacy format support
            if "correct_indices" in data:
                return [int(x) for x in data["correct_indices"]]

            # Try to find any list of integers
            for key, value in data.items():
                if isinstance(value, list) and all(isinstance(x, int) for x in value):
                    return value
                if isinstance(value, int):
                    return [value]

        except json.JSONDecodeError:
            # Try to extract numbers from the response
            import re
            numbers = re.findall(r'\b(\d+)\b', content)
            if numbers:
                return [int(numbers[0])]

        return []

    def run_llm_only(self, q: Dict) -> Dict:
        """Run LLM-only mode (no RAG)."""
        messages = [
            {"role": "system", "content": self.get_system_prompt(with_context=False)},
            {"role": "user", "content": self.format_question(q)}
        ]

        start_time = time.time()
        response, error = self.client.chat_completion(
            model=MODEL_NAME,
            messages=messages,
            response_format={"type": "json_object"}
        )
        end_time = time.time()

        if error:
            print(f"    ERROR: {error}")
            return {
                "predicted": [],
                "time": end_time - start_time,
                "tokens": 0,
                "error": str(error)
            }

        content = response.choices[0].message.content
        predicted = self.parse_response(content, q['multi_select'])

        return {
            "predicted": predicted,
            "time": end_time - start_time,
            "tokens": response.usage.total_tokens,
            "raw_response": content
        }

    def run_rag_naive(self, q: Dict) -> Dict:
        """Run RAG-naive mode (retrieve using question as query)."""
        # Retrieve context using question as query
        context_chunks = self.retrieve(q['question'], n_results=10)
        context_str = "\n\n---\n\n".join(context_chunks)

        messages = [
            {"role": "system", "content": self.get_system_prompt(with_context=True)},
            {"role": "user", "content": f"Context:\n{context_str}\n\n{self.format_question(q)}"}
        ]

        start_time = time.time()
        response, error = self.client.chat_completion(
            model=MODEL_NAME,
            messages=messages,
            response_format={"type": "json_object"}
        )
        end_time = time.time()

        if error:
            print(f"    ERROR: {error}")
            return {
                "predicted": [],
                "time": end_time - start_time,
                "tokens": 0,
                "error": str(error)
            }

        content = response.choices[0].message.content
        predicted = self.parse_response(content, q['multi_select'])

        return {
            "predicted": predicted,
            "time": end_time - start_time,
            "tokens": response.usage.total_tokens,
            "raw_response": content
        }

    def run_rag_agent(self, q: Dict) -> Dict:
        """Run RAG-agent mode (agent can search multiple times)."""
        messages = [
            {"role": "system", "content": self.get_agent_system_prompt()},
            {"role": "user", "content": self.format_question(q)}
        ]

        start_time = time.time()
        total_tokens = 0
        iterations = 0
        search_queries = []

        for iteration in range(MAX_AGENT_ITERATIONS):
            iterations += 1

            response, error = self.client.chat_completion(
                model=MODEL_NAME,
                messages=messages,
                response_format={"type": "json_object"}
            )

            if error:
                print(f"    ERROR at iteration {iteration}: {error}")
                break

            content = response.choices[0].message.content
            total_tokens += response.usage.total_tokens

            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                # If we can't parse, treat as final answer attempt
                break

            # Check if this is a final answer
            if "answer" in data:
                end_time = time.time()
                predicted = self.parse_response(content, q['multi_select'])
                return {
                    "predicted": predicted,
                    "time": end_time - start_time,
                    "tokens": total_tokens,
                    "iterations": iterations,
                    "search_queries": search_queries,
                    "raw_response": content
                }

            # Check if this is a search request
            if "search" in data:
                query = data["search"]
                search_queries.append(query)

                # Perform search
                results = self.retrieve(query, n_results=10)
                context_str = "\n\n---\n\n".join(results)

                # Add to conversation
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": f"Search results for '{query}':\n\n{context_str}\n\nNow provide your answer or search again."
                })
            else:
                # Unknown response format, break
                break

        # Force final answer if we ran out of iterations
        end_time = time.time()

        # Try one more time to get a direct answer
        messages.append({
            "role": "user",
            "content": "You must now provide your final answer. Respond with JSON: {\"answer\": X} for single-select or {\"answer\": [X, Y]} for multi-select."
        })

        response, error = self.client.chat_completion(
            model=MODEL_NAME,
            messages=messages,
            response_format={"type": "json_object"}
        )

        if response:
            content = response.choices[0].message.content
            total_tokens += response.usage.total_tokens
            predicted = self.parse_response(content, q['multi_select'])
        else:
            predicted = []

        return {
            "predicted": predicted,
            "time": time.time() - start_time,
            "tokens": total_tokens,
            "iterations": iterations,
            "search_queries": search_queries,
            "raw_response": content if response else "ERROR"
        }

    def calculate_score(self, predicted: List[int], actual: List[int], multi_select: bool) -> Tuple[float, float]:
        """
        Calculate score for a question.
        Returns (score, max_score)

        For single-select: 1 point if correct, 0 otherwise
        For multi-select: 1 point per correct option selected (no penalty for wrong selections)
        """
        predicted_set = set(predicted)
        actual_set = set(actual)

        if not multi_select:
            # Single select: exact match required
            if predicted_set == actual_set:
                return 1.0, 1.0
            return 0.0, 1.0
        else:
            # Multi-select: count correct selections
            correct = len(predicted_set.intersection(actual_set))
            max_score = len(actual_set)
            return float(correct), float(max_score)

    def load_existing_results(self, mode: str) -> Optional[Dict]:
        """Load existing results for a mode if available."""
        result_file = Path(RESULTS_DIR) / f"{mode}_results.json"
        if result_file.exists():
            with open(result_file, 'r') as f:
                return json.load(f)
        return None

    def save_results(self, mode: str, results: Dict):
        """Save results for a mode."""
        result_file = Path(RESULTS_DIR) / f"{mode}_results.json"
        with open(result_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"  Results saved to {result_file}")

    def evaluate(self, mode: str, force: bool = False) -> Dict:
        """Run evaluation for a specific mode."""
        print(f"\n{'='*60}")
        print(f"Starting evaluation: {mode.upper()}")
        print(f"{'='*60}")

        # Check for existing results
        if not force:
            existing = self.load_existing_results(mode)
            if existing and existing.get("completed", False):
                print(f"  Found completed results for {mode}. Use --force to re-run.")
                return existing

        results = {
            "mode": mode,
            "model": MODEL_NAME,
            "started_at": datetime.now().isoformat(),
            "completed": False,
            "questions": []
        }

        total_score = 0.0
        total_max_score = 0.0
        total_time = 0.0
        total_tokens = 0

        for i, q in enumerate(self.questions):
            print(f"\n  [{i+1}/{len(self.questions)}] {q['id']}: {q['question'][:50]}...")

            # Run the appropriate method
            if mode == "llm":
                res = self.run_llm_only(q)
            elif mode == "rag":
                res = self.run_rag_naive(q)
            elif mode == "agent":
                res = self.run_rag_agent(q)
            else:
                raise ValueError(f"Unknown mode: {mode}")

            # Calculate score
            score, max_score = self.calculate_score(
                res['predicted'],
                q['correct_indices'],
                q['multi_select']
            )

            total_score += score
            total_max_score += max_score
            total_time += res['time']
            total_tokens += res.get('tokens', 0)

            # Record result
            question_result = {
                "id": q['id'],
                "question": q['question'],
                "multi_select": q['multi_select'],
                "predicted": res['predicted'],
                "actual": q['correct_indices'],
                "score": score,
                "max_score": max_score,
                "time": res['time'],
                "tokens": res.get('tokens', 0),
                "correct": score == max_score
            }

            if mode == "agent":
                question_result["iterations"] = res.get('iterations', 1)
                question_result["search_queries"] = res.get('search_queries', [])

            results["questions"].append(question_result)

            # Print progress
            status = "CORRECT" if score == max_score else f"WRONG (got {res['predicted']}, expected {q['correct_indices']})"
            print(f"    {status} | Score: {score}/{max_score} | Time: {res['time']:.2f}s | Tokens: {res.get('tokens', 0)}")

            # Save intermediate results after each question
            results["current_progress"] = {
                "questions_completed": i + 1,
                "total_questions": len(self.questions),
                "running_accuracy": total_score / total_max_score if total_max_score > 0 else 0
            }
            self.save_results(mode, results)

        # Final metrics
        accuracy = total_score / total_max_score if total_max_score > 0 else 0
        avg_time = total_time / len(self.questions)

        results["completed"] = True
        results["completed_at"] = datetime.now().isoformat()
        results["metrics"] = {
            "total_score": total_score,
            "total_max_score": total_max_score,
            "accuracy": accuracy,
            "avg_time_per_question": avg_time,
            "total_time": total_time,
            "total_tokens": total_tokens,
            "questions_count": len(self.questions)
        }

        self.save_results(mode, results)

        print(f"\n{'='*60}")
        print(f"Results for {mode.upper()}:")
        print(f"  Accuracy: {accuracy:.2%} ({total_score}/{total_max_score})")
        print(f"  Avg Time: {avg_time:.2f}s per question")
        print(f"  Total Tokens: {total_tokens}")
        print(f"{'='*60}")

        return results


def generate_report(results: Dict[str, Dict]):
    """Generate a comparative report of all modes."""
    print("\n" + "="*80)
    print("FINAL BENCHMARK REPORT")
    print("="*80)

    print(f"\n{'Mode':<10} {'Accuracy':<12} {'Avg Time':<12} {'Total Tokens':<15}")
    print("-"*50)

    for mode, data in results.items():
        if data.get("completed"):
            metrics = data["metrics"]
            print(f"{mode:<10} {metrics['accuracy']:.2%}        {metrics['avg_time_per_question']:.2f}s        {metrics['total_tokens']}")

    print("\n" + "="*80)

    # Save combined report
    report_file = Path(RESULTS_DIR) / "final_report.json"
    with open(report_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Full report saved to: {report_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RAG Evaluation Benchmark")
    parser.add_argument(
        "mode",
        choices=["llm", "rag", "agent", "all"],
        help="Evaluation mode to run"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Force re-run even if results exist"
    )
    parser.add_argument(
        "--questions",
        default="questions.json",
        help="Path to questions JSON file"
    )
    args = parser.parse_args()

    print(f"RAG Evaluation Benchmark")
    print(f"Model: {MODEL_NAME}")
    print(f"Questions: {args.questions}")
    print(f"Results directory: {RESULTS_DIR}")

    evaluator = Evaluator(args.questions)

    modes = [args.mode] if args.mode != "all" else ["llm", "rag", "agent"]

    final_results = {}

    for m in modes:
        try:
            final_results[m] = evaluator.evaluate(m, force=args.force)
        except Exception as e:
            print(f"\nERROR running {m}: {e}")
            import traceback
            traceback.print_exc()
            final_results[m] = {"completed": False, "error": str(e)}

    generate_report(final_results)
