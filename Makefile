# use the chosen compiler and prefer the project's python.
CXX ?= c++
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

# rebuild the library when the search source changes.
app/search.so: app/search.cpp
	$(CXX) -std=c++17 -O3 -Wall -Wextra -pedantic -shared -fPIC $< -o $@

# build before python tries to load the search engine.
run: app/search.so
	$(PYTHON) -B -m app.ui.window

# keep the long download separate from normal startup.
prepare:
	$(PYTHON) -B -m importer.prepare

# run these commands even if a file has the same name.
.PHONY: run prepare
