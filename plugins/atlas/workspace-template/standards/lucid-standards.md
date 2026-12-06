# Lucid Process Flow Standards

Applies to SDD section 4.1, the SOW/CO Process Overview, and standalone flow requests. Does not apply to one-pagers.

## Structure
| Rule | Standard |
|---|---|
| Lanes | Horizontal swim lanes, 2 to 4. Default to 2 (End User / NetSuite Automation). Add a lane only for a genuinely distinct actor or system (e.g., Integration Middleware) |
| Lane type | Real `AdvancedSwimLaneBlock` containers. Never a plain rectangle standing in for a lane |
| Lane order | Strict causal adjacency: no connector may skip a non-adjacent lane. Reorder or merge lanes if the process bounces back and forth |
| Lane naming | Actor or system name only, no verbs |
| Lane shading | Title bar in Lunar #DFE3E8; body stays white (how FillColor behaves on a real swimlane block) |
| Lane sizing | Sized to the flow, not the page. 40pt margin to the first and last box |
| Box spacing | 60pt between boxes, both horizontally and between rows |
| Direction | Left to right; vertical movement only to cross lanes |
| Terminator | Exactly one, labeled "End Process". Every branch, early exits included, routes into it |

## Shapes
| Shape | Use | Size | Style |
|---|---|---|---|
| Process | Standard step | 160x120pt | White fill, #3A414A border |
| Predefined Process | A documented sub-process (e.g., a native NetSuite flow) | 160x120pt | Same |
| Decision | Branch point | 160x120pt | Same |
| Terminator | Start / End Process | 160x80pt | Same |

## Text and connectors
- Lane labels: 10pt Inter or Calibri. Shape labels: 8pt (drop to 7pt only if 8pt won't fit).
- Labels live inside the shape's own text field, never a floating text box.
- Connectors are elbow style, 12pt rounding, never diagonal. Arrowhead at the target end only. Color #3A414A.
- Decision branches are labeled Yes/No (bold 8pt #333333), attached to the connector itself.

## Verify before export
Re-fetch the saved doc and confirm: real `AdvancedSwimLaneBlock` containers (filter shape details to that class to check), labels embedded in shapes, correct box sizes, a single terminator with no dead-end branch, no non-adjacent lane skips, elbow connectors throughout. Fix anything wrong and re-check before exporting.

## Filing
- Shared "Process Flows" folder, one subfolder per client.
- Document title: `[Client] - [Feature] Process Flow`. Page titles name the scenario ("Current State", "New Solution"), with separate pages for current vs. proposed.
- Export as PNG, embed it at the document's placeholder, and record the Lucid edit link (SDD: Document Control).
