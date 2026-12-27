# Day 48 — TENOR

[![Watch the demo](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo video](media/demo.mp4)**

Start with business_requirements.docx and methodology.md, then open financial_model.xlsx. All 27 CSVs are synthetic reference fixtures and are flat, UTF-8, Python-readable data. Validation worksheet and validation_cases.csv deliberately contain no application results. Use technical_handoff.md and numerical_solver_contract.md for independent implementation. The workbook contains 31 sheets; representative examples, bootstrapping and portfolio aggregates use live Excel formulas, whereas complex reference results are static Python-calculated snapshots. Changing those assumptions requires rerunning the reference script.

Reproduce CSVs: `python -m pip install -r requirements.txt` then `python build_reference.py`. The workbook and BRD source script build_documents.py produces workbook table JSON and DOCX; build_workbooks.mjs requires the OpenAI artifact-tool runtime (not needed to use the Excel files). All workbook table JSON files are included to reproduce workbook content. Keep app acceptance results separate from the reference output.

Read verification.md for completed reference checks and assumptions.md for limitations. Callable OAS is a specification only. No trading recommendations, actual quotes or market performance.
