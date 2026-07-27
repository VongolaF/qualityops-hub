---
name: deep-web-research
version: "1.0.0"
user-invocable: true
description: Run broad or high-stakes public web research through parallel research lanes, then return only a compact synthesis packet to the main agent. Use when the question is complex enough that raw search/fetch output would pollute the main context.
argument-hint: "Research question, freshness need, region/language constraints, preferred source types, and whether to escalate to deep research"
metadata:
  tags:
    - research
    - web
    - parallel
deps:
  internal: [web-research]
  external: []
---

# Deep Web Research

## Overview

This skill is the escalation path for `web-research` when a topic is broad, comparison-heavy, or likely to produce a lot of intermediate context. Instead of keeping all search results and page excerpts in the main session, split the work into parallel research lanes and return only a compact research packet.

The goal is not just better search quality. The goal is also context hygiene: the main agent should only receive the most relevant findings, the best references, the remaining uncertainties, and a confidence score.

## Prerequisite

- The current runtime must provide an approved web-search or discovery capability.
- If no search capability is available, do not launch research lanes; ask the user for exact URLs or narrow the task to known local/internal sources.

## When to Use

- When the topic needs multiple search angles or competing solution spaces
- When the answer requires comparing products, frameworks, or architectures
- When source bias is likely and you want explicit corroboration or disconfirmation
- When reading many pages would otherwise pollute the main agent context
- When the user asks for a recommendation, tradeoff analysis, or research-backed proposal

## When NOT to Use

- When a simple `web-research` pass over 2-5 sources is enough
- When the user already gave the exact URL to read
- When the work is entirely in the local repo or internal systems
- When the question is so narrow that splitting into lanes adds overhead without better signal

## Workflow

```mermaid
flowchart LR
  Q[Question] --> D[Lane Design]
  D --> P[Parallel Lanes]
  P --> E[Evidence Packets]
  E --> S[Synthesis]
  S --> C[Confidence]
  C --> A[Compact Answer]
```

## Implementation

1. Design 3-5 parallel research lanes before opening pages.

Common lane types:
- primary docs lane
- implementation/examples lane
- comparison/alternatives lane
- skepticism/disconfirmation lane
- freshness/news lane

2. Give each lane a narrow mission so it can search and read independently.

Example lane prompts:
- `Find primary documentation for the top candidate stacks`
- `Look for implementation examples or repo-level evidence`
- `Look for competing approaches and tradeoffs`
- `Try to disconfirm the likely recommendation and identify hidden costs`

Use the reusable lane prompt template at:

`templates/research-lane-subagent.md`

3. Run the lanes in parallel. Each lane should:
- search with the host-provided web-discovery capability
- open only the most relevant pages
- assess source quality and likely bias
- return a compact result packet rather than raw excerpts

Use the compact result contract at:

`templates/research-lane-result-template.json`

4. Merge the lane outputs into one synthesis packet.

5. Only after synthesis should the main agent answer the user.

## Required Output Contract

Each lane should return a compact JSON-like packet with this shape:

```json
{
  "lane": "primary-docs",
  "query": "persistent agent memory graph backend",
  "proposed_answer": "Graph-backed memory is strongest when provenance and relationships matter.",
  "key_findings": [
    "LangGraph long-term memory uses JSON documents in a store.",
    "Graphiti focuses on temporal context graphs.",
    "Mem0 combines vector retrieval with optional graph memory."
  ],
  "references": [
    {
      "title": "LangGraph long-term memory",
      "url": "https://docs.langchain.com/oss/python/langchain/long-term-memory",
      "type": "primary",
      "bias": "low"
    }
  ],
  "confidence": 0.82,
  "confidence_reason": "Primary docs found and corroborated by independent implementation evidence.",
  "open_questions": [
    "How much temporal reasoning is actually needed?"
  ],
  "follow_up_queries": [
    "Graphology vs Neo4j for agent memory",
    "LangGraph Postgres production limits"
  ]
}
```

Canonical example file:

`templates/research-lane-result-template.json`

## Synthesis Rules

The merged result handed back to the main agent should contain only:
- `proposed_answer`
- 5-10 `key_findings`
- highest-value `references`
- overall `confidence`
- `confidence_reason`
- `open_questions`
- `follow_up_queries`

Do not pass raw page dumps, long excerpts, or full search logs into the main context unless the user explicitly asks for them.

## Bias Check Rules

- Dedicate at least one lane to disconfirmation on important recommendations
- Prefer primary docs for capabilities and constraints
- Treat vendor blogs as useful but biased unless confirmed elsewhere
- Separate implementation evidence from marketing claims
- If the evidence base is weak, lower confidence rather than forcing a strong answer

## Confidence Scoring Heuristic

Increase confidence when:
- primary docs exist
- multiple independent sources agree
- implementation examples confirm claimed capabilities
- freshness is appropriate for the topic

Lower confidence when:
- sources are mostly vendor-authored
- sources are stale or derivative
- there is unresolved disagreement
- key constraints are inferred rather than explicitly documented

## Examples

### Architecture recommendation

Use this skill when researching:
- best persistent memory stack for agent systems
- best queue/database/search backend for a new platform feature
- framework comparisons where the answer needs tradeoffs, not just a list

### Market scan with skepticism

Split into lanes for:
- primary docs
- OSS repos and examples
- comparison articles
- disconfirmation / hidden costs

Return only the compact synthesis packet to the main agent.

### Concrete Task Subagent Example

Example orchestrator pattern using parallel Task subagents:

1. Design lanes:
- `primary-docs`
- `implementation-evidence`
- `alternatives`
- `skeptic`

2. Launch them in parallel as `general` Task subagents.

Example prompt body for one lane after filling the template variables:

```text
You are a focused research lane running inside a broader deep-web-research workflow.

Lane name: primary-docs
User question: What is the most appropriate technology stack for persistent agent memory for rapid-automations?
Lane mission: Find primary documentation for the top candidate stacks and identify explicit capability/constraint statements.
Search hints: persistent agent memory docs, long-term memory docs, graph memory docs
Freshness requirement: Current docs preferred; recent implementation notes acceptable
Bias focus: Prefer primary docs over vendor blog claims

Return exactly one compact JSON object following the shared lane result schema.
```

Example OpenCode Task invocation pattern:

```text
Task(description="Primary docs lane", subagent_type="general", prompt="<filled lane template>")
Task(description="Implementation evidence lane", subagent_type="general", prompt="<filled lane template>")
Task(description="Alternatives lane", subagent_type="general", prompt="<filled lane template>")
Task(description="Skeptic lane", subagent_type="general", prompt="<filled lane template>")
```

3. Merge only the returned lane packets. Do not inject raw lane traces into the main answer unless the user asks for evidence detail.

## Error Handling

- If a lane fails to find strong sources, keep the lane result but lower confidence
- If multiple lanes converge on the same weak source family, note circular sourcing risk
- If the topic is too narrow for parallelization, fall back to `web-research`
- If the user later asks for the raw evidence, provide references and lane outputs explicitly rather than flooding the main context by default
