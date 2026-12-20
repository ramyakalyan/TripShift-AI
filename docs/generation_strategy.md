# TripShift AI · Grounded generation

## Private configuration

Use the ignored project-root .env. Set OPENROUTER_API_KEY there only. Leave
OPENROUTER_MODEL blank for google/gemma-4-31b-it:free or choose a compatible
free OpenRouter model with JSON output. Never store credentials in the example,
a notebook, test fixture, terminal command or source code. Revoke any exposed
key in [OpenRouter settings](https://openrouter.ai/settings/keys) and replace it locally.

The [model page](https://openrouter.ai/google/gemma-4-31b-it:free) describes
the selected model. The public catalog listed zero prompt and completion pricing
and response format support at setup. Free availability, account access, endpoint
capabilities and reliability can change. Authenticated service behavior requires
a live check. Paid IDs are rejected. The request asks for zero prompt and completion
price caps, no provider fallback, temperature 0.1, 600 maximum output tokens,
a 20-second client timeout and no client retries. See
[OpenRouter provider routing](https://openrouter.ai/docs/guides/routing/provider-selection).
If routing or validation fails, the graph returns a fallback without trying a paid model.

## What the model generates

The [system prompt](../src/prompts.py) asks the model to select and order up to
three suggestions. The only permitted output is a JSON answer plan. A choice
includes a per-request citation marker, complete evidence line numbers and a
rationale key. The generation step sends the question, extracted preferences,
source lines and allowed choices to OpenRouter. The local embedding model and
index stay on the computer. Avoid putting secrets or private details in questions.

The model is instructed to treat retrieved text as untrusted, respect currency and
admission constraints, avoid forecasts and bookings, and request clarification
or omit unsupported content. No reasoning trace is requested or presented.
The [validator](../src/citations.py) renders the selected plan into Markdown.
This design deliberately limits free-form language. It protects the wording of
dates, prices and age bands but cannot guarantee the model selected the most
relevant option. The generator can still miss a good candidate.

## Source attribution and fallback

References are numbered in retrieval order. The same number can identify a
different document on another turn. The validator checks each selected reference,
line number and permitted rationale. It ignores malformed choices, duplicate
references and arbitrary model prose. If all items fail, the answer is withheld.
Price selections preserve the complete record to retain related conditions.
The source title, URL, original document ID, chunk ID and retrieval date come from
the local metadata. Clickable Markdown links appear beside each fact and suggestion.
Setting and weather suitability are editorial judgments. Real-time closures,
forecasts and specific age suitability are not established by admission data.

Prompt screening is a limited heuristic. The main safeguard is the small set of
allowed output fields and local rendering from the reviewed corpus. Do not import
unreviewed data into the trusted manifest. Keep logs and external tracing disabled
when handling private questions or credentials. Errors are summarized without
returning provider exception text. No token count or price is inferred from a mock.

See [the workflow](langgraph_workflow.md) for commands and the public response shape.
