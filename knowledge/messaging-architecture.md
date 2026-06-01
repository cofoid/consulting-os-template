# Messaging Architecture

## Summary

{user} has multiple email accounts managed through different MCP servers. Each MCP is bound to exactly one account — using the wrong MCP reads/sends from the wrong mailbox. Three skills layer on top: message-hub for cross-account triage, gmail-manager for deep single-account ops on {org}.com, and drafting-correspondence for reply templates.

## Decisions

- **2026-03-16**: Primary account ({email}@{org}.com) uses `hardened-workspace` MCP (`mcp__hardened-workspace__*` tools). This MCP creates drafts only — it cannot send directly.
- **2026-03-16**: {workspace} account ({email}@{workspace}.com) uses `claude_ai_Gmail` MCP (`mcp__claude_ai_Gmail__*` tools). Only used when explicitly working in {workspace} context.

## Architecture

```
message-hub (cross-account triage)
├── gmail-manager ({org}.com deep ops) → hardened-workspace MCP
├── claude_ai_Gmail MCP ({workspace}.com)     → direct queries
└── Slack ({workspace} workspace)             → flags for manual check

gmail-manager (single-account: {org}.com)
├── search, label, compose, organize
└── calls drafting-correspondence for templates

drafting-correspondence (reply/outbound templates)
└── called by message-hub and gmail-manager
```

All email drafting applies `/writing-style` for tone consistency.

## Gotchas

- The hardened-workspace MCP sometimes fails with "Port 8000 is already in use" — a stale MCP server process is blocking the OAuth callback. Fix: `lsof -i :8000`, kill the stale process, retry.
- Never default to `claude_ai_Gmail` when `hardened-workspace` isn't available — flag the issue instead. Using the wrong MCP silently operates on the wrong mailbox.
- The `claude_ai_Gmail` MCP description says "Gmail" generically but it's wired to {workspace}.com specifically. The name is misleading.
- When checking if an action item is already done, search sent mail first (feedback from {user} — avoids flagging completed items as outstanding).
