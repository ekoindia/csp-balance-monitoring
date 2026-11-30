# CSP Operations Agent tools

The agent's callable capabilities are declared in `autopilot.agent_tools.TOOL_REGISTRY`. Each
entry names the Python implementation, the agents allowed to call it, its data source, access
type, effect, and whether the resulting action needs human approval. `AGENT_PERMISSIONS` is derived
from this registry so the dashboard and the runtime share one permission list.

Agents call tools by registered name through `call_tool()`. Unknown names and permission
violations are rejected before a function runs; when a run is available, denied attempts are
written to the tool-call audit. Passing a Python function remains supported for compatibility,
but only the exact registered callable is accepted.

The staff-only **Operations → Agent tools** page shows the registered inputs, permitted agents,
data source, effect, approval boundary, and invocation/failure counts for the last 30 days. It
does not expose tool results or arguments. `AgentToolCall` records the tool name, time, outcome,
and a short factual summary rather than arbitrary parameter values.

The current registry is deliberately narrow: read tools use canonical CSP services/comparison,
approved memory, or effective knowledge documents. The only CSP-facing write is
`create_message_draft`, which requires an Action Agent run and a persisted VERIFIED finding for
the same task and CSP. It creates a draft only; approval remains with a human. Read-only and
routing agents receive no write capability.
