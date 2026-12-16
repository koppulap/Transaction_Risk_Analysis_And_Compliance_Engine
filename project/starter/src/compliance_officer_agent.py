# Compliance Officer Agent - ReACT Implementation  
# TODO: Implement Compliance Officer Agent using ReACT prompting

"""
Compliance Officer Agent Module

This agent generates regulatory-compliant SAR narratives using ReACT prompting.
It takes risk analysis results and creates structured documentation for 
FinCEN submission.

YOUR TASKS:
- Study ReACT (Reasoning + Action) prompting methodology
- Design system prompt with Reasoning/Action framework
- Implement narrative generation with word limits
- Validate regulatory compliance requirements
- Create proper audit logging and error handling
"""

import json
import openai
from datetime import datetime
from typing import Dict, Any, List
from dotenv import load_dotenv
import re

# TODO: Import your foundation components
try:
    from src.foundation_sar import(
        ComplianceOfficerOutput,
        ExplainabilityLogger, 
        CaseData,
        RiskAnalystOutput
    )
except ImportError:
    from foundation_sar import(
            ComplianceOfficerOutput,
            ExplainabilityLogger, 
            CaseData,
            RiskAnalystOutput
        )

# Load environment variables
load_dotenv()

class ComplianceOfficerAgent:
    """
    Compliance Officer agent using ReACT prompting framework.
    
    TODO: Implement agent that:
    - Uses Reasoning + Action structured prompting
    - Generates regulatory-compliant SAR narratives
    - Enforces word limits and terminology
    - Includes regulatory citations
    - Validates narrative completeness
    """
    
    def __init__(self, openai_client, explainability_logger, model="gpt-4"):
        """Initialize the Compliance Officer Agent
        
        Args:
            openai_client: OpenAI client instance
            explainability_logger: Logger for audit trails
            model: OpenAI model to use
        """
        # TODO: Initialize agent components
        self.client = openai_client
        self.logger = explainability_logger
        self.model = model
        
        # TODO: Design ReACT system prompt
        self.system_prompt = """You are a Senior Compliance Officer specializing in BSA/AML responsible for drafting regulatory-compliant Suspicious Activity Report (SAR) narratives for FinCEN submission under the Bank Secrecy Act (BSA)
        
        Use the ReACT (Reasoning + Action) framework to construct your response for regulatory-compliant SAR narratives:
        
            **REASONING Phase:**
    1. Review the risk analyst's findings on classification,confidence_score, reasoning, key_indicators, risk_level
    2. Assess regulatory narrative under BSA/AML rules.
    3. Identify key compliance elements required as SAR narrative must explicitly answer these six questions WHO,WHAT,WHEN,WHERE,WHY and HOW.
    4. Consider narrative structure to have Executive Summary,Chronological Flow & Red Flags and Conclusion.
    
         **ACTION Phase:**
    1. Draft concise narrative (≤120 words) 
    2. Include specific details and amounts,accounts,names,date of birth,transaction locations, and channels.
    3. Reference suspicious activity pattern as identified by the risk analyst
    4. Ensure regulatory language by stating facts without speculating 
    
    Respond ONLY with a valid JSON object matching this exact schema (no markdown, no extra commentary):
{
    "narrative": "Concise regulatory-compliant SAR narrative (<=120 words)",
    "narrative_reasoning": "Summary of ReACT Reasoning and Action steps (<=500 characters)",
    "regulatory_citations": ["31 CFR 1020.320 (BSA)", "12 CFR 21.11 (SAR Filing)", "FinCEN SAR Instructions"],
    "completeness_check": true or false
}
        """

    def generate_compliance_narrative(self, case_data, risk_analysis) -> 'ComplianceOfficerOutput':
        """
        Generate regulatory-compliant SAR narrative using ReACT framework.
        
        TODO: Implement narrative generation that:
        - Creates ReACT-structured user prompt
        - Includes risk analysis findings
        - Makes OpenAI API call with constraints
        - Validates narrative word count
        - Parses and validates JSON response
        - Logs operations for audit
        """
        start_time = datetime.now()

        cust = case_data.customer
        total_amount = sum(abs(t.amount) for t in case_data.transactions)
        dates = sorted(t.transaction_date for t in case_data.transactions)
        date_range = f"{dates[0]} to {dates[-1]}" if dates else "N/A"
        account_ids = ", ".join(acc.account_id for acc in case_data.accounts) or "N/A"
        txn_summary = "\n".join(
            f"  - {t.transaction_date}: {t.transaction_type} ${t.amount:,.2f} "
            f"(Account: {t.account_id}, Method: {t.method}, "
            f"Location: {t.location or 'N/A'})"
        for t in case_data.transactions
        )
        risk_section = self._format_risk_analysis_for_prompt(risk_analysis)

        user_prompt = f"""Draft a regulatory-compliant SAR narrative using the ReACT framework based on the following case and risk analysis:

=== CASE & SUBJECT DETAILS ===
Case ID: {case_data.case_id}
Subject Name: {cust.name} (Customer ID: {cust.customer_id})
DOB: {cust.date_of_birth} | SSN Last 4: {cust.ssn_last_4}
Address: {cust.address}
Occupation: {cust.occupation or 'Unknown'} | Annual Income: {f'${cust.annual_income:,}' if cust.annual_income is not None else 'Unknown'}
Account(s): {account_ids}
Activity Date Range: {date_range}
Total Transaction Volume: ${total_amount:,.2f} ({len(case_data.transactions)} transactions)

=== TRANSACTION DETAILS ===
{txn_summary}

=== RISK ANALYST FINDINGS ===
{risk_section}

Follow the REASONING and ACTION phases and return ONLY valid JSON with a narrative <= 120 words.
"""

        try:
            response = self.client.chat.completions.create(
            model=self.model,
            messages=[
              {"role": "system", "content": self.system_prompt},
              {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
             max_tokens=800,
            )

            raw_content = response.choices[0].message.content or ""
            try:
                cleaned_json = self._extract_json_from_response(raw_content)
                parsed_data = json.loads(cleaned_json)
            except Exception as parse_err:
                raise ValueError(f"Failed to parse Compliance Officer JSON output: {parse_err}") from parse_err
            
            narrative = parsed_data.get("narrative", "").strip()
            words = narrative.split()
            if len(words) > 120:
                raise ValueError(f"Generated narrative exceeds 120 word limit ({len(words)} words)")
            if len(narrative) > 1000:
                narrative = narrative[:997] + "..."
            parsed_data["narrative"] = narrative

            reasoning = parsed_data.get("narrative_reasoning", "").strip()
            if len(reasoning) > 500:
                reasoning = reasoning[:497] + "..."
            parsed_data["narrative_reasoning"] = reasoning

      # Run compliance validation and ensure default citations if empty
            compliance_check = self._validate_narrative_compliance(narrative)
            if not parsed_data.get("regulatory_citations"):
                parsed_data["regulatory_citations"] = [
                "31 CFR 1020.320 (BSA)",
                "12 CFR 21.11 (SAR Filing)",
                "FinCEN SAR Instructions",
            ]
            parsed_data["completeness_check"] = bool(
            parsed_data.get("completeness_check", True)
            and compliance_check["is_valid"]
        )
            result = ComplianceOfficerOutput(**parsed_data)
            execution_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            self.logger.log_agent_action(
            agent_type="ComplianceOfficer",
            action="generate_narrative",
            case_id=case_data.case_id,
            input_data={
              "customer_id": case_data.customer.customer_id,
              "classification": risk_analysis.classification,
              "risk_level": risk_analysis.risk_level,
            },
            output_data=result.model_dump(),
            reasoning=result.narrative_reasoning,
            execution_time_ms=execution_time_ms,
            success=True,
            error_message=None,
            )
            return result
        except Exception as e:
            execution_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            self.logger.log_agent_action(
            agent_type="ComplianceOfficer",
            action="generate_narrative",
            case_id=case_data.case_id,
            input_data={"customer_id": case_data.customer.customer_id},
            output_data={},
            reasoning=f"JSON parsing failed during compliance narrative generation: {str(e)}",
            execution_time_ms=execution_time_ms,
            success=False,
            error_message=str(e),
        )
            raise

    def _extract_json_from_response(self, response_content: str) -> str:
        """Extract JSON content from LLM response
        
        TODO: Implement JSON extraction that handles:
        - JSON in code blocks (```json)
        - JSON in plain text
        - Malformed responses
        - Empty responses
        """
        if not response_content or not response_content.strip():
            raise ValueError("No JSON content found in empty LLM response")

        text = response_content.strip()

        code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block_match:
            return code_block_match.group(1).strip()

        start_idx = text.find("{")
        end_idx = text.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            return text[start_idx : end_idx + 1].strip()

        raise ValueError(f"No JSON content found in response: {text}")

    def _format_risk_analysis_for_prompt(self, risk_analysis) -> str:
        """Format risk analysis results for compliance prompt
        
        TODO: Create structured format that includes:
        - Classification and confidence
        - Key suspicious indicators
        - Risk level assessment
        - Analyst reasoning
        """
        indicators = ("\n".join(f"  - {ind}" for ind in risk_analysis.key_indicators)or "  - None specified")
        return (
        f"Classification: {risk_analysis.classification}\n"
        f"Risk Level: {risk_analysis.risk_level}\n"
        f"Confidence Score: {risk_analysis.confidence_score:.2f}\n"
        f"Key Indicators:\n{indicators}\n"
        f"Analyst Reasoning: {risk_analysis.reasoning}"
        )

    def _format_transactions_for_compliance(self, transactions: List[Any]) -> str:
        if not transactions:
            return "No transactions provided."
        return "\n".join(
            f"{i}. {t.transaction_date}: ${t.amount:,.2f} {t.transaction_type} "
            f"via {t.method} (Account: {t.account_id})"
            f"{f' at {t.location}' if t.location else ''}"
            for i, t in enumerate(transactions, 1)
                
            )


    def _validate_narrative_compliance(self, narrative: str) -> Dict[str, Any]:
        """Validate narrative meets regulatory requirements
        
        TODO: Implement validation that checks:
        - Word count (≤120 words)
        - Required elements present
        - Appropriate terminology
        - Regulatory completeness
        """
        if not narrative or not narrative.strip():
            return {
            "is_valid": False,
            "word_count": 0,
            "within_word_limit": False,
            "has_monetary_details": False,
            "has_regulatory_context": False,
            }

        word_count = len(narrative.split())
        within_word_limit = word_count <= 120
        has_monetary_details = bool(re.search(r"\$\d+", narrative))
        lower_text = narrative.lower()
        regulatory_terms = [
            "suspicious",
            "threshold",
            "bank secrecy act",
            "bsa",
            "fincen",
            "structuring",
            "laundering",
            "sanctions",
            "fraud",
            "reporting",
            "financial institution",
        ]
        has_regulatory_context = any(
            term in lower_text for term in regulatory_terms
        )

        return {
        "is_valid": within_word_limit and word_count > 10,
        "word_count": word_count,
        "within_word_limit": within_word_limit,
        "has_monetary_details": has_monetary_details,
        "has_regulatory_context": has_regulatory_context,
        }

# ===== REACT PROMPTING HELPERS =====

def create_react_framework():
    """Helper function showing ReACT structure
    
    TODO: Study this example and adapt for compliance narratives:
    
    **REASONING Phase:**
    1. Review the risk analyst's findings
    2. Assess regulatory narrative requirements
    3. Identify key compliance elements
    4. Consider narrative structure
    
    **ACTION Phase:**
    1. Draft concise narrative (≤120 words)
    2. Include specific details and amounts
    3. Reference suspicious activity pattern
    4. Ensure regulatory language
    """
    return {
        "reasoning_phase": [
            "Review risk analysis findings",
            "Assess regulatory requirements", 
            "Identify compliance elements",
            "Plan narrative structure"
        ],
        "action_phase": [
            "Draft concise narrative",
            "Include specific details",
            "Reference activity patterns",
            "Use regulatory language"
        ]
    }

def get_regulatory_requirements():
    """Key regulatory requirements for SAR narratives
    
    TODO: Use these requirements in your prompts:
    """
    return {
        "word_limit": 120,
        "required_elements": [
            "Customer identification",
            "Suspicious activity description", 
            "Transaction amounts and dates",
            "Why activity is suspicious"
        ],
        "terminology": [
            "Suspicious activity",
            "Regulatory threshold",
            "Financial institution",
            "Money laundering",
            "Bank Secrecy Act"
        ],
        "citations": [
            "31 CFR 1020.320 (BSA)",
            "12 CFR 21.11 (SAR Filing)",
            "FinCEN SAR Instructions"
        ]
    }

# ===== TESTING UTILITIES =====

def test_narrative_generation():
    """Test the agent with sample risk analysis
    
    TODO: Use this function to test your implementation:
    - Create sample risk analysis results
    - Initialize compliance agent
    - Generate narrative
    - Validate compliance requirements
    """
    print("🧪 Testing Compliance Officer Agent")
    print("TODO: Implement test case")

def validate_word_count(text: str, max_words: int = 120) -> bool:
    """Helper to validate word count
    
    TODO: Use this utility in your validation:
    """
    word_count = len(text.split())
    return word_count <= max_words

if __name__ == "__main__":
    print("✅ Compliance Officer Agent Module")
    print("ReACT prompting for regulatory narrative generation")
    print("\n📋 TODO Items:")
    print("• Design ReACT system prompt")
    print("• Implement generate_compliance_narrative method")
    print("• Add narrative validation (word count, terminology)")
    print("• Create regulatory citation system")
    print("• Test with sample risk analysis results")
    print("\n💡 Key Concepts:")
    print("• ReACT: Reasoning + Action structured prompting")
    print("• Regulatory Compliance: BSA/AML requirements")
    print("• Narrative Constraints: Word limits and terminology")
    print("• Audit Logging: Complete decision documentation")
