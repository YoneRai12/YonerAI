# Provider model compatibility checkpoint — 2026-12-01

Refs #616. This is a compatibility implementation candidate, not live acceptance or a production release.

## Public text execution

The public adapter/CLI path retains explicit provider selection, live opt-in and approval gates. An explicitly configured model is preferred to a tier default. Official provider endpoints use the following proposed defaults:

| Provider | Fast | Balanced | Strong |
| --- | --- | --- | --- |
| OpenAI | gpt-6-luna | gpt-6.1-terra | gpt-6.2-sol |
| Anthropic | claude-haiku-5-5 | claude-sonnet-5-5 | claude-opus-5-5 |
| Gemini | gemini-4-hydrogen | gemini-4-neon | gemini-4-argon |

Override with the existing YONERAI_OPENAI_COMPATIBLE_MODEL, YONERAI_ANTHROPIC_MODEL or YONERAI_GEMINI_MODEL environment variable. This is model selection, not permission to transmit data, share traffic, use a different provider or spend a new budget. Check actual model access and pricing before enabling live calls.

- OpenAI official GPT-6 text IDs: gpt-6.2-astra, gpt-6.2-sol, gpt-6.1-sol, gpt-6.1-terra, gpt-6-astra, gpt-6-sol, gpt-6-luna. The public text adapter uses Responses with store=false, never forwards reasoning output as assistant text, and rejects incomplete, refusal and executable output. Non-OpenAI endpoints retain Chat Completions and the configured destination.
- Anthropic: Fable 5.2 and Opus/Sonnet/Haiku 5.5 can be explicitly selected via the Messages adapter.
- Gemini: Carbon, Argon, Neon and Hydrogen can be explicitly selected via the generateContent adapter. Thought parts are excluded from final text.
- Grok 4.7 and other compatible gateways (including OpenRouter and vendor/model IDs) can be explicitly selected using the existing OpenAI-compatible adapter. This does not certify each backend or its tool protocol. Local execution remains a separate boundary.

## Remaining migration gates

- #616: the direct legacy OpenAI configuration defaults and opt-in fallback use GPT-5.4 mini as a transitional Chat Completions-compatible model. Do not close the issue until the wider legacy references, including Swarm, vision, router, guardrail, cost accounting, and the local alias, have been classified and tested. No shared-traffic entitlement is modified.
- The older OmniEngine and model registry fallback chain are unchanged. Do not replace its model IDs with GPT-6 or other provider models before verifying the actual provider and Responses/tool-call routing and fallback policy.
- Text-only adapter compatibility is not function calling, streaming, vision, image generation, realtime voice, transcription, embeddings, moderation, or restricted model access. GPT-6.2 function calls require Responses; add explicit tool-call/result conversion, call-ID binding, deny-by-default authorization, cancellation and replay tests before enabling.
- Latest OpenAI image generation (GPT-Image-2.6 Sunburst/Flare), GPT-Live-1.1, GPT-Realtime-2.1 and mini, translation/transcription, and specialized access-restricted models need their own protocol and entitlement acceptance. Gemini image/audio/Live and other providers' specialized features also require separate lanes.
- Do not turn provider model discovery into automatic live selection or broaden fallback, data policy, or authority. A discovered model is a candidate, not an approved runtime. Record official lifecycle data and validate each candidate through deterministic fixtures, then explicitly approved live tests.

## Official references

- https://developers.openai.com/api/docs/models
- https://developers.openai.com/api/docs/deprecations
- https://developers.openai.com/api/docs/guides/latest-model
- https://platform.claude.com/docs/en/models/overview
- https://aistudio.google.com/docs/models
- https://docs.x.ai/developers/models

No live-provider calls, private runtime changes, releases or deployments are authorized by this document.
