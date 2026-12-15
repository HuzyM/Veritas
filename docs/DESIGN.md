## Accessibility checks, 14 December 2026

Tab first reaches Skip to main content. Enter moves focus without replacing the current case URL. The mobile drawer makes the covered workspace inert. Escape returns focus to its toggle. The toggle reflects sidebar visibility on both sides of the 820 px breakpoint. Shared muted text and focus styles were adjusted without changing the layout. Rebuild with node prototype/build.cjs, then compare both standalone copies.

Run node --test prototype/*.test.cjs, node prototype/check.cjs and node prototype/workspace-smoke.cjs. Open the generated responsive-check.html and workspace-smoke.html locally. Verify no failures, both breakpoint transitions and 16 desktop passes. The narrow harness now uses 320 and 768 CSS px. Native zoom and accessibility tree checks passed in a disposable Edge profile. Manual screen-reader review remains separate.

## Owner decision, 13 December 2026

Huzy approved the current interactive frontend as the baseline, with future refinements allowed. Row shortcuts must affect the focused case. After a priority change, preserve the originating control when available and keep list-level navigation available for keyboard users. Full accessibility review remains pending.

# Investigation workspace | approved visual direction

Current prototype uses compact charcoal navigation, an evidence document and properties inspector. Lavender marks the review action, red and green mark diff states alongside symbols. Select a test amount to inspect paired attempts. The trace opens separately with playback, scrubbing and step selection. Below 1091 px the inspector becomes a dialog with direct review and trace actions on the page. At 820 px or less the sidebar becomes a drawer. Both light and dark palettes use system sans and monospace code. Reduced motion suppresses entrance effects.

Commands use Ctrl/Cmd K, / opens quick search, J/K navigate, Space previews a list item and Enter opens it. Keys are scoped away from text input. Comments, properties and local decisions are per case and reset on reload. The computed verdict is read-only. No server integration.

## Review interactions in the current build

Investigations has a collapsible list, verdict filter and compact or comfortable rows. Right-click a row or use its actions menu. Menus fit inside the viewport. Right Arrow enters the priority submenu and Left Arrow returns. P, A and L open searchable priority, assignee and label choices. In the priority picker, 0 clears the priority and 1 through 4 select Urgent, High, Medium and Low. The label and priority describe triage. Neither changes the evidence.

Inbox pairs a queue with a summary and rule, stacking the panes at 720 px and below. Open the finding for the full comparison. The navigation divider spans 196 to 360 px and the properties divider spans 230 to 380 px. Drag or focus and use arrow keys. Moving to another finding resets the evidence scroll position. Space on a group heading stays with that control. Copied local references include only the filename and finding fragment. Recipients need their own copy of the HTML.

## Earlier storyboard and wider acceptance targets
Start on a compact repository and PR list with current revision, review state and last run. Open a run directly by link. Group findings by evidence class. Keep impact independent from certainty. Make the requirement and comparison visible before tool activity.

## Prototype storyboard
1. Header shows repository, PR, base → head, freshness, elapsed time and Cancel. Desktop uses a 280 px findings rail, flexible evidence pane and collapsible activity drawer.
2. Fictional R7 example from README. Selected claim reads “Delivery charged at the inclusive threshold.” Show changed operator, rule revision, same 5,000-cent input, expected free delivery, base and head observations, repeat counts and links to test data, environment and coverage. Mark all prototype data illustrative.
3. Toggle the requirement away. Keep outcomes visible, change the badge to Potential and explain what evidence is missing. A conflicting rule or unstable result shows Inconclusive. With an approved new rule show a refuted hypothesis in activity.
4. Drawer groups active role, assignment, tool, result, retry, time, tokens and estimated spend. Show redacted logs on demand. Local acknowledge and dismiss require a reason. Never expose private reasoning. Stale run links to latest and disables outdated actions.
5. Include sign-in, no authorized repo, queued, disconnected/reconnecting, cancelled, execution unavailable, permission revoked, expired artifact, failed retry and completed with zero findings. A partial review always lists omitted checks. Defer separate agent, analytics and remediation screens.

## Tokens and acceptance
System sans 14/20 body, 20/28 heading, monospace 13/20 code. Spacing 4, 8, 12, 16, 24, 32 px. Light canvas #F8FAFC, surface #FFFFFF, ink #172033, accent #1754BF. Dark canvas #10141B, surface #191F29, ink #E8EDF5, accent #94BBFF. Use text plus icon for status. Visible focus, skip link, semantic tables, polite live updates, reduced motion. Below 900 px stack list and detail with focus restoration, contain horizontal scrolling to code and switch to unified diff. Test keyboard, 320 px reflow, 200% zoom and WCAG 2.2 AA contrast in both themes. Verify in prototype before accepting tokens.

Owner reviews a clickable mock before substantial frontend work. Ask reviewers to locate the requirement, identify stale evidence, explain a downgrade and cancel a run without help.

## React integration
The same-origin client keeps the compact evidence document and inspector. At narrow widths the inspector moves into the document. Use J and K on investigation links, Enter to open, T for recorded progress, Ctrl or Command K for search and Escape to return from a dialog. Local activity persists across reloads within the workspace. No simulated agent trace appears in the connected client.

## Reading the shipping sample
The preview labels the staging build separately from the two test files. The original and proposed columns track line numbers in base.py and head.py respectively. The two files are local snapshots with no branch metadata. The receipt for synthetic PR #1 is a separate demonstration with no file content. R7-v1 means shipping requirement 7, version 1. It includes $50. Version 2 excludes $50. Keep IDs and file fingerprints in the expandable test details and JSON.
