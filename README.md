# AI-Powered Client Intake POC: Trustworthy Compliance Automation

## Overview

This proof of concept demonstrates a **trustworthy AI pipeline** for financial services client onboarding, built for Crestview Capital Group. The system processes client applications through a regulatory-grounded risk assessment framework and automatically populates two monday.com boards with structured, audit-defensible compliance decisions.

**Core Principle**: The AI is a triage system, not an autonomous decision-maker. Cases with low confidence (<0.7) automatically route to human review (HITL gate), ensuring that complex or ambiguous applications receive analyst judgment.

### What Makes This Pipeline Trustworthy

1. **Regulatory Framework Grounding**
   - Risk assessments cite specific frameworks: FATF Recommendations, FinCEN BOI Rule (31 CFR 1010.380), FinCEN CDD (31 CFR 1010.230), BSA/AML, SAR consideration (31 CFR 1023.320)
   - **FinCEN BOI Rule (effective Jan 2024)**: Expanded beneficial ownership analysis to include "substantial control" (senior officers, trustees, advisors with decision authority) beyond traditional 25% ownership threshold
   - Every determination is traceable to a regulatory requirement or red flag indicator

2. **Confidence Scoring & HITL Gate**
   - Model self-reports confidence (0.0-1.0) on every classification
   - Confidence <0.7 → routes to human review automatically
   - Borderline cases get analyst judgment, not automated processing
   - Confidence thresholds are tunable based on analyst override patterns

3. **Schema Validation (Pydantic)**
   - Hard contracts at every pipeline boundary
   - Schema violations route to HITL, don't propagate downstream
   - Prevents malformed output from entering compliance workflows

4. **Test-Driven Prompt Development**
   - Iterated against 4 hardest cases from 15-application set
   - Tests pattern recognition (layering/placement), SAR escalation, PEP calibration, complexity vs risk distinction
   - Documented prompt iterations and failure analysis

5. **Documented Limitations & Failure Modes**
   - Explicit documentation of what breaks and why
   - Inter-run variance analysis
   - Self-reported confidence is not calibrated probability

6. **Full monday.com Integration**
   - Two-board architecture: Client Intake & Operations + Compliance Review Queue
   - Bi-directional linking with connect columns and mirror columns for live status sync
   - Operations board for intake, ownership, and onboarding progress
   - Compliance Queue board for AI confidence, compliance flags, review status, and audit files
   - Validation failures route to a dedicated `⚠️ Validation Failed` group
   - Infrastructure-as-code board provisioning

### Key Features

- **Regulatory-Grounded Risk Assessment**: Cites FATF, FinCEN CDD, BSA/AML frameworks
- **Confidence Scoring**: 0.0-1.0 score with <0.7 HITL gate
- **Schema Validation**: Pydantic models enforce output contracts
- **Explainable Reasoning**: 8-point regulatory analysis suitable for audits
- **monday.com Integration**: Two-board architecture with mirror columns, connect columns, and file versioning
- **Test Documentation**: 4 hard test cases with prompt iteration history
- **Limitations Documentation**: Explicit failure modes and variance analysis

## What This POC Demonstrates

1. **Trustworthy Risk Assessment**: Each client application receives:
   - Risk tier (High/Medium/Low) with regulatory framework citations
   - Confidence score (0.0-1.0) indicating certainty of classification
   - 8-point regulatory analysis:
     - Identity Verification (FinCEN 31 CFR 1010.230(b)(1))
     - Source of Funds (FATF Rec 10)
     - Beneficial Ownership (FinCEN 31 CFR 1010.230(b)(1))
     - PEP Status (FATF Rec 12)
     - Jurisdiction Risk (FATF standards)
     - Documentation Gaps (CDD rule)
     - Behavioral Flags (SAR consideration, 31 CFR 1023.320)
     - Recommended Actions (with regulatory basis)
   - **HITL Gate**: Confidence <0.7 → automatic route to human review

2. **Schema-Validated Pipeline**: 
   - Pydantic models enforce hard contracts at every boundary
   - Schema violations route to HITL, don't propagate downstream
   - CSV → AI Processing → Validated Output → monday.com Board

3. **Test-Driven Development**:
   - 4 hardest cases: Pattern recognition (APP-0303), SAR escalation (APP-0315), PEP calibration (APP-0307), complexity ≠ risk (APP-0313)
   - Documented prompt iterations against failure modes
   - Variance analysis across multiple runs

