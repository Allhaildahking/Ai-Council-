# AI Council: Product Direction

## Product definition
AI Council is a multi-agent collaboration workspace for people who create, build, research, and operate projects. It is not merely a multi-model chat room.

Models provide reasoning. Connected tools provide capabilities. A central orchestrator coordinates both under user-defined permissions and budgets.

## Who it serves
- Video creators: YouTube planning, research, scripting, voice production, editing workflows, publishing preparation and analytics.
- Developers: repository exploration, issue triage, code changes, tests, reviews, releases and deployments.
- 3D artists and animators: Blender scripting, scene planning, asset pipelines, render preparation and review.
- Designers and marketers: design briefs, brand assets, campaign planning, content production and distribution.
- Researchers and operators: source gathering, document processing, spreadsheets, reports and repeatable workflows.

## Integrations are first-class
Build an integration framework rather than hardcoding one-off tool calls into agents.

Initial integration categories:
- Code and hosting: GitHub, GitLab, Render, Vercel, Netlify.
- Creator production: ElevenLabs, Canva, Figma, video editing platforms such as CapCut where an official supported integration/API exists.
- 3D and media: Blender through a local/desktop bridge or controlled scripting interface; media storage and render services.
- Productivity: Google Drive, Docs, Sheets, Calendar, email and project-management systems.
- AI providers: OpenAI-compatible endpoints and native provider adapters for models that require them.

Do not claim an integration is available until its connection and supported actions have been tested. Where a product has no public API or supported connector, offer a clearly labelled local bridge, export/import workflow, or mark it unsupported. Never bypass product security controls.

## Integration architecture
Each integration is a capability server with:
- OAuth/API-key connection flow and encrypted secret storage.
- Explicit scopes and least-privilege permissions.
- Machine-readable tool catalogue with schemas and descriptions.
- Read/write separation and confirmation gates for consequential actions.
- Audit log of who/which agent invoked which tool and what changed.
- Rate limits, retries, timeouts, idempotency and error reporting.
- User-level disconnect, revoke and delete controls.

Use a common tool protocol/adapter layer (MCP-compatible where suitable), while preserving native APIs for functionality that cannot be represented cleanly through a generic protocol.

## Agent collaboration
- User creates a project and chooses its goal.
- Orchestrator builds a plan and assigns work to specialist agents.
- Agents may consult different models and invoke only connected, authorised tools.
- Shared project memory stores approved context, decisions, artefacts and task state.
- Agents exchange structured results, not uncontrolled infinite chat.
- Human checkpoints are required before destructive, external, financial, publishing or production-impacting actions unless the user has explicitly configured a safe automation policy.
- Every task has budgets, timeouts, step limits and a stop control.

## Product surfaces
1. Council room: model discussion, disagreement, evidence and synthesis.
2. Projects: persistent goals, tasks, files, milestones and agent activity.
3. Integrations: connected services, permissions, scopes and health.
4. Workflows: reusable multi-step automations and specialist teams.
5. Activity: transparent action history, approvals, outputs and failures.

## Build strategy
Do not attempt every integration at once. Ship the framework first, then prove it with a small set of real end-to-end workflows:
1. GitHub + Render: inspect repository, propose changes, request approval, commit and deploy.
2. YouTube creator workflow: research and script, generate voice with ElevenLabs, prepare an edit plan and export assets. CapCut automation only where a supported integration is available.
3. Blender workflow: create or modify a scene through a local Blender bridge with explicit file and execution permissions.

Expand to more tools only after the connector framework, permissions, audit trail and failure recovery are reliable.

## Non-negotiable principles
- Never fabricate tool access, model identity, execution or success.
- Never expose API keys to models or the browser; tools receive scoped credentials server-side.
- No silent destructive actions or unapproved public publishing.
- Users own their project data and can disconnect integrations.
- During development, prefer no-cost provider options where practical and never introduce a paid dependency or automatic paid fallback without explicit approval.\n- Defer AI Council subscription tiers, pricing and monetisation until public-release planning.
- A connected account does not imply permission to perform every possible action.
