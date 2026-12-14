# Run the Factory tests

[Start here](../docs/README.md) · [Tool directory](../tools/README.md) · [Verification options](../docs/validation.md)

A change to a skill can affect what an assistant reads. A change to the tracker can affect what a team believes reached production. Start with the test closest to the decision, then run the full suite before relying on the change.

Use Python 3.11+ and Git from the repository root. The default suite uses local fixtures and temporary repositories. [Check the monitoring example](../docs/validation.md#verify-the-monitoring-handoff) for client-specific expectations.

| Purpose | Command |
|---|---|
| Run the full suite | `python3 verify.py` |
| Run on two workers | `python3 verify.py --jobs 2` |
| See each test name and traceback | `python3 -m unittest discover -s tests -t . -v` |
| Check the installer | `python3 -m unittest -v tests.test_agent_setup` |
| Check one feature | `python3 -m unittest -v tests.test_pipeline` |

**Adding a test?** Put it in `tests/test_<feature>.py`. For example, [test_pipeline.py](test_pipeline.py) exercises [tools/pipeline.py](../tools/pipeline.py). Keep fixtures in `examples/` or create temporary files. Use `tests.test_<feature>` as the module name when running one file.

The [worker](suite_worker.py) keeps each module together and checks that both processes saw the same inventory. The suite excludes the separate sample projects in `examples/`. Run their own tests in their project folders.