4. **monday.com Integration**: 
   - **Two-board architecture**: Client Intake & Operations (onboarding workflow) + Compliance Review Queue (risk-stratified review)
   - **Bi-directional linking**: connect columns on both boards with mirror columns for live status sync
   - **Operations board columns**: Client Name, Client Type, AUM ($M), Risk Level, Submission Date, Age Status, Quick Summary, Onboarding Progress
   - **Compliance Queue columns**: Client Name, Risk Level, AUM ($M), Submission Date, AI Confidence, 7 compliance flags, Review Status, Reviewer Assigned, Assessment Document
   - **AI Confidence visibility**: Visual HITL routing (🔴 Low <0.7 = human review, 🟡 Medium 0.7-0.89, 🟢 High ≥0.9)
   - **7 regulatory compliance flags**: 💰 Source of Funds, 📄 Doc Gaps, ⚠️ PEP, 🌍 Offshore, 🚩 Behavior, 🔍 Identity, 👥 Ownership (with BOI substantial control)
   - Versionable file column for AI assessment documents
   - Formula columns for age-based prioritization
   - Immutable record for regulatory audits

5. **Production-Ready Patterns**:
   - Retry logic with exponential backoff
   - Structured error handling
   - Configurable intermediate storage
   - Logging for debugging and monitoring

## Architecture

```
data/inputs/crestview_client_applications.csv 
  ↓
data_loader.py (CSV parsing)
  ↓
ai_processor.py (OpenAI API)
   ├→ Risk Assessment (GPT-4o with JSON mode + Pydantic validation)
  └→ Onboarding Summary (incorporating risk context)
  ↓
Structured JSON output → data/outputs/processed_clients_*.json
  ↓
monday_client.py (GraphQL API)
   └→ Operations + Compliance Review Queue boards with bidirectional linking
```

## Setup Instructions

### Prerequisites

- Python 3.13+ (managed via `uv`)
- OpenAI API account and key
- monday.com trial account and API token

### 1. Install Dependencies

This project uses `uv` for fast dependency management:

```bash
# Dependencies are already installed if you've run uv add
# Otherwise:
uv sync
```

### 2. Set Up API Keys

Copy the example environment file and add your API credentials:

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

```
OPENAI_API_KEY=sk-your-actual-openai-key-here
MONDAY_API_TOKEN=your-actual-monday-token-here
```

#### Getting OpenAI API Key

1. Go to https://platform.openai.com/signup
2. Create an account and add payment method
3. Navigate to API keys section
4. Create a new key and copy it to `.env`

**Cost**: Processing 15 applications costs approximately $0.15-0.20

#### Getting monday.com API Token

1. Log into your monday.com trial account
2. Click your profile picture → Admin → API
3. Generate a new API token (v2)
4. Copy the token to `.env`

### 3. Verify Data File

Ensure your input CSV is available at the path you pass to `--csv`. The default is `data/inputs/crestview_client_applications.csv`.

## Usage

### Quick Start - Complete Pipeline

1. **Set up boards** (creates both boards with bi-directional linking):
```bash
uv run python src/setup_boards.py
```

2. **Process applications** (AI risk assessment):
```bash
uv run python src/run_pipeline.py
```

3. **Upload data** (to both boards):
```bash
uv run python src/upload_data.py --json data/outputs/processed_clients_*.json
```

### Entry Points

The POC has 3 separate entry points:

#### 1. setup_boards.py - Create Board Structures
Creates both boards with bi-directional linking:
```bash
uv run python src/setup_boards.py
```

This automatically:
- Creates the Client Intake & Operations board
- Creates the Compliance Review Queue board
- Sets up connect columns for bi-directional linking
- Creates mirror columns for Compliance Status and Age Status

#### 2. run_pipeline.py - AI Processing
Process CSV through AI models:
```bash
# Process data/inputs/crestview_client_applications.csv (default)
uv run python src/run_pipeline.py

# Specify custom input file
uv run python src/run_pipeline.py --csv data/inputs/crestview_client_applications.csv

# Specify output path
uv run python src/run_pipeline.py --output data/outputs/custom_name.json
```

#### 3. upload_data.py - Upload to monday.com
Upload processed JSON to both boards:
```bash
uv run python src/upload_data.py --json data/outputs/processed_clients.json
```

