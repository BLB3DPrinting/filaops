"""Test set and scoring harness for the read-only query assistant.

Stage 1 of docs/kickoffs/2026-12-14-read-only-assistant-test-set.md. The
question set is ``questions.json``; the scorer and command line are in
``harness.py``. Nothing here reads or writes the database: answers come from an
answerer (reference, replayed transcript, or a plugged-in mode).
"""
