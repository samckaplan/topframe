.PHONY: test bench serve app check install clean

test:
	python3 -m unittest discover -s tests -v

bench:
	python3 -m ai_humanizer bench --repeat 6

serve:
	python3 -m ai_humanizer serve --port 8765

app:
	./packaging/macos/install-app.sh

install:
	python3 -m pip install --user .

check: test bench

clean:
	rm -rf build dist *.egg-info
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +