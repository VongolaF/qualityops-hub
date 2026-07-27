---
name: web-research
version: "1.0.0"
user-invocable: true
description: Use when the user needs current public information, broad web discovery, or multiple external sources rather than a single known URL.
argument-hint: "Research question, freshness need, region/language constraints, preferred source types, and whether to escalate to deep research"
metadata:
  tags:
    - research
    - web
    - search
deps:
  internal: []
  external: []

---

# Web Research

## Overview

This skill adds reliable public-web discovery to the toolbox when the host agent/runtime already provides an approved web-search capability. Use that host-provided search capability to find candidate pages, then open the most relevant URLs and synthesize across sources. The workflow intentionally includes bias awareness: when a question benefits from corroboration or competing viewpoints, do not rely on a single source.

## Prerequisite

- The current runtime must provide an approved web-search or discovery capability.
- If no search capability is available, ask the user for one or more exact URLs and use normal page-fetching instead of this discovery workflow.

## When to Use

- The user needs current public information and did not provide a specific source URL
- A single source is not sufficient; cross-source comparison is needed
- General web fetching needs a discovery phase first
- Search blocking or weak URL guessing would make research unreliable
- The topic is narrow enough that raw research traces will not heavily pollute the main context

## When Not to Use

- The user already provided the exact URL
- The task is fully within Jira, Confluence, CodeBeamer, GitHub, or the local repository
- The answer should come from internal systems rather than the public web
- The topic is broad/high-stakes/comparison-heavy and needs multi-lane research; use `deep-web-research`

## Workflow

```mermaid
flowchart LR
  Query --> SearchDiscovery
  SearchDiscovery --> ResultReview
  ResultReview --> SourceDiversity
  SourceDiversity --> OpenSources
  OpenSources --> BiasCheck
  BiasCheck --> CompareSources
  CompareSources --> Answer
```

## Implementation Steps

1. Start with a focused web search using the host-provided search capability.

Example queries:
- `best restaurants in munich`
- `munich weather today`

2. Prefer pages that are likely high signal:
- official sites
- well-known publishers
- recent articles when freshness matters
- pages that directly answer the user question

3. Select a source mix instead of taking the first matching result. When feasible, include at least two source types such as:
- official or primary source
- established editorial or trade publication
- local or domain-specific source
- aggregator or community source only as a supplement

4. Open 2-5 of the most relevant URLs with your normal page-fetching tools.

5. Check bias before answering. Look for:
- one-sided framing or promotional tone
- affiliate-heavy or sponsored content
- stale pages presented as current guidance
- copied lists or circular sourcing without independent reporting
- missing counterpoints in debated/ranked/commercial topics

6. Cross-check important claims across multiple sources when possible.

7. Answer with concise, source-aware synthesis. Include URLs when traceability matters.

### Escalation Rules

Escalate from `web-research` to `deep-web-research` when:
- the topic needs more than one search strategy
- the answer depends on comparing several candidate solutions
- heavy reading would pollute the main context
- explicit bias/disconfirmation lanes would improve answer quality

In those cases, the deep workflow should return a compact synthesis packet rather than raw intermediate material.

### Bias-Check Rules

- Prefer primary sources for facts, policies, prices, schedules, and official announcements
- Prefer at least two independent sources for rankings, recommendations, or contested claims
- Call out likely bias if a source appears promotional/sponsored/one-sided
- If sources conflict, describe the disagreement rather than forcing false certainty
- If all available sources are weak, say so and lower confidence

### Query Tips

- Add location/year/date terms for fresher results
- Use `site:` operators when you know likely publishers
- Use `news` for current events and `web` for evergreen discovery
- Keep `--count` modest to reduce noise; increase only when needed

### Output Expectations

- Summarize; do not dump raw snippets
- Mention uncertainty if sources disagree or are stale
- Prefer newer sources for time-sensitive questions
- Mention source quality when it materially affects confidence
- Do not present opinionated rankings as objective fact

## Examples

### Restaurant Search

```bash
# Use the host-provided web-search capability with this query:
best restaurants in munich
```

Then open the top 2-3 list pages and produce a short curated shortlist.
Check whether list pages are local-editorial, sponsored, Michelin-style, or forum-opinion before weighting them equally.

### Current-Event Lookup

```bash
# Use the host-provided web/news-search capability with this query:
munich weather today
```

Then open the most relevant source and report current conditions with source context.

### Commercial or Contested Topic

Use at least one primary source and one independent secondary source before summarizing claims. If one source is selling the product/service being discussed, explicitly label that bias.

## Error Handling

- If the host runtime has no approved search capability, ask for exact URLs and switch to URL reading
- If the provider returns rate-limit or temporary errors, retry once with a narrower query
- If the public web is noisy, narrow the query with location/source/topic terms
- If discovery works but pages fail to open, return top candidate URLs and explain retrieval failure
- If all sources appear derivative or biased, state weak evidence quality and avoid overconfident conclusions

## Related Skills

- `deep-web-research` for parallel research lanes, context hygiene, and compact structured outputs
