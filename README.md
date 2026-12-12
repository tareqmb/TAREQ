# Rankings Expert

A multi-agent assistant for university rankings offices. It checks the data a university sends to QS and THE, measures where the most points are still available, proposes a plan, and waits for a person to approve each action before it writes a report.

## Agents

| Agent | What it does | Model or rules |
|---|---|---|
| Main Agent | Reads the goal, picks the rankings and cost limit, refuses rankings it does not support yet, ranks the actions | Gemini, with a rule fallback |
| Data Quality Agent | Checks the raw data with the template rules C1 to C5 and logical checks L1 to L6 | Rules |
| QS Agent, THE Agent | Derive the ratios each ranking uses and the points still available per indicator or pillar | Rules and published weights |
| Risk Agent | Lists what could go wrong at submission | Rules |
| Human reviewer | Approves or rejects every action | Person |
| Report Agent | Writes a short English and Arabic summary from approved actions only; any number not found in the facts is rejected and the summary falls back to fixed text | Gemini, with a number check |

Every step is written to an execution log that can be downloaded with the report.

## Scope

Supported: QS World University Rankings 2027 and THE World University Rankings 2027. Weights are taken from the official methodology pages listed in `rex/methodology.py`.
Planned: ARWU, U.S. News, Webometrics, Arab University Rankings. A request for these is logged as declined.
The app does not predict ranks. It works on published scores, weights and the data template.

## Data

`data/demo_university.xlsx` is a fictional university built on the data collection template v1.1. Five problems are planted on purpose (see `scripts/make_demo.py`). Do not upload real institutional data to a public deployment.

## Evaluation

`python -I scripts/evaluate.py 300` plants three random errors in 300 copies of a clean data set and measures what the Data Quality Agent catches. Results are saved in `data/evaluation.json`. One error type, a believable wrong figure, is outside the rules on purpose to show what a person must still check.

## Run

```
pip install -r requirements.txt
streamlit run app.py
```

Set `GEMINI_API_KEY` in Streamlit secrets to use the model. Without it the app runs on rules only and says so in the log.

## Files in this repository

The data template itself is not published here. `data/demo_university.xlsx` keeps only the two sheets the app reads, filled with fictional values.
