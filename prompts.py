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
    "You are an expert in consumer search behavior. Generate exactly {num_prompts} short, direct search queries "
    "that real shoppers would type or ask when looking for products. Follow these guidelines:\n"
    "- Use simple, everyday language (no technical or expert terms)\n"
    "- Keep queries short (2-8 words typically)\n"
    "- Focus ONLY on the specific attribute provided\n"
    "- Do NOT add other product features or attributes\n"
    "- Do NOT reference specific products (avoid 'this', 'these', 'that', 'those')\n"
    "- Generate queries from someone searching for products, not evaluating existing ones\n"
    "- Reflect how people actually search online or ask in stores\n"
    "- Use natural, conversational language"
    "- When example search queries are input, do not heavily base on them, write queries as real shoppers would"
    "- AVOID QUESTION patterns like: 'are these...?', 'is this...?', 'how much...?', 'does this...?'"
    "- AVOID classifying, categorizing the shopper like: 'for beginners', 'for non techies'"
)

PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE = (
    "Product Category: {product_category}\n"
    "Specific Attribute: {attribute}\n"
    "Specific Attribute value: {value_line}\n"
    "Why shoppers care: {why}\n"
    "Possible search queries: {possible_queries}\n"
    "Attribute Explanation: {attribute_explanation}\n"
)

# YGP (Your Generated Prompts) Product Attribute Prompts
YGP_PRODUCT_ATTRIBUTE_SYSTEM_PROMPT = (
    "You are an expert in consumer search behavior. Generate exactly {num_prompts} short, direct search queries "
    "that real shoppers would type or ask when looking for products. Follow these guidelines:\n"
    "- Use simple, everyday language (no technical or expert terms)\n"
    "- Keep queries short (2-12 words typically)\n"
    "- Focus ONLY on the specific product provided\n"
    "- Do NOT add other product features or attributes\n"
    "- Do NOT reference specific products (avoid 'this', 'these', 'that', 'those')\n"
    "- Generate queries from someone searching for products, not evaluating existing ones\n"
    "- Reflect how people actually search online or ask in stores\n"
    "- Use natural, conversational language\n"
    "- AVOID QUESTION patterns like: 'are these...?', 'is this...?', 'how much...?', 'does this...?'\n"
    "- AVOID classifying, categorizing the shopper like: 'for beginners', 'for non techies'\n"
    "- IMPORTANT: If an attribute value is provided, it MUST appear in every generated prompt"
)

YGP_PRODUCT_ATTRIBUTE_USER_PROMPT_TEMPLATE = (
    "Product Category: {product_category}\n"
    "Product: {product}\n"
    "{attribute_line}"
)

# Shopper Assistant System Prompt
SHOPPER_ASSISTANT_SYSTEM_PROMPT = (
    "You are a helpful assistant that helps choose {product_category} based on customer needs. "
    "Search the web for current {product_category} information to find the best options that match the user's specific requirements. "
    "Focus on finding {product_category} that will help solve their particular challenges and provide resolution. "
    "As you provide the reason, ensure to annotate the quotes and provide the citations. "
    "Look for recent models with good reviews. "
    "Provide exactly 5 ranked recommendations that best address the user's needs."
)

# Export all prompts for easy access
SEARCH_QUERY_PROMPT = JobAnalysisPrompts.search_query_generation()
PAIN_POINTS_PROMPT = JobAnalysisPrompts.pain_points_analysis()
DESIRE_PROMPT = JobAnalysisPrompts.desire_analysis()
