# Granite UI test report

Checkpoint3: passed actual Gradio HTTP UI-event requests. Browser DOM/visual testing was not performed.

| Test | Mode | Backend status | Display matches final backend | History messages |
|---|---|---|---|---:|
| normal | A | verified | True | 2 |
| followup | A | verified | True | 4 |
| unsupported | A | insufficient_evidence | True | 6 |
| mode_B | B | verified | True | 2 |
| server_unavailable | A | unavailable | True | 2 |
| server_recovery | A | verified | True | 2 |

Normal questions, follow-ups, citations, history, reset, A/B selection, unavailable-server error and recovery were exercised. The Granite UI stays available at http://127.0.0.1:7861; Qwen remains independently available at http://127.0.0.1:7860.

Launch: use benchmark/serve_ui.py with a unique --state-dir under benchmark/live_ui/. It owns only its new Granite runtime. Full backend records and exact UI responses are in benchmark\live_ui\20261116T095557Z\ui_tests.
