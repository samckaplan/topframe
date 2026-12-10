.PHONY: test bench check install clean

test:
	python3 -m unittest discover -s tests -v

bench:
	python3 -m topframe bench --repeat 6

install:
	python3 -m pip install --user .

check: test bench

clean:
	rm -rf build dist *.egg-info
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +