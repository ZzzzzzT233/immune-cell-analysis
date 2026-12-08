# Usage: make setup && make pipeline && make dashboard
#
# PYTHON can be overridden, e.g. `make pipeline PYTHON=.venv/bin/python`.
PYTHON ?= python
PORT ?= 8501

.PHONY: setup pipeline dashboard test

# Install all dependencies.
setup:
	$(PYTHON) -m pip install -r requirements.txt

# Run the whole pipeline: build the database, then run the analysis.
pipeline:
	$(PYTHON) load_data.py
	$(PYTHON) analysis.py

# Start the dashboard. Headless and bound to 0.0.0.0 so that GitHub
# Codespaces can forward the port.
dashboard:
	$(PYTHON) -m streamlit run dashboard.py --server.headless true --server.address 0.0.0.0 --server.port $(PORT)

test:
	$(PYTHON) -m pytest