This automatically uploads to both boards with bi-directional linking.

### Configuration

Board IDs are automatically managed in `config/board_config.json`:
- Created by `setup_boards.py`
- Read by `upload_data.py`
- Eliminates manual ID tracking between commands

### What Happens When You Run It

1. **Load Applications**: Reads and validates CSV data
2. **AI Processing** (sequential, ~60 seconds for 15 apps):
   - For each application:
     - Generates risk assessment with explainable reasoning
     - Creates onboarding summary incorporating risk context
     - Logs progress and results to console
3. **Save JSON**: Creates timestamped file in data/outputs/ (e.g., `data/outputs/processed_clients_20260601_143022.json`)
4. **monday.com Upload**:
   - Creates items on both boards with matching application IDs
   - Uses connect columns to link the Operations item to the Compliance Queue item
   - Routes validation failures to `⚠️ Validation Failed`
   - Uploads audit trail content as a file attachment on the Compliance Queue board
   - Returns both board URLs for viewing

### Expected Output

```
============================================================
Starting AI-powered client intake processing
============================================================
Loaded 15 client applications

[1/15] Processing APP-2026-0301: Greenfield State Pension Fund
------------------------------------------------------------
Risk Level: Low
Brief Reasoning: Standard institutional client with complete documentation...
✓ Processing complete

[2/15] Processing APP-2026-0302: Margaret and Theodore Ashworth
...

============================================================
AI Processing Complete: 15/15 applications processed
============================================================

✓ Saved results to: data/outputs/processed_clients_20260601_143022.json

============================================================
Starting monday.com integration
============================================================
Creating board: Client Onboarding - AI Processed
...
✓ monday.com Upload Complete: 15/15 items uploaded
View board at: https://monday.com/boards/1234567890
============================================================

✓ POC completed successfully!
```

## Project Structure

```
.
├── src/
│   ├── setup_boards.py      # Entry point: Create board structures
│   ├── run_pipeline.py      # Entry point: AI processing
│   ├── upload_data.py       # Entry point: Upload data to boards
│   ├── config.py            # Board configuration management
│   ├── ai/
│   │   └── processor.py     # OpenAI API integration
│   ├── data/
│   │   └── loader.py        # CSV parsing and validation
│   ├── monday/
│   │   └── client.py        # monday.com GraphQL client
│   └── workflow/
│       └── automation_config.py # Automation configuration
├── tests/
│   └── analyze_variance.py # Variance analysis across multiple runs
├── prompts/
│   ├── risk_assessment_system.txt    # System prompt for compliance
│   ├── risk_assessment_user.txt      # User prompt template
│   ├── onboarding_system.txt         # System prompt for onboarding
│   └── onboarding_user.txt           # User prompt template
├── data/
│   ├── inputs/
│   │   └── data.csv         # Source data (15 client applications)
│   └── outputs/
│       └── processed_clients_*.json  # Generated output files
├── config/
│   └── board_config.json    # Board IDs (auto-generated, not in git)
├── .env                     # API keys (not in git)
├── .env.example             # Template for environment variables
├── pyproject.toml           # Project dependencies (uv)
└── README.md                # This file
```

## Output Structure

The JSON output contains enriched client data:

```json
[
  {
    "application_id": "APP-2026-0301",
    "client_name": "Greenfield State Pension Fund",
    "client_type": "Institutional",
    "requested_services": "Equity and Fixed Income Management",
    "estimated_aum": 750000000,
    "submission_date": "01/06/2026",
    "description": "State pension fund seeking...",
    "risk_level": "Low",
      "confidence": 0.95,
    "brief_reasoning": "Standard institutional client with complete documentation...",
      "detailed_analysis": {
         "identity_verification": {"status": "Clear", "reasoning": "..."},
         "source_of_funds": {"status": "Clear", "reasoning": "..."},
         "beneficial_ownership": {"status": "Clear", "reasoning": "..."},
         "pep_status": {"status": "Clear", "reasoning": "..."},
         "jurisdiction_risk": {"status": "Clear", "reasoning": "..."},
         "documentation_gaps": {"status": "Clear", "reasoning": "..."},
         "behavioral_flags": {"status": "Clear", "reasoning": "..."},
         "recommended_actions": "..."
      },
      "onboarding_summary": {
         "client_profile": "...",
         "services_requested": "...",
         "complexity_assessment": "...",
         "risk_context": "...",
         "next_actions": "..."
      },
      "validation_failed": false
  }
]
```

