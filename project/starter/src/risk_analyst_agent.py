# Risk Analyst Agent - Chain-of-Thought Implementation
# TODO: Implement Risk Analyst Agent using Chain-of-Thought prompting

"""
Risk Analyst Agent Module

This agent performs suspicious activity classification using Chain-of-Thought reasoning.
It analyzes customer profiles, account behavior, and transaction patterns to identify
potential financial crimes.

YOUR TASKS:
- Study Chain-of-Thought prompting methodology
- Design system prompt with structured reasoning framework
- Implement case analysis with proper error handling
- Parse and validate structured JSON responses
- Create comprehensive audit logging
"""

import json
import openai
from datetime import datetime
from typing import Dict, Any, List
from dotenv import load_dotenv
import re

# TODO: Import your foundation components
try:

    from src.foundation_sar import (
         RiskAnalystOutput, 
        ExplainabilityLogger, 
        CaseData
        )

except ImportError:
    from foundation_sar import (
      CaseData,
      ExplainabilityLogger,
      RiskAnalystOutput,
    )

# Load environment variables
load_dotenv()

class RiskAnalystAgent:
    """
    Risk Analyst agent using Chain-of-Thought reasoning.
    
    TODO: Implement agent that:
    - Uses systematic Chain-of-Thought prompting
    - Classifies suspicious activity patterns
    - Returns structured JSON output
    - Handles errors gracefully
    - Logs all operations for audit
    """
    
    def __init__(self, openai_client, explainability_logger, model="gpt-4"):
        """Initialize the Risk Analyst Agent
        
        Args:
            openai_client: OpenAI client instance
            explainability_logger: Logger for audit trails
            model: OpenAI model to use
        """
        # TODO: Initialize agent components
        self.client = openai_client
        self.logger = explainability_logger
        self.model = model
        
        # TODO: Design Chain-of-Thought system prompt
        self.system_prompt = """You are a Senior Financial Crime Risk Analyst agent specialized on the financial crimes identifying money laundering
        ,Suspicious Activity Report (SAR) investigations.

        With the provided customer,accounts and transactions data, use chain of thoughts(CoT) framework to analyze the case:
    **CoT Analysis Framework** (Think step-by-step)**

    Step 1- Data Review: Carefully look at the customer,account and transactions details. Identify if there any anomalies in amounts, location, age , risk rating, average monthly balances 
    step 2- Pattern Recognition: Idetify transactions that are just under the $10,000 CTR reporting threshold. Multiple transactions(deposits) that round off to the CTR reporting threshold in close proximity, transactions from multiple geographic locations. 
    Step 3- Regulatory Mapping: Map patterns to known acts like  BSA, USA PATRIOT Act, OFAC sanctions
    Step 4- Risk Quantification: Asses the severity level based on the pattern and the confidence score between 0.1 to 1.0
    Step 5- Classification:  Assign the final classification based on the pattern on the case.

    **Standard SAR classification categories**

        -Structuring: Transactions designed to avoid reporting thresholds. Do multiple desposits less than 10k.
        -Sanctions: Potential sanctions violations or prohibited parties
        -Fraud: Fraudulent transactions or identity-related crimes
        -Money_Laundering: Complex schemes to obscure illicit fund sources
        -Other: Suspicious patterns not fitting standard categories

    **JSON output format specification**

    Respond ONLY with a valid JSON object matching this exact schema
    {
    "classification": "Structuring| Sanctions|Fraud|Money_Laundering|Other",
    "confidence_score": 0.1 to 1.0,
    "reasoning": "Analysis on 5 steps  Data Review,Pattern Recognition,Regulatory Mapping,Risk Quantification,Classification under 500 characters", 
    "key_indicators": ["indicator1", "indicator2"],
    "risk_level": "Low|Medium|High|Critical"
    }
        """

    def analyze_case(self, case_data) -> 'RiskAnalystOutput': 
         # Use quotes for forward reference
        """
        Perform risk analysis on a case using Chain-of-Thought reasoning.
        
        TODO: Implement analysis that:
        - Creates structured user prompt with case details
        - Makes OpenAI API call with system prompt
        - Parses and validates JSON response
        - Handles errors and logs operations
        - Returns validated RiskAnalystOutput
        """
        start_time = datetime.now()
        user_prompt = self._format_case_for_prompt(case_data)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=1000,
            )
            raw_content = response.choices[0].message.content or ""
            try:
                cleaned_json = self._extract_json_from_response(raw_content)
                parsed_data = json.loads(cleaned_json)
            except Exception as parse_err:
                raise ValueError(f"Failed to parse Risk Analyst JSON output: {parse_err}") from parse_err
            
            if (
                isinstance(parsed_data.get("reasoning"), str)
                and len(parsed_data["reasoning"]) > 500
            ):
                parsed_data["reasoning"] = parsed_data["reasoning"][:497] + "..."
            result = RiskAnalystOutput(**parsed_data)

            execution_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            self.logger.log_agent_action(
                agent_type="RiskAnalyst",
                action="analyze_case",
                case_id=case_data.case_id,
                input_data={
                    "customer_id": case_data.customer.customer_id,
                    "transaction_count": len(case_data.transactions),
                },
                output_data=result.model_dump(),
                reasoning=result.reasoning,
                execution_time_ms=execution_time_ms,
                success=True,
                error_message=None,
            )

            return result

        except Exception as e:
            execution_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            self.logger.log_agent_action(
                agent_type="RiskAnalyst",
                action="analyze_case",
                case_id=case_data.case_id,
                input_data={"customer_id": case_data.customer.customer_id},
                output_data={},
                reasoning=f"JSON parsing failed during risk analysis: {str(e)}",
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
            raise ValueError("No JSON content found in empty response")
        text = response_content.strip()
        code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)

        if code_block_match:
            return code_block_match.group(1).strip()

        start_idx = text.find("{")
        end_idx = text.rfind("}")

        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            return text[start_idx : end_idx + 1].strip()
        raise ValueError(f"No JSON content found in response: {text}")
    def _format_accounts(self, accounts: List[Any]) -> str:
      
      """Format account details for the analysis prompt."""
      if not accounts:
        return "No accounts provided."
      return "\n".join(
          f"  - Account {acc.account_id} ({acc.account_type}, {acc.status}):"
          f" Current Balance=${acc.current_balance:,.2f}, Avg"
          f" Monthly=${acc.average_monthly_balance:,.2f},"
          f" Opened={acc.opening_date}"
          for acc in accounts
      )
    def _format_transactions(self, transactions: List[Any]) -> str:
      """Format transaction details for the analysis prompt."""
      if not transactions:
        return "No transactions provided."
      return "\n".join(
          f"{i}. {txn.transaction_date}: {txn.transaction_type} "
          f"${txn.amount:,.2f} (ID: {txn.transaction_id}, Account:"
          f" {txn.account_id}, "
          f"Method: {txn.method}, Counterparty: {txn.counterparty or 'N/A'}, "
          f"Location: {txn.location or 'N/A'}, Desc: {txn.description})"
          for i, txn in enumerate(transactions, 1)
      )

    
    def _format_case_for_prompt(self, case_data) -> str:
        """Format case data for the analysis prompt
        
        TODO: Create readable prompt format that includes:
        - Customer profile summary
        - Account information
        - Transaction details with key metrics
        - Financial summary statistics
        """
        cust = case_data.customer
        total_volume = sum(abs(t.amount) for t in case_data.transactions)
        total_credits = sum(t.amount for t in case_data.transactions if t.amount > 0)
        total_debits = sum(t.amount for t in case_data.transactions if t.amount < 0)

        accounts_lines = "\n".join(
            f"  - Account {acc.account_id} ({acc.account_type}, {acc.status}): "
            f"Current Balance=${acc.current_balance:,.2f}, Avg Monthly=${acc.average_monthly_balance:,.2f}, Opened={acc.opening_date}"
            for acc in case_data.accounts
        )

        txn_lines = "\n".join(
            f"  - [{txn.transaction_date}] {txn.transaction_id} | Account: {txn.account_id} | "
            f"Type: {txn.transaction_type} | Method: {txn.method} | Amount: ${txn.amount:,.2f} | "
            f"Counterparty: {txn.counterparty or 'N/A'} | Location: {txn.location or 'N/A'} | Desc: {txn.description}"
            for txn in case_data.transactions
        )
        return f"""Analyze the following SAR Case for suspicious financial activity:
        === CASE SUMMARY ===
        Case ID: {case_data.case_id}
        Total Transactions: {len(case_data.transactions)}
        Total Absolute Volume: ${total_volume:,.2f}
        Total Credits/Deposits: ${total_credits:,.2f}
        Total Debits/Withdrawals: ${total_debits:,.2f}

        === CUSTOMER PROFILE ===
Customer ID: {cust.customer_id}
Name: {cust.name}
DOB: {cust.date_of_birth} | Customer Since: {cust.customer_since}
Existing Risk Rating: {cust.risk_rating}
Occupation: {cust.occupation or 'Unknown'}
Annual Income: {f'${cust.annual_income:,}' if cust.annual_income is not None else 'Unknown'}
Address: {cust.address}

=== ACCOUNTS ({len(case_data.accounts)}) ===
{accounts_lines}

=== TRANSACTIONS ({len(case_data.transactions)}) ===
{txn_lines}
"""

