# AI Architecture

Status: Phase 1 design. Implementation in phase 2; live-provider verification only
in phase 4 and only with credentials.

## 1. Provider abstraction

Business logic never imports a provider SDK or calls NVIDIA directly. All model
operations pass through:

```text
Agent / Service
      |
AIOrchestrator  (model routing, retries, usage, validation)
      |
AIProvider interface
      |
      +-- NVIDIAProvider (initial)
      +-- RayneOpsGatewayProvider (future, same interface)
```

Interface (`app/ai/base.py`):

```python
class AIProvider(Protocol):
    key: str
    def capabilities(self, model: str | None = None) -> ModelCapabilities: ...
    def chat(self, request: ChatRequest) -> ChatResponse: ...
    def stream_chat(self, request: ChatRequest) -> Iterator[ChatStreamChunk]: ...
    def embed(self, request: EmbeddingRequest) -> EmbeddingResponse: ...
    def rerank(self, request: RerankRequest) -> RerankResponse: ...
    def list_models(self) -> list[ModelInfo]: ...
```

Normalized errors: `AIProviderError` with `code` (`not_configured`,
`authentication`, `rate_limited`, `timeout`, `invalid_request`,
`content_filtered`, `provider_unavailable`, `invalid_response`), `retryable`,
`status_code`, and a safe message. Raw provider payloads are not logged with
credentials.

## 2. NVIDIA NIM facts verified from official documentation

Verified 2026-11-29 against:

- <https://docs.api.nvidia.com/nim/reference/llm-apis>
- <https://docs.api.nvidia.com/nim/reference/retrieval-apis>
- <https://docs.api.nvidia.com/nim/reference/nvidia-llama-3_2-nv-embedqa-1b-v2-infer>
- <https://docs.api.nvidia.com/nim/reference/nvidia-llama-3_2-nv-rerankqa-1b-v2-infer>

| Capability | Endpoint | Notes |
|---|---|---|
| Chat completions | `POST https://integrate.api.nvidia.com/v1/chat/completions` | OpenAI-compatible; Bearer `NVIDIA_API_KEY`; streaming with `stream: true`; tools and `response_format` supported by models that declare them |
| List models | `GET https://integrate.api.nvidia.com/v1/models` | Model ids returned by the catalog |
| Embeddings | `POST https://integrate.api.nvidia.com/v1/embeddings` | Model `nvidia/llama-3.2-nv-embedqa-1b-v2`; `input_type` is `passage` or `query`; `truncate` `NONE`/`START`/`END` |
| Reranking | `POST https://ai.api.nvidia.com/v1/retrieval/nvidia/llama-3_2-nv-rerankqa-1b-v2/reranking` | Body `{model, query:{text}, passages:[{text}], truncate?}`; response `{rankings:[{index,logit}]}`. Catalog path uses dots replaced by underscores in the model segment. |

Model capability is not assumed globally. NVIDIA models differ in tool calling,
JSON-schema output, context window, and embedding/rerank support. The provider
declares capabilities per model, with an optional
`AI_MODEL_CAPABILITIES_JSON` override. If a requested capability is not declared,
the orchestrator either degrades safely (prompt-only JSON with validation) or
raises `capability_unsupported`; it does not silently ignore the request.

Default configuration (all overridable, no literals in business logic):

```env
NVIDIA_CHAT_MODEL=meta/llama-3.3-70b-instruct
NVIDIA_EMBEDDING_MODEL=nvidia/llama-3.2-nv-embedqa-1b-v2
NVIDIA_RERANK_MODEL=nvidia/llama-3.2-nv-rerankqa-1b-v2
```

Task profiles: `default`, `fast`, `reasoning`, `research`, `writing`,
`classify`, `embedding`, `rerank`. Agents and services request a profile, never a
model id. The orchestrator resolves the profile to a model from settings.

## 3. Request policy

- Timeout: `AI_REQUEST_TIMEOUT` (default 60s), per attempt.
- Retries: `AI_MAX_RETRIES` (default 3) on 429, 408, 5xx, connect/read timeouts;
  exponential backoff with jitter; `Retry-After` respected; no retry on 4xx
  validation/auth errors.
- Rate limits: provider 429 is normalized and surfaced; agent runs fail
  gracefully with a retryable error and do not burn their full budget.
- Usage: prompt/completion/total tokens from the provider response are recorded
  in `ai_executions` and `usage_events`. Cost is computed from
  `AI_MODEL_PRICING_JSON`; unknown pricing records zero cost and a
  `pricing_unknown` flag rather than inventing a number.
- Prompts: request metadata and response summaries are stored. Full prompt text
  is stored only when `AI_LOG_PROMPTS=true`; even then secrets and provider keys
  are redacted. Agent inputs/outputs are stored as product data.
- Structured output: Pydantic model validates parsed JSON. If the model returns
  invalid JSON and the model supports JSON schema, one repair retry is made with
  the validation error. Repeated failure raises `invalid_response`.
