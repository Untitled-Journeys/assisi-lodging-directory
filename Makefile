# Assisi lodging directory — pipeline targets. Run from the project root.
PY := python3 -I
.PHONY: help site dist fetch enrich photos photos-retry build validate test report fora-login fora-refresh all

help:            ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/ —/'

site: validate   ## check content/ and build the guest page into site/index.html
	$(PY) src/build_site.py

dist: site       ## the files a host serves: page, stylesheet, noindex header
	rm -rf dist && mkdir dist && cp site/index.html site/uj-design-system-v1_1_0.css site/_headers dist/
	if [ -d site/photos ]; then cp -r site/photos dist/; fi

fetch:           ## build inventory from raw/ (download the register first; see docs/RUNBOOK.md)
	$(PY) src/build_inventory.py

enrich: fetch    ## routed drive times (OSRM) then rebuild
	$(PY) src/route_times.py
	$(PY) src/build_inventory.py

photos:          ## official-site photos (HTTP pass), then rebuild photo counts
	$(PY) src/fetch_photos.py
	$(PY) src/build_inventory.py

photos-retry:    ## browser retry for failed photo sites, then rebuild
	node src/fetch_photos_browser.js
	$(PY) src/build_inventory.py

build: fetch     ## alias

validate:        ## schema, provenance and privacy checks on data/public
	$(PY) src/validate.py

test:            ## unit tests (includes validate)
	$(PY) -m unittest discover -s tests -v

report: validate ## coverage numbers for REPORT.md
	$(PY) src/coverage.py

fora-login:      ## open headed Chrome (dedicated profile/) for Mikkoh to sign in
	node src/fora_refresh.js --login

fora-refresh:    ## read-only Fora refresh -> data/private/snapshots/
	node src/fora_refresh.js

all: enrich validate test report