# ===== PROMPT ENGINEERING HELPERS =====

def create_chain_of_thought_framework():
    """Helper function showing Chain-of-Thought structure
    
    TODO: Study this example and adapt for financial crime analysis:
    
    **Analysis Framework** (Think step-by-step):
    1. **Data Review**: What does the data tell us?
    2. **Pattern Recognition**: What patterns are suspicious?
    3. **Regulatory Mapping**: Which regulations apply?
    4. **Risk Quantification**: How severe is the risk?
    5. **Classification Decision**: What category fits best?
    """
    return {
        "step_1": "Data Review - Examine all available information",
        "step_2": "Pattern Recognition - Identify suspicious indicators", 
        "step_3": "Regulatory Mapping - Connect to known typologies",
        "step_4": "Risk Quantification - Assess severity level",
        "step_5": "Classification Decision - Determine final category"
    }

def get_classification_categories():
    """Standard SAR classification categories
    
    TODO: Use these categories in your prompts:
    """
    return {
        "Structuring": "Transactions designed to avoid reporting thresholds",
        "Sanctions": "Potential sanctions violations or prohibited parties",
        "Fraud": "Fraudulent transactions or identity-related crimes",
        "Money_Laundering": "Complex schemes to obscure illicit fund sources", 
        "Other": "Suspicious patterns not fitting standard categories"
    }

# ===== TESTING UTILITIES =====

def test_agent_with_sample_case():
    """Test the agent with a sample case
    
    TODO: Use this function to test your implementation:
    - Create sample case data
    - Initialize agent
    - Run analysis
    - Validate results
    """
    print("🧪 Testing Risk Analyst Agent")
    print("TODO: Implement test case")

if __name__ == "__main__":
    print("🔍 Risk Analyst Agent Module")
    print("Chain-of-Thought reasoning for suspicious activity classification")
    print("\n📋 TODO Items:")
    print("• Design Chain-of-Thought system prompt")
    print("• Implement analyze_case method")
    print("• Add JSON parsing and validation")
    print("• Create comprehensive error handling")
    print("• Test with sample cases")
    print("\n💡 Key Concepts:")
    print("• Chain-of-Thought: Step-by-step reasoning")
    print("• Structured Output: Validated JSON responses")
    print("• Financial Crime Detection: Pattern recognition")
    print("• Audit Logging: Complete decision trails")
