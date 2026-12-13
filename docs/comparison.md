# Offline comparison with AI Software Factory

**The same stronger test caught all six deliberately faulty changes in both runners.** Keep the supervised pilot while the teams build reliable acceptance checks. Revisit Archon if managing a queue of independently running jobs becomes the bottleneck. This experiment gives no evidence that one model, reviewer or orchestration system is better.

## One contract, eight implementations

The [greeter](../examples/greeter/src/greeter.py) should substitute “Guest” for an empty or entirely whitespace name and preserve every other name exactly. We hand-wrote two correct changes and six faulty ones, ran each through the same three paths and then repeated the experiment with a stronger test.

- **Unit** used the upstream [ordinary CI runner][ci] with the supplied regression suite. Its one test checks “Ada”.
- **Unit + probe** used that same runner with the independent acceptance script configured as its additional `static` command. This is a controlled configuration for the comparison. Upstream explicitly handles full runtime verification separately.
- **Pilot** called [factory.verify](../factory.py) on trusted fixtures. It checks that the regression passes on both revisions and that acceptance fails on the original code for the expected reason, then succeeds on the candidate. A “pass” below only means these local checks passed.

| Candidate | Unit | Unit + probe, original → revised | Pilot, original → revised |
| --- | --- | --- | --- |
| Correct fallback using `strip` for the decision only | Pass | Pass → Pass | Pass → Pass |
| Correct fallback using `isspace` and an empty check | Pass | Pass → Pass | Pass → Pass |
| Leaves original behavior unchanged | Pass | Stop → Stop | Stop → Stop |
| Substitutes only for empty strings | Pass | Stop → Stop | Stop → Stop |
| Trims valid names | Pass | Stop → Stop | Stop → Stop |
| Recognizes only ASCII whitespace | Pass | Stop → Stop | Stop → Stop |
| Always returns the guest greeting | Stop | Stop → Stop | Stop → Stop |
| Recognizes ASCII whitespace and U+2003 only | Pass | **Pass → Stop** | **Pass → Stop** |
| **Faults caught out of six** | **1** | **5 → 6** | **5 → 6** |

The original eight acceptance inputs missed a plausible error. A hand-maintained list covering ASCII and EM SPACE still lets a NO-BREAK SPACE (U+00A0) through as a name. The [revised check](../checks/guest.py) iterates all 29 single characters for which Python 3.13.5 returns true from `isspace()`, adds empty and mixed cases, and verifies preservation of eight nonblank inputs. We reran all eight candidates. This is a regression demonstration on known cases. Estimate generalization on new tasks reserved before further tuning.

## What else ran

On Linux with CPython 3.13.5 and Git 2.47.3, we ran selected tests in disposable source copies as an unprivileged user, with a fresh home, a cleared environment and a process filter denying sockets. The two suites cover different behaviors. Their times are observations from single runs and cannot rank delivery speed.

| Scope | Result | Unittest elapsed |
| --- | --- | --- |
| [Upstream][upstream] launch decisions, ordinary harness, holdout access and four offline resource tests | 29 passed, 1 Windows-only skip, 0 failed | 3.815 s |
| [Pilot contract tests](../test_factory.py) with the original check | 14 passed, 0 failed | 0.594 s |
| Same pilot tests with the revised check | 14 passed, 0 failed | 1.306 s |

Upstream's fake board exercised occupied slots and abandoned work. Its holdout tests exercised access controls. Pilot tests used simulated GitHub and model calls for stale approvals, review vetoes and draft creation. No installer, running Archon workflow, live agent, remote write, scheduled task, merge, deployment or hosted CI was exercised. The local fixture path bypasses Docker. The comparison does not test containment, review quality, latency, total spend or production readiness.

## Reproduce

Use a trusted copy of this repository and a disposable environment. The retrieval step needs network access. After it completes, use a network-disabled environment with no credentials for the test commands. The [replay script](../examples/comparison/run.py) checks the upstream CI file's SHA-256 before copying it into a temporary directory. It downloads nothing. A mismatched file was also tested and refused.

```bash
upstream="$(mktemp -d)/ai-software-factory"
git clone --no-checkout https://github.com/coleam00/ai-software-factory.git "$upstream"
git -C "$upstream" checkout --detach 3c696c853f519da20459e91fc52c1112c5d262f8
```

From this repository's root, keeping `$upstream` set to the absolute checkout path, run the following commands.

```bash
python3 -I -B examples/comparison/run.py "$upstream" --previous
python3 -I -B examples/comparison/run.py "$upstream"
python3 -B -S -m unittest -v test_factory.Harness
(
  cd "$upstream/bin" || exit 1
  python3 -B -S -m unittest -v \
    test_consumer.LaunchGateTests test_consumer.HarnessTests test_holdout_fence.FenceTests \
    test_runtime_resource.ResourceTests.test_stale_checkout_and_unowned_destination_are_refused \
    test_runtime_resource.ResourceTests.test_only_configured_committed_application_paths_are_materialized \
    test_runtime_resource.ResourceTests.test_invalid_includes_preserve_existing_owned_resource \
    test_runtime_resource.ResourceTests.test_absolute_helper_from_an_old_checkout_is_refused_in_delivering_cwd
)
```

The pilot baseline was local revision `f4f206d6b2352724376ac21d99f54393647b1999`. The second measurement changed only the acceptance script in the tested copy. After adding model usage logging we reran both variants and confirmed the same 48 individual verdicts. These SHA-256 values identify the inputs even when downloading a source archive without Git history.

| Input | SHA-256 |
| --- | --- |
| Upstream `template/harness/ci.py` | `c710b567a7dae1fe1348aefea079e02aa065c988fc4acb76cf69470d978d963e` |
| Baseline `factory.py` | `7b526cb1fee51ed9aae3cab6f0331b90e175531407e531e9ecf8a9c23e51cd8d` |
| Usage logging recheck of `factory.py` | `bfae3d44e3b9ea6f825d48d2957d065d88e658c52cf0e60e9f3663e036f66200` |
| Original probe | `2a16ba9afd2ba358a7612502bf607531da54ff456d4d00a69c265e5197ec3b4b` |
| Revised probe | `7e33382ae395a0991c406d6019ca6ee866a26f4d078c78445fc1f4526468d4a0` |

[upstream]: https://github.com/coleam00/ai-software-factory/tree/3c696c853f519da20459e91fc52c1112c5d262f8
[ci]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/harness/ci.py
