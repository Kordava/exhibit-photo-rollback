# Exhibit Photo Rollback

A museum catalog editor can replace exhibit photos in one batch. The synthetic demo updates a vase and a bowl, and checks that a rejected update restores the vase’s old photo and removes the bowl’s new file.

[Run and verify the demo](#run-and-verify-the-demo)

## Run and verify the demo

Verified on Linux with CPython 3.12.3, pip 24.0, and setuptools 80.9.0. The build interpreter needs setuptools 68 or newer.

Start in the checkout root in Bash. Install a wheel into a temporary environment and run the demo from outside the checkout.

```bash
PROJECT="$(pwd)"
RUN_DIR="$(mktemp -d)"
python3.12 -m pip wheel --no-build-isolation --no-deps --wheel-dir "$RUN_DIR" .
python3.12 -m venv "$RUN_DIR/venv"
. "$RUN_DIR/venv/bin/activate"
python -m pip install --no-index --no-deps "$RUN_DIR"/*.whl
cd "$RUN_DIR"
```

```bash
python "$PROJECT/tests/test_cli.py" PhotoTests.test_batch_and_rollback
```

## Engineering decision

A SQLite rollback restores catalog rows but leaves filesystem writes in place. The command records the original bytes for each target, then compensates in reverse order if the database transaction fails. Use one editor at a time through the command. Process crashes between filesystem writes and database commit are outside this demo.

See the [implementation](src/exhibit_photo_rollback.py) and the [regression tests](tests/test_cli.py).

## Run the tests

Run the full suite from the same temporary directory with its environment active.

```bash
python -m unittest discover -s "$PROJECT/tests" -v
```