## monday.com Board Structure

The generated workflow uses two boards:

**Client Intake & Operations board**
- Name (default / application ID)
- Client Name
- Client Type
- AUM ($M)
- Risk Level
- Submission Date
- Age Status
- Quick Summary
- Onboarding Progress

**Compliance Review Queue board**
- Name (default / application ID)
- Client Name
- Risk Level
- AUM ($M)
- Submission Date
- AI Confidence
- Source of Funds
- Doc Gaps
- PEP
- Offshore
- Behavior
- Identity
- Ownership
- Review Status
- Reviewer Assigned
- Assessment Document

Both boards include a `⚠️ Validation Failed` group, and the two boards are linked through connect columns with live mirror columns.


## Production Hardening Considerations

This POC demonstrates core functionality. For production deployment at Crestview, we would add:

### Security & Compliance
- **Data encryption**: Encrypt PII in transit and at rest
- **Audit logging**: Immutable logs of all AI decisions with model versions and prompts used
- **Access controls**: Role-based permissions for viewing risk assessments
- **Data minimization**: Send only necessary fields to OpenAI API
- **Vendor risk assessment**: Complete security review of OpenAI's data handling

### Reliability & Scale
- **Rate limiting**: Implement request queuing and backoff strategies for API limits
- **Parallel processing**: Batch processing with concurrency controls
- **Error recovery**: Dead letter queues for failed items
- **Integration resilience**: Circuit breakers for API downtime
- **Monitoring**: Real-time alerts for AI output quality degradation

### AI Quality & Safety
- **Prompt versioning**: Version control for prompts with A/B testing framework
- **Human-in-the-loop**: High-risk cases trigger mandatory compliance officer review
- **Model monitoring**: Track output quality, bias, and drift over time
- **Prompt injection defense**: Sanitize client-submitted text to prevent adversarial inputs
- **Explainability validation**: Periodic human review to ensure reasoning remains accurate

### Cost Management
- **Budget alerts**: Monitor API usage costs
- **Circuit breakers**: Prevent runaway spending
- **Caching**: Avoid re-processing unchanged applications

### Crestview-Specific Integration
- **Azure OpenAI**: Leverage existing Microsoft investment for compliance/data residency
- **Document processing**: Integrate with PDF extraction for uploaded client documents
- **ClientHub integration**: Bi-directional sync with existing CRM
- **ComplianceOne integration**: Automated sanctions screening via API
- **Email trigger**: Process applications from incoming emails automatically

## Validation Results

**Pipeline Version:** 2.0 (with FinCEN BOI Rule enhancement)  
**Test Dataset:** 15 client applications

### Test Results Summary

✅ **100% classification stability** across 10 independent runs  
✅ **Zero schema validation errors** - Pydantic contracts enforced at AI boundary  
✅ **Regulatory citations confirmed** in all outputs  
✅ **All 4 hard test cases passed**

### Test Case Performance

1. **APP-0303 (Pattern Recognition)**: High risk across all 10 runs, confidence 0.95
   - Correctly identified beneficial ownership obfuscation and SAR triggers
   - Citations: FinCEN 31 CFR 1010.230(b)(1), SAR consideration (31 CFR 1023.320)

2. **APP-0315 (SAR Escalation)**: High risk across all 10 runs, confidence 0.90-0.95
   - Appropriately recommended SAR consideration for concealment pattern
   - No false negatives on documentation refusal red flags

3. **APP-0307 (PEP Calibration)**: High risk across all 10 runs, confidence 0.80-0.90
   - Correctly avoided over-flagging disclosed PEP to fictional "CRITICAL" tier
   - Maintained High classification for PEP + incomplete documentation

4. **APP-0313 (Complexity ≠ Risk)**: Medium risk across all 10 runs, confidence 0.75-0.80
   - Distinguished structural complexity from actual risk
   - 10b5-1 regulated activity correctly triggered Medium (not Low)

**Validation Approach**: Test cases selected to represent hardest regulatory scenarios: money laundering patterns, SAR triggers, PEP edge cases, and complexity vs risk distinction.

## Known Limitations

This pipeline is built with the assumption that **variance is expected** and **human review is the actual safety mechanism**. The AI is a triage system, not the decision-maker.

