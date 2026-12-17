---
document_id: KB-EXCEL-001
revision: 1
title: "Excel will not open or one workbook fails"
category: software
platform: "Windows 11"
status: active
synthetic: true
---

# Excel will not open or one workbook fails

## When to use this guide

Use this when Excel freezes at startup, closes immediately, or fails to open a particular spreadsheet. Preserve unsaved edits. Do not force Excel to close.

## What to do

1. Open Excel from Start without using a recent file. Try a blank workbook.
2. If a blank workbook works, try another workbook you already have permission to read. If only the original fails, check the sharing link and ask the owner to confirm your access. Leave the original unchanged.
3. If Excel itself will not launch, and your device permits it, press Windows + R, enter `excel /safe` and press Enter once. If this works, report the difference. It does not establish which add-in or setting caused the problem.

## Excel opens in safe mode but closes during normal startup

Save any work created during the test before closing Excel. Tell IT whether the failure occurs before the start screen or only after a workbook loads. If a recent update or add-in change coincided with the problem, mention its timing. Do not uninstall software or disable managed add-ins to test a theory.

## The workbook opens read-only

Read the exact banner. A file that opens without edit access needs a different check from a file that crashes Excel. Confirm whether you are expected to edit the file and whether another approved workbook is editable. If the owner granted viewing access only, request edit access from the owner. Leave document protection intact.

## What to report when Excel stops responding

If a large workbook is still calculating, wait for the current operation to finish before opening more copies. Record whether the freeze happens during opening, calculating, saving or printing. If other workbooks remain responsive, explain that the problem is limited to one file. If edits are unsaved, say so before accepting a restart.

## How to confirm the result

Open Excel normally and try the original task. A blank workbook or a safe-mode launch alone does not confirm recovery.

## When to ask IT

If normal startup fails or the workbook remains inaccessible, report whether other files open, the safe-mode result and the error wording. Omit spreadsheet contents.
