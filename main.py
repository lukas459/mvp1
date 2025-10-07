from dotenv import get_key, load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core import __version__ as langchain_version
from langchain_core.output_parsers import StrOutputParser
from pydantic import BaseModel, Field

from prompts import DESIRE_PROMPT, PAIN_POINTS_PROMPT, SEARCH_QUERY_PROMPT

load_dotenv()

# Configuration
NUM_SEARCH_QUERIES = 3


class PainPoints(BaseModel):
    """Structured model for job role pain points"""

    pain_point_1: str = Field(description="First major pain point or challenge")
    pain_point_2: str = Field(description="Second major pain point or challenge")
    pain_point_3: str = Field(description="Third major pain point or challenge")
    pain_point_4: str = Field(description="Fourth major pain point or challenge")
    pain_point_5: str = Field(description="Fifth major pain point or challenge")


class SearchQuery(BaseModel):
    """Individual search query"""

    query: str = Field(description="Search query to find pain points for a job role")


class SearchQueries(BaseModel):
    """List of search queries"""

    queries: list[SearchQuery] = Field(
        description="List of search queries to find pain points"
    )


class JobAnalysisResult(BaseModel):
    """Complete job role analysis result"""

    role: str = Field(description="The job role being analyzed")
    pain_points: dict[str, str] = Field(description="Dictionary of 5 pain points")
    desire: str = Field(description="Main desire to overcome the challenges")


def execute_web_searches(queries: list[str], tavily_api_key: str) -> list[str]:
    """
    Execute web searches using Tavily with summary-only results.

    Args:
        queries: List of search queries
        tavily_api_key: Tavily API key

    Returns:
        List of search result summaries
    """
    combined_results = []

    for query in queries:
        print(f"  Searching: {query}")

        try:
            search_tool = TavilySearchResults(
                max_results=3,
                include_answer=True,
                include_raw_content=False,
                search_depth="basic",
                api_wrapper_kwargs={"api_key": tavily_api_key},
            )

            search_results = search_tool.invoke(query)

            result_text = f"Query: {query}\nResults:\n"
            if search_results:
                for result in search_results:
                    if isinstance(result, dict):
                        title = result.get("title", "No title")
                        summary = result.get(
                            "content", result.get("snippet", "No summary")
                        )
                        if len(summary) > 200:
                            summary = summary[:200] + "..."
                        result_text += f"- {title}: {summary}\n"
                    elif isinstance(result, str):
                        result_text += f"- {result}\n"
                    else:
                        result_text += f"- {str(result)}\n"
            else:
                result_text += "- No results found\n"

            combined_results.append(result_text)
            print(f"    ✓ Found {len(search_results) if search_results else 0} results")

        except Exception as e:
            print(f"    Search failed: {str(e)[:100]}...")
            result_text = (
                f"Query: {query}\nResults:\n- Search unavailable for this query.\n"
            )
            combined_results.append(result_text)

    return combined_results


def convert_pain_points_to_dict(pain_points_result: PainPoints) -> dict[str, str]:
    """
    Convert PainPoints model to dictionary.

    Args:
        pain_points_result: PainPoints model instance

    Returns:
        Dictionary representation of pain points
    """
    return {
        "pain_point_1": pain_points_result.pain_point_1,
        "pain_point_2": pain_points_result.pain_point_2,
        "pain_point_3": pain_points_result.pain_point_3,
        "pain_point_4": pain_points_result.pain_point_4,
        "pain_point_5": pain_points_result.pain_point_5,
    }


def main():
    print("Hello from langchain-hello!")
    print(f"Using LangChain version: {langchain_version}")

    # Get API keys
    anthropic_api_key = get_key(".env", "ANTHROPIC_API_KEY")
    tavily_api_key = get_key(".env", "TAVILY_API_KEY")

    if not anthropic_api_key:
        print("Error: ANTHROPIC_API_KEY not found in .env file")
        return

    if not tavily_api_key:
        print("Error: TAVILY_API_KEY not found in .env file")
        return

    # Initialize job analysis
    job_role = "Software Engineer"
    print(f"\nAnalyzing job role: {job_role}")

    # Create single LLM instance
    llm = ChatAnthropic(
        model="claude-3-haiku-20240307",
        temperature=0.3,
        anthropic_api_key=anthropic_api_key,
    )

    # Step 1: Generate search queries using functional composition
    print("Generating search queries...")
    search_query_chain = SEARCH_QUERY_PROMPT | llm.with_structured_output(SearchQueries)
    queries_result = search_query_chain.invoke(
        {"role": job_role, "num_queries": NUM_SEARCH_QUERIES}
    )
    search_queries = [search_query.query for search_query in queries_result.queries]

    # Step 2: Execute web searches (pure I/O operation)
    print("Performing web searches...")
    search_results = execute_web_searches(search_queries, tavily_api_key)

    # Step 3: Analyze search results to extract pain points
    print("Analyzing search results...")
    pain_points_chain = PAIN_POINTS_PROMPT | llm.with_structured_output(PainPoints)
    combined_search_data = "\n\n".join(search_results)
    pain_points_result = pain_points_chain.invoke(
        {"role": job_role, "search_results": combined_search_data}
    )
    pain_points_dict = convert_pain_points_to_dict(pain_points_result)

    # Step 4: Determine desire based on pain points
    desire_chain = DESIRE_PROMPT | llm | StrOutputParser()
    desire = desire_chain.invoke({"role": job_role, **pain_points_dict})

    # Create final result
    result = JobAnalysisResult(
        role=job_role, pain_points=pain_points_dict, desire=desire
    )

    print("\n=== Analysis Results ===")
    print(f"Role: {result.role}")
    print("\nPain Points:")
    for i, (key, pain_point) in enumerate(result.pain_points.items(), 1):
        print(f"{i}. {pain_point}")
    print(f"\nDesire: {result.desire}")


if __name__ == "__main__":
    main()
