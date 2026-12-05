# change-impact-matrix

[![ci](https://github.com/andrew-myers-collab/change-impact-matrix/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/change-impact-matrix/actions/workflows/ci.yml)

## Problem

An engineering change to one part or document can reach drawings, procedures, validations, labels, and stock in many places. An impact assessment done from memory misses some of them. This tool starts from the changed parts or documents, walks the bill of material (BOM) upward and a link register outward, and prints an impact matrix. Each row shows one affected object, the path that reaches it from a changed object, and the action type that a person must assess. It uses the Python standard library only.

## Quick start

Python 3.10 or later. No install step.

```
python tools/gen_samples.py
python -m change_impact impact --data samples/register --change samples/changes/ecr_part.json
python -m change_impact impact --data samples/register --change samples/changes/ecr_part.json --format md --out impact.md
python -m change_impact check --data samples/register
python -m change_impact neighbors --data samples/register --id DEMO-3001
python -m change_impact actions
python -m unittest discover -s tests -t .
```

Commands and exit codes:

| Command | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `impact --data DIR --change FILE.json [--max-depth 3] [--include-obsolete] [--format text\|csv\|json\|md] [--out FILE]` | matrix, no warning or error finding | matrix, at least one warning or error finding | input error or CIM001 |
| `check --data DIR [--format text\|json]` | no warning or error finding | at least one | input error |
| `neighbors --data DIR --id ID` | printed | - | unknown ID |
| `actions` | printed | - | - |

## Input files

All files are CSV, UTF-8, with a header row. Extra columns are ignored. A missing required column gives exit 2 with the file and column name. IDs are trimmed and case-sensitive.

| File | Columns | Example row |
|---|---|---|
| `objects.csv` | `id,kind,rev,status,title` (kind: item, document, validation, label, process; status: draft, released, obsolete) | `DEMO-3001,item,B,released,Demo bracket` |
| `bom.csv` | `parent,child,qty` (single level) | `DEMO-2001,DEMO-3001,4` |
| `links.csv` | `source,relation,target` | `DOC-DWG-3001,specifies,DEMO-3001` |
| `stock.csv` | `item,location,lot,qty,stock_status` (available, quarantine, wip, in_transit; qty is decimal) | `DEMO-3001,WH-A,LOT-DEMO-01,250,available` |

Change file (JSON). `interchangeable` is required for items and ignored for other kinds. `from_rev` is compared with the register rev (CIM002).

```json
{"change_id": "ECR-DEMO-001", "title": "Thicker bracket",
 "changed": [{"id": "DEMO-3001", "from_rev": "B", "to_rev": "C", "interchangeable": false}]}
```

## Relation vocabulary

The list is fixed. Any other relation, an unknown ID, or a wrong source or target kind gives CIM003, and the link is not used in the walk.

| Relation | Source kind | Target kind | Walk direction |
|---|---|---|---|
| `specifies` | document | item, process, label | target affected -> source reached |
| `verifies` | validation | item, process, document | target affected -> source reached |
| `labels` | label | item | target affected -> source reached |
| `uses` | process | item | target affected -> source reached |
| `produces` | process | item | target affected -> source reached |
| `references` | document | document | only from a changed document to the documents that reference it |

## How the walk works

1. Seeds are the `changed` entries. An unknown ID gives CIM001 and exit 2.
2. Where-used (items only). The walk goes up the BOM, breadth-first, in sorted ID order.
   - Not interchangeable: every ancestor is affected (`where-used`), up to the roots.
   - Interchangeable: only the direct parents are affected (`where-used-interchangeable`), then the walk stops.
   - A BOM cycle stops the walk at the repeated node and gives CIM004.
3. Link walk. It starts from the seeds and all where-used items (depth 0). An object is reached through a link whose target is already affected. Each link hop adds one to the depth. The walk stops at `--max-depth` (default 3). Each object appears once, at its smallest depth. On a tie, the path that is first in sorted order is kept.
4. Obsolete objects are not rows and are not walked through. CIM005 counts them, unless you use `--include-obsolete`.

A small drawing of the sample change (`<rel-` means "is the target of a `rel` link from"):

```
           DEMO-1000  <labels-     LBL-1000  <specifies- DOC-SPEC-011
               ^      <specifies-  DOC-DWG-1000, DOC-WI-030
              bom
               |
           DEMO-2001  <produces-   PROC-ASSY-01  <specifies- DOC-WI-020
               ^      <specifies-  DOC-DWG-2001   <verifies-  VAL-OQ-01
              bom
               |
changed -> DEMO-3001  <specifies-  DOC-DWG-3001
                      <uses-       PROC-ASSY-01 (already reached, depth 1)
   depth:      0                   1                          2
```

Rows are sorted by depth, then kind (item, process, document, label, validation), then ID. The text output groups rows by depth.

## Action table

Printed by `python -m change_impact actions`:

```
kind        reason                      action
item        seed                        change
item        where-used                  revise-assess
item        where-used-interchangeable  review
document    specifies                   review-update
document    references                  review-update
label       labels                      review-artwork
validation  verifies                    assess-revalidation
process     uses                        assess-process
process     produces                    assess-process
any         seed                        change
```

The last row covers a changed document, label, process, or validation.

## Finding codes

| Code | Severity | Meaning |
|---|---|---|
| CIM001 | error | Changed ID is not in the register (exit 2). |
| CIM002 | warning | `from_rev` in the change file differs from the register rev. |
| CIM003 | error | Link with unknown relation, unknown object ID, or a source or target kind that the relation does not allow. |
| CIM004 | warning | BOM cycle (path shown, child > parent). |
| CIM005 | info | Obsolete objects reached and not listed. |
| CIM006 | warning | Affected item with no `specifies` link (no controlling document). |
| CIM007 | warning | Affected released item that is a BOM root and has no `labels` link. |
| CIM008 | warning | Affected item with no `verifies` link while a BOM sibling has one. |
| CIM009 | warning | BOM line with an unknown item. |
| CIM010 | info | Object with no link and no BOM line. |

`check` reports CIM003, CIM004, CIM009, and CIM010. `impact` reports these too, plus the result findings.

## Sample output

`python -m change_impact impact --data samples/register --change samples/changes/ecr_part.json` (exit code 1 because of the planted findings):

```
Change ECR-DEMO-001: Thicker bracket
  changed: DEMO-3001 (item) rev B -> C, interchangeable: no
  max depth: 3

Impact matrix
-- depth 0 --
DEMO-1000    item        A  released  revise-assess     via DEMO-3001 <bom- DEMO-2001 <bom- DEMO-1000   depth 0
DEMO-2001    item        A  released  revise-assess     via DEMO-3001 <bom- DEMO-2001   depth 0
DEMO-3001    item        B  released  change            via DEMO-3001   depth 0
-- depth 1 --
PROC-ASSY-01 process     A  released  assess-process    via DEMO-3001 <bom- DEMO-2001 <produces- PROC-ASSY-01   depth 1
DOC-DWG-1000 document    A  released  review-update     via DEMO-3001 <bom- DEMO-2001 <bom- DEMO-1000 <specifies- DOC-DWG-1000   depth 1
DOC-DWG-2001 document    A  released  review-update     via DEMO-3001 <bom- DEMO-2001 <specifies- DOC-DWG-2001   depth 1
DOC-DWG-3001 document    B  released  review-update     via DEMO-3001 <specifies- DOC-DWG-3001   depth 1
DOC-WI-030   document    A  released  review-update     via DEMO-3001 <bom- DEMO-2001 <bom- DEMO-1000 <specifies- DOC-WI-030   depth 1
LBL-1000     label       A  released  review-artwork    via DEMO-3001 <bom- DEMO-2001 <bom- DEMO-1000 <labels- LBL-1000   depth 1
-- depth 2 --
DOC-SPEC-011 document    A  released  review-update     via DEMO-3001 <bom- DEMO-2001 <bom- DEMO-1000 <labels- LBL-1000 <specifies- DOC-SPEC-011   depth 2
DOC-WI-020   document    B  released  review-update     via DEMO-3001 <bom- DEMO-2001 <produces- PROC-ASSY-01 <specifies- DOC-WI-020   depth 2
VAL-OQ-01    validation  A  released  assess-revalidation via DEMO-3001 <bom- DEMO-2001 <produces- PROC-ASSY-01 <verifies- VAL-OQ-01   depth 2

Stock of affected items
item           available  quarantine         wip  in_transit  disposition
DEMO-1000             25           2           4          10  to be decided by a person
DEMO-2001             30           5          12          20  to be decided by a person
DEMO-3001          370.5          40          64         500  to be decided by a person

Findings
CIM003 error   DOC-WI-099       link DOC-WI-099 specifies DEMO-9999: unknown object ID DEMO-9999
CIM005 info    -                1 obsolete object(s) reached and not listed: DOC-DWG-3001-OLD
CIM008 warning DEMO-2001        affected item has no verifies link; sibling DEMO-2002 has one

affected: 12 objects (items 3, documents 6, labels 1, validations 1, processes 1)
This list supports an impact assessment. A person confirms each row.
```

The same change marked interchangeable (`ecr_part_interchangeable.json`) gives 7 rows: `DEMO-2001` (review), `DEMO-3001`, `PROC-ASSY-01`, `DOC-DWG-2001`, `DOC-DWG-3001`, `DOC-WI-020`, `VAL-OQ-01`. `DEMO-1000` and its drawing, work instruction, and label drop out. The test `test_demo_matrix` holds both exact lists.

Other sample files: `ecr_doc.json` changes `DOC-SPEC-010` (reaches `DOC-WI-020` through `references` and `VAL-TMV-02` through `verifies`); `ecr_unknown.json` gives CIM001 and exit 2; `samples/register_cycle/` has one extra BOM line that makes a cycle (CIM004).

## Design notes

- **Why incoming links.** A link records "source depends on target": a drawing specifies a part, a validation verifies a process. When the target changes, the source must be looked at. The reverse is not true: a changed drawing does not by itself change the part in stock. So the walk follows links against their direction.
- **Why `references` only from changed documents.** A document that is only reached (for example, a drawing to review) has not changed yet. If the walk followed every citation from it, the list would grow with documents that cite an unchanged text.
- **Interchangeability rule.** If the new revision is interchangeable (form, fit, and function), the parent must be reviewed, but its own part number does not need to roll, so nothing above it changes. If it is not interchangeable, each parent must be revised, which is a change to its own parent, up to the finished item.
- **Smallest depth.** An object can be reached on many paths. The shortest path is the easiest one for a reviewer to check, and one row per object keeps the list short. A tie keeps the first path in sorted order, so the output is the same on each run.
- **Full path from a seed.** Each path starts at a changed object, so a reviewer can trace each row back to the change.
- **Stock.** The tool sums the quantity per stock status and prints `to be decided by a person`. It does not suggest a disposition.

## Limits

- Out of scope: open orders, work orders, supplier notices; regulatory filing or notification decisions (for example EU MDR 2017/745 Annex IX); risk scoring (ISO 14971:2019 risk evaluation is a separate activity); effectivity dates; approval workflow or signatures; editing any register; ERP or PLM connections; graphical network drawings; stock disposition.
- CIM008 uses BOM siblings only. A process has no BOM parent, so CIM008 does not fire for a process.
- The result is only as good as the register. A missing link gives a missing row. The tool does not claim that the list is complete, and it does not decide that a change meets any regulation.
- Object kinds follow ISO 13485:2016 clauses 7.3.9 and 7.5.6 and 21 CFR Part 820 (QMSR, effective 2 February 2026) as context only.

All data is synthetic. IDs such as `DEMO-3001` and `DOC-WI-020` are invented for this demo.
