# Consolidated Notes for dhti-elixir-base

This file consolidates information from multiple notes files to reduce redundancy while preserving important technical details.

## Project Overview

**dhti-elixir-base** is a Python project that provides healthcare-focused AI agent integrations, including CrewAI, Parlant, and FHIR server capabilities.

## Key Components

### 1. Agent Framework Integrations

#### CrewAI Integration

- **Location**: `src/dhti_elixir_base/crewai/`
- **Purpose**: Wrapper classes for integrating CrewAI agents with the base framework
- **Future Improvements**:
  - Enhanced error handling and logging
  - Performance optimization through caching
  - Tool schema support and validation
  - Multi-modal agent capabilities
  - Streaming support for LLM responses

#### Parlant Integration

- **Location**: `src/dhti_elixir_base/parlant_agent.py`
- **Purpose**: Healthcare-focused agent using Parlant framework
- **Key Features**:
  - Guidelines for healthcare contexts (HIPAA, emergency, privacy)
  - Journey-based conversational workflows
  - Canned responses for consistency
  - Explainability and decision tracking
  - Session management

### 2. MCP (Model Context Protocol) Migration

**Migration from langchain-mcp-adapters to langchain[mcp]**:

- Updated `BaseAgent` MCP client integration
- Normalized MCP config format from legacy to new structure
- Updated MCP server usage for MCP v2
- Maintained backward compatibility with existing configurations

### 3. FHIR Server Integration

**FHIR Server Configuration**:

- **File**: `notes/cds-hook.md`
- **Purpose**: Configuration for CDS (Clinical Decision Support) hooks
- **Key Elements**:
  - Hook instance and server URLs
  - FHIR resource handling (Patient, MedicationRequest)
  - User context and preferences
  - Prefetch data for performance

### 4. Decision Module

**Architecture**: Direct client injection pattern

```python
from typesafe_sdk import AsyncTypeSafeClient
from dhti_elixir_base.decision import BaseDecision

client = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
decision = BaseDecision(client=client)
```

**Supported Decision Types**:

- `"yes/no"` → Boolean (Noul)
- `[]` → Score (rating)
- `["a", "b"]` → Choice (selection)

### 5. Bug Fix: Event Loop Conflicts

**Issue**: `BaseAgent.sync_methods()` used `asyncio.run()` causing RuntimeError in async contexts
**Solution**:

- Added async versions: `ahas_tool()`, `aget_agent_response()`
- Sync wrappers detect running event loop and provide helpful error messages
- Migration guide provided for users

### 6. Image Processing with vLLM

**Technical Implementation**:

```python
const base64ImageMessage = new HumanMessage({
    content: [{
            type: 'text',
            text: `${input}`,
        },{
            type: 'image_url',
            image_url: fileBase64,
        },
    ],
});
```

## Directory Structure

```
src/dhti_elixir_base/
├── agent.py              # BaseAgent with event loop fix
├── chain.py              # Chain implementations
├── chatllm.py            # Chat LLM wrappers
├── decision.py           # Decision module
├── embedding.py          # Embedding services
├── graph.py              # Graph functionality
├── llm.py                # LLM integrations
├── mcp.py                # MCP server integration
├── model.py              # Data models
├── mydi.py               # Dependency injection
├── parlant_agent.py      # Parlant integration
├── server.py             # Server implementation
├── cds_hook/             # FHIR server components
└── crewai/               # CrewAI wrappers

notes/
├── CONSOLIDATED_NOTES.md # This consolidated file
├── crewai_future_improvements.md
├── decision-module.md
├── migrate-2-langchain[mcp].md
├── parlant.md
├── summary_of_changes.md
└── vllm-images.md
```

## Key Technical Concepts

1. **Healthcare AI Agents**: Framework for building compliant healthcare conversational agents
2. **FHIR Integration**: Integration with Fast Healthcare Interoperability Resources standard
3. **MCP Protocol**: Model Context Protocol for AI tool integration
4. **Event Loop Safety**: Ensuring async operations don't conflict in different contexts
5. **Type-Safe SDK**: Integration with TypeSafe for decision-making

## Migration and Compatibility

- **CrewAI**: Maintains compatibility while adding new features
- **Parlant**: Healthcare-specific enhancements with guideline support
- **MCP**: Backward compatible migration with format normalization
- **vLLM**: Image processing support with base64 encoding

## Future Roadmap

- Enhanced error handling and logging
- Performance optimization through caching
- Multi-modal agent capabilities
- Streaming support for responses
- Tool schema validation
- Healthcare-specific templates and guidelines
