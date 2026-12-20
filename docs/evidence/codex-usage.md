# Codex Usage and Model-Effort Evidence

## Evidence source and scope

A metadata-only inspection was performed on local Windows Codex rollout
files under the user's Codex sessions directory.

- Inspection window: 16–19 December 2026 (UTC session timestamps).
- Matching rollout files in the broader inventory: 24.
- Three selected rollout files were inspected for nested session settings
  and user-request excerpts.
- Matching workspaces:
  - `we-are-starting-a-new-software`
  - `opsdesk-project-progress-report-project-opsdesk`

This is a local metadata inventory, not a complete export of every
Codex interaction or a public CI record. Raw rollout files are not
included because they may contain private prompts, responses, and
other sensitive session data.

## Directly inspected session settings

The following values were read from `thread_settings` in the selected
rollout files. Identifiers and values are preserved exactly as recorded.

| Session date | Recorded model identifier | Reasoning effort | Approval policy |
|---|---|---|---|
| 16 December 2026 | `gpt-6-luna` | `medium` | `on-request` |
| 18 December 2026 | `gpt-6-luna` | `medium` | `on-request` |
| 19 December 2026 | `codex-auto-review` | `low` | `never` |

These values describe the settings recorded in the inspected
`thread_settings_applied` events. They do not establish that the
settings remained unchanged throughout every interaction or that a
particular setting caused a specific implementation result.

The model identifiers are retained exactly as recorded. They are not
renamed or presented as different public model names.

## Broader observed model inventory

The broader metadata inventory contained these model identifiers:

| Recorded model identifier | Observed reasoning effort |
|---|---|
| `gpt-6-luna` | Medium |
| `codex-auto-review` | Low |

This broader inventory aggregates metadata found within matching
rollout files. The three-session table above is the narrower set for
which nested session settings were directly inspected.

## Codex CLI versions observed

- `0.178.0-alpha.5`
- `0.179.0-alpha.5.1`

These are the CLI versions recorded in the inspected sessions.

## Workspace attribution limitation

The matching sessions primarily recorded the original Codex planning
workspace as their working directory. One matching session recorded
the separate OpsDesk progress-report workspace.

The Git repository is located separately at
`/mnt/c/Users/ADMIN/downloads/opsdesk`.

Therefore, this evidence establishes Codex activity associated with
OpsDesk planning, development coordination, and reporting workspaces.
It does not, by itself, prove that every matching session directly
modified files in the Git repository.

## Evidence handling

Only selected metadata and short, sanitised user-request excerpts
were inspected. Raw Codex session files, authentication data, private
conversation content, and session identifiers must not be committed
or published.

## Limitations

- The inventory is limited to matching local rollout files found
  during this inspection.
- Only three selected files received the nested settings inspection.
- Some rollout files did not expose every metadata field uniformly.
- Model identifiers, effort values, and approval policies are reported
  as observed; missing values are not inferred.
- Sanitised excerpts omit or truncate content and are not a complete
  transcript.
- No claim is made that a particular model or effort setting caused
  a specific implementation result.
