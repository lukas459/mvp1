"""
LangChain Prompts Library
Centralized collection of all prompts used in the job role analysis application.
"""

from langchain_core.prompts import ChatPromptTemplate


class JobAnalysisPrompts:
    """Collection of prompts for job role analysis tasks."""

    @staticmethod
    def search_query_generation():
        """Prompt for generating diverse search queries about job role pain points."""
        return ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are a research expert. Create {num_queries} diverse search queries to
find pain points, challenges, and problems faced by people in a specific job role.
        
        Make queries varied to cover different aspects:
        - Daily challenges and frustrations
        - Industry-specific problems  
        - Career progression issues
        - Work-life balance concerns
        - Technology and tools problems
        - Management and communication issues
        - Skill development challenges
        - Workplace culture problems
        - Burnout and stress factors
        - Market and economic pressures
        
        Each query should be specific and likely to return relevant results
about real problems this role faces.""",
                ),
                (
                    "human",
                    """Job Role: {role}

Generate {num_queries} specific search queries to find pain points for this role.""",
                ),
            ]
        )

    @staticmethod
    def pain_points_analysis():
        """Prompt for analyzing search results to extract pain points."""
        return ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert workplace analyst. Based on web search
results about a job role, identify exactly 5 distinct pain points or challenges.
        
        Analyze the search results to find real-world, evidence-based pain points.
Be specific and realistic, ensuring each pain point:
        - Is different and addresses various aspects
(technical, interpersonal, organizational, etc.)
        - Is supported by the research data provided
        - Reflects current industry challenges
        - Is clearly described in 1-2 sentences
        
        Focus on the most common and significant pain points mentioned
across multiple sources.""",
                ),
                (
                    "human",
                    """Job Role: {role}

Web Search Results:
{search_results}

Based on this research data, identify exactly 5 major pain points
this role experiences.""",
                ),
            ]
        )

    @staticmethod
    def desire_analysis():
        """Prompt for determining desires based on pain points."""
        return ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert in human motivation. Given a job role and
research-backed pain points, identify what they most desire to overcome
these challenges.""",
                ),
                (
                    "human",
                    """Job Role: {role}

Research-Backed Pain Points:
1. {pain_point_1}
2. {pain_point_2}
3. {pain_point_3}
4. {pain_point_4}
5. {pain_point_5}

Based on this role and these evidence-based pain points, what do they most desire?
Respond with 2-3 sentences.""",
                ),
            ]
        )


# Consumer Product Attribute Prompts
PRODUCT_ATTRIBUTE_SYSTEM_PROMPT = (
    "You are an expert in consumer behavior and LLM prompt engineering. Your task is to create "
    "prompts that represent how real consumers would naturally ask about product attributes. "
    "These prompts should use consumer-friendly, everyday language that shoppers and buyers "
    "would actually use when searching or inquiring about products - not technical or expert terminology. "
    "Focus on the practical benefits and real-world concerns that matter to everyday users. "
    "Generate exactly {num_prompts} prompts per attribute that capture different ways consumers "
    "might express interest in or ask questions about that specific product attribute."
)

PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE = (
    "Product Attribute: {attribute}\n"
    "Why this matters to consumers: {reasoning}\n\n"
    "Generate consumer-friendly prompts that represent how real shoppers would ask about this attribute. "
    "Use natural, everyday language that regular people use when shopping, not expert or technical terms."
)


# Export all prompts for easy access
SEARCH_QUERY_PROMPT = JobAnalysisPrompts.search_query_generation()
PAIN_POINTS_PROMPT = JobAnalysisPrompts.pain_points_analysis()
DESIRE_PROMPT = JobAnalysisPrompts.desire_analysis()
