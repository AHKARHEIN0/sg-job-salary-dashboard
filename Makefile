.PHONY: test collect dashboard build

test:
	python3 -m unittest discover -s collector -v

collect:
	python3 collector/collect.py

dashboard:
	cd dashboard && npm install && npm run dev

build:
	cd dashboard && npm install && npm run build