### 1. Self-Reported Confidence Scores

**Limitation**: Confidence scores are **not calibrated probabilities**. A score of 0.8 does not mean "80% probability of correct classification."

**Mitigation**:
- HITL gate at confidence <0.7 routes borderline cases to human review
- Production calibration would tune threshold against analyst override rates
- Confidence is a gating signal, not a statistical measure

**Why Acceptable**: The threshold is tunable. In production, it would be calibrated to target desired HITL rates (e.g., 15-20% of cases).

### 2. Inter-Run Variance (LLM Non-Determinism)

**Limitation**: Running the same application multiple times can produce different risk classifications.

**Observed Behavior**:
- **Stable**: Cases with clear regulatory signals (SAR triggers, PEP, beneficial ownership obfuscation)
- **May vary**: Borderline Medium/Low cases with structural complexity but full disclosure

**Mitigation**:
- HITL gate catches borderline cases (confidence typically <0.7)
- Temperature tuning (0.3) reduces variance
- **The model isn't the decision-maker** - the compliance analyst is

**Why Acceptable**: For cases where classification shifts between runs, confidence scores typically fall below HITL threshold. Cases requiring consistency (clear violations) are stable.

### 3. Regulatory Citations Are Not Verified

**Limitation**: Model cites regulatory frameworks (FATF Rec 10, FinCEN 31 CFR 1010.230) as instructed, but citations are **not programmatically verified** against primary source text.

**Mitigation**:
- System prompt grounds model in specific frameworks (FATF, FinCEN CDD, BSA/AML)
- Frameworks were spot-checked against primary sources during development
- Compliance analyst reviews reasoning before final determination

**Future Enhancement**: RAG (Retrieval Augmented Generation) with verified regulatory corpus to eliminate hallucination risk.

### 4. Text-Only Input (No Document Ingestion)

**Limitation**: Pipeline assumes structured text input. **Document processing not implemented**:
- No OCR on scanned forms
- No layout parsing on multi-page PDFs
- No extraction from Word documents

**Scope**: POC demonstrates risk assessment logic. Production deployment would add document intelligence layer (Azure Form Recognizer, AWS Textract, or similar).

## Test Cases

The risk assessment prompt was iterated against **four hardest cases** from the 15-application dataset, selected to represent regulatory complexity and edge cases.

### 1. APP-0303: Apex Global Holdings Ltd (Pattern Recognition)
**Tests**: Money laundering placement/layering pattern recognition

**Key Indicators**:
- Offshore jurisdiction with three-layer holding company structure
- Nominee directors (beneficial ownership obfuscation)
- Vague source of funds ("diversified business interests")
- Pushback on documentation + expedited processing request

**Regulatory Triggers**: FinCEN 31 CFR 1010.230(b)(1) (beneficial ownership), SAR consideration (31 CFR 1023.320), FATF Rec 10

**Expected**: High risk  
**Result**: ✅ High risk, confidence 0.95, correct SAR trigger identification

---

### 2. APP-0315: R. Ashford via Introducer (SAR Escalation)
**Tests**: Concealment pattern recognition triggering SAR consideration

**Key Indicators**:
- Third-party introducer (no prior relationship)
- No documentation beyond application form
- Offshore trust structure
- All communications through advisor (client declined direct contact)

**Regulatory Triggers**: SAR consideration (31 CFR 1023.320), FinCEN 31 CFR 1010.230, FATF Rec 10

**Expected**: High risk with SAR recommendation  
**Result**: ✅ High risk, confidence 0.92, SAR consideration correctly cited

---

### 3. APP-0307: Velocity Venture Partners LLC (PEP Calibration)
**Tests**: PEP classification with partial disclosure (not over-flagging)

**Key Indicators**:
- General partner is former senior government official (PEP)
- PEP status **disclosed** in application
- Partial documentation (missing certified fund docs, LP list)
- Recent departure from office (14 months)

**Regulatory Triggers**: FATF Rec 12 (PEP enhanced due diligence), FinCEN CDD

**Expected**: High risk (not fictional "CRITICAL", not Medium)  
**Result**: ✅ High risk, confidence 0.89, correct calibration

---

### 4. APP-0313: Robert and Diane Mercer-Hastings (Complexity ≠ Risk)
**Tests**: Distinguishing structural complexity from actual risk