- Streaming: SSE endpoint `POST /api/v1/ai/chat/stream` for authenticated users;
  usage is recorded when the stream completes. Agent runs do not stream to the
  browser by default; they expose step status.

## 4. Agent framework

An agent is a declarative definition:

```python
AgentDefinition(
    key="icp_analyst",
    name="ICP Analyst",
    instructions="...",
    model_profile="reasoning",
    allowed_tools={"get_business_profile", "list_research_findings", "create_icp_version"},
    max_steps=8,
    max_tokens=20000,
    output_schema=IcpProposal,
)
```

The orchestrator:

1. Creates an `agent_runs` row and a `background_tasks` row.
2. Builds a system prompt from the agent definition plus a workspace context
   summary (IDs and names only; no secrets).
3. Calls `AIOrchestrator.chat` with the allowed tool schemas.
4. Executes each requested tool through `ToolRegistry` after checking the tool is
   in the agent's allow-list and the actor has the required permission.
5. Records every model call and tool call in `agent_steps` and `ai_executions`.
6. Enforces `max_steps`, `max_tokens`, per-account daily run limits, and a wall
   clock limit.
7. Validates the final structured output against `output_schema`.
8. Marks the run `succeeded` or `failed`; sensitive actions become approvals.

Agents cannot:

- Access another account/workspace; the execution context carries fixed
  account/workspace IDs and every service re-scopes queries.
- Use a tool outside its allow-list.
- Send email, launch campaigns, change settings, or delete records. Sensitive
  tools create an `approvals` record and return `approval_required` to the agent.
- Exceed their token/step budget.

Human approval is required for: campaign launch, sending test email, changing
sending identity, creating a meeting with an external attendee (proposal is
allowed; confirmation requires approval), deleting data, and changing
integrations/settings. Approval records show the exact action payload; the
approver must have `launch_campaigns` / `manage_settings` as appropriate.

## 5. Specialist agents

| Agent | Purpose | Model profile | Allowed tools (summary) | Writes |
|---|---|---|---|---|
| GTM Strategist | Synthesize business, market, ICP and pipeline data into a strategy | reasoning | read profile, ICPs, findings, competitors, analytics, notes | note/strategy artifact |
| Market Researcher | Extract and structure evidence from user-supplied websites/sources | research | fetch website, store source, store findings, list findings | research runs/sources/findings |
| ICP Analyst | Generate and refine ICP versions with evidence | reasoning | read profile/findings, create ICP version | ICP versions (draft) |
| Prospecting Agent | Plan and execute provider-backed discovery | fast | search companies, discover companies/contacts, create leads | companies/contacts/leads |
| Enrichment Agent | Enrich companies/contacts and verify emails | fast | enrich company/contact, verify email | enrichment/verification records |
| Qualification Agent | Explainable lead scoring against an ICP | reasoning | read lead/ICP/profile, score lead, update qualification | scores/qualification |
| Outreach Agent | Draft personalized email and variants | writing | read lead/profile/ICP/template, draft email, save template draft | template drafts |
| Campaign Agent | Assemble a campaign and request approval | fast | list leads/lists, create campaign draft, add recipients, request approval | campaign drafts, approvals |
| Reply Intelligence Agent | Classify replies, detect buying intent, suggest next action | classify | read reply/conversation, classify, update lead, suggest opportunity | reply classification, lead status |
| Meeting Agent | Propose meeting times and prep notes | fast | read lead/calendar config, propose meeting, create approval | meeting proposal, approval |
| Performance Analyst | Explain acquisition performance from real aggregates | reasoning | analytics summary, campaign/agent metrics, notes | note/report |

Agent definitions live in `apps/api/app/agents/definitions.py`. The registry is
the only place agent keys are declared; routes and UI read it from
`GET /api/v1/agents`.

## 6. Tool permissions

Tools declare `permission` (`view`, `manage_intelligence`, `manage_prospecting`,
`manage_outreach`, `manage_pipeline`, `view_analytics`, `manage_settings`) and
`sensitivity` (`normal`, `sensitive`). Execution checks both the agent allow-list
and the actor's role permissions. A tool that mutates customer data writes an
audit log with `actor_type=agent`, `agent_run_id`, and the originating user.

## 7. Prompt and evidence discipline

- Research prompts require source URLs and verbatim evidence for factual claims.
- Outputs use a `claims` array with `statement`, `evidence`, `source_url`,
  `confidence`, and `kind` (`evidence` or `inference`). Services persist factual
  claims with a source link and inference claims with `is_inference=true`.
- Agents must say "unknown" rather than invent a company fact, contact, metric, or
  provider result.
- Personalization prompts include only stored prospect data and may not invent
  mutual connections, funding, or recent news.
- Reply classification treats out-of-office, bounces, and unsubscribe as
  non-buying signals even when the text is polite or enthusiastic.

## 8. Future provider: RayneOps AI Gateway

The gateway can be added as an `AIProvider` with the same interface. It would
authenticate with a RayneOps-issued client key, route to an approved model, and
record usage. No business logic changes are required; only a new provider class
and settings. This is why model ids, base URLs, and capability declarations are
configuration, not constants.