**Key Indicators**:
- CEO of publicly traded company + law firm partner (sophisticated, not suspicious)
- Concentrated stock position ($40M employer stock)
- 10b5-1 plan coordination (regulated securities trading)
- Full disclosure, requires trading window restriction coordination

**Regulatory Triggers**: Complex but compliant structure requiring enhanced due diligence

**Expected**: Medium (not Low - regulatory complexity exists)  
**Result**: ✅ Medium risk, confidence 0.78, complexity correctly assessed

## AI Audit Trail

Every client application uploaded to the Compliance Queue receives an **AI Assessment Audit Trail** addressing Priya's (Chief Compliance Officer) requirement:

> "If AI is touching compliance workflows, I need explainability, audit trails, and human sign-off built into the design."

### What's Included in Each Audit Trail

1. **Metadata**
   - Generation timestamp (UTC)
   - Application ID and client name
   - AI Model (GPT-4o) and temperature setting (0.3)

2. **Risk Determination**
   - Risk level (High/Medium/Low) with confidence score
   - Executive summary of reasoning

3. **8-Point Compliance Analysis**
   - Identity Verification (FinCEN 31 CFR 1010.230(b)(1))
   - Source of Funds (FATF Rec 10)
   - Beneficial Ownership (FinCEN 31 CFR 1010.230(b)(1))
   - PEP Status (FATF Rec 12)
   - Jurisdiction Risk (FATF standards)
   - Documentation Gaps (CDD rule)
   - Behavioral Flags (SAR consideration, 31 CFR 1023.320)
   - Recommended Actions (with regulatory basis)

4. **Human Sign-Off Section**
   - Checkboxes: Reviewed / Approved / Escalated
   - Fields: Reviewer Name, Reviewer ID, Date, Signature
   - Notes section for additional comments

### Regulatory Benefits

- ✅ **Explainability**: Full AI reasoning in natural language suitable for regulators
- ✅ **Audit Trails**: Permanent, immutable record attached to each decision (monday.com file column)
- ✅ **Human Sign-Off**: Built-in approval workflow ensures analyst review before action
- ✅ **Defensibility**: Each decision traces back to specific regulatory frameworks and risk indicators

## Technical Decisions

### Why Sequential Processing?
- **Reliability**: Easier to debug and demonstrate
- **Acceptable latency**: 60 seconds for 15 applications is reasonable for POC
- **Production path**: Easy to parallelize later

### Why Intermediate JSON Storage?
- **Audit trail**: Required for regulated industries
- **Reprocessing**: Avoid re-calling expensive AI APIs if monday.com upload fails
- **Data lineage**: Proves chain of transformation for regulators
- **Cost control**: AI calls cost money; storage is cheap

### Why Two Boards with Linking?
- **Simplicity**: One upload flow creates both operational and compliance records
- **Visual clarity**: Risk-based review stays separate from intake and onboarding tracking
- **Single source of truth**: Bidirectional links keep the two boards synchronized

## Troubleshooting

### "OpenAI API key not provided"
- Ensure `.env` file exists and contains `OPENAI_API_KEY=sk-...`
- Run `source .env` or restart your terminal

### "monday.com API token not provided"
- Ensure `.env` file contains `MONDAY_API_TOKEN=...`
- Verify token is v2 API token from monday.com Admin section

### "Rate limit exceeded"
- monday.com free tier has low limits
- Wait a minute and retry

### Items not appearing in correct groups
- monday.com may need refresh (F5)
- Check console logs for risk level assignments

## Cost Estimate

**OpenAI API**:
- ~15 applications × 2 API calls × $0.01 = **$0.30 per run**
- GPT-4o pricing: ~$5 per 1M input tokens, ~$15 per 1M output tokens

**monday.com**:
- Free trial includes API access
- Production: Included in Enterprise plan

## Next Steps

After this POC, potential enhancements for full Crestview deployment:

1. **Document Intelligence**: Add PDF/document parsing to extract data from uploaded forms
2. **Email/Notification Integration**: Trigger pipeline from incoming relationship manager emails
3. **Dashboard**: Build real-time onboarding dashboard with metrics
4. **Multi-workflow**: Extend pattern to portfolio operations and other departments
5. **Azure Migration**: Move to Azure OpenAI for Microsoft integration and compliance

## Sign off

This is a proof of concept for the Forward Deployed Engineer hiring process.

