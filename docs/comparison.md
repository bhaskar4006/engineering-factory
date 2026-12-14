# Offline comparison with AI Software Factory

[Research appendix](appendix.md) · [Developer quickstart](../README.md)

Two runners had the same blind spot. Once the acceptance test improved, both caught all eight planted faults. In this exercise the useful change was a better description of the outcome.

The comparison measures local verification. It cannot rank model quality or orchestration. Consider Archon when coordinating a queue of independently running jobs becomes the bottleneck.

## One contract, ten implementations

The [greeter](../examples/greeter/src/greeter.py) should substitute “Guest” for an empty or entirely whitespace name and preserve every other name exactly. We wrote two correct changes and six faulty ones. Later, a separate reviewer found two additional plausible errors. We replayed all ten implementations against three versions of the check.

- Unit used the upstream [ordinary CI runner][ci] with the supplied regression suite. Its one test checks “Ada”.
- Unit + probe used that same runner with the independent acceptance script configured as its additional `static` command. This is a controlled configuration for the comparison. Upstream handles full runtime verification separately.
- Pilot called [factory.verify](../factory.py) on trusted fixtures. It requires regressions to pass on both revisions. The acceptance test must fail on the original code for the expected reason, then succeed on the candidate.

Each sequence shows the original check, the Unicode revision and the current preservation check in that order. Passing means only these local checks passed.

| Candidate | Unit | Unit + probe | Pilot |
|---|---|---|---|
| Correct fallback using `strip` for the decision only | Pass | Pass all three | Pass all three |
| Correct fallback using `isspace` and an empty check | Pass | Pass all three | Pass all three |
| Leaves original behavior unchanged | Pass | Stop all three | Stop all three |
| Substitutes only for empty strings | Pass | Stop all three | Stop all three |
| Trims valid names | Pass | Stop all three | Stop all three |
| Recognizes only ASCII whitespace | Pass | Stop all three | Stop all three |
| Always returns the guest greeting | Stop | Stop all three | Stop all three |
| Recognizes ASCII whitespace and U+2003 only | Pass | Pass → Stop → Stop | Pass → Stop → Stop |
| Treats “Anonymous” as a missing name | Pass | Pass → Pass → Stop | Pass → Pass → Stop |
| Treats a single dash as a missing name | Pass | Pass → Pass → Stop | Pass → Pass → Stop |
| Faults caught out of eight | 1 | 5 → 6 → 8 | 5 → 6 → 8 |

Why a passing suite needed another look. The first eight acceptance inputs missed a nonbreaking space. The [second version](../examples/comparison/unicode-probe.txt) covered every Python whitespace character and eight nonblank inputs. It caught all six original faults. A new reviewer then tried a real display name that looked like a placeholder. Both revised runners missed the two new cases. The [current test](../checks/guest.py) checks common missing-value labels, accented and multicodepoint names and every whitespace character as padding around a nonblank name. The [review screen](review.md) also asks about unsupported new equality branches.

On Python 3.12.14 the extended replay produced 90 decisions across ten candidates, three runner configurations and three check versions. These are regression examples used to improve the test. Reserve fresh cases to assess generalization.

## What else ran

On Linux with CPython 3.13.5 and Git 2.47.3, we ran selected tests in disposable source copies as an unprivileged user, with a fresh home, a cleared environment and a process filter denying sockets. The two suites cover different behaviors. Their times are observations from single runs and cannot rank delivery speed.

| Scope | Result | Unittest elapsed |
| --- | --- | --- |
| [Upstream][upstream] launch decisions, ordinary harness, holdout access and four offline resource tests | 29 passed, 1 Windows-only skip, 0 failed | 3.815 s |
| [Pilot contract tests](../tests/test_factory.py) with the original check | 14 passed, 0 failed | 0.594 s |
| Same pilot tests with the revised check | 14 passed, 0 failed | 1.306 s |

The pilot counts describe the original comparison. The current suite includes additional tests, so a fresh run will report more than 14.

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
python3 -I -B examples/comparison/run.py "$upstream" --unicode-only
python3 -I -B examples/comparison/run.py "$upstream"
python3 -B -S -m unittest -v tests.test_factory.Harness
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
| Second probe, expanded Unicode | `7e33382ae395a0991c406d6019ca6ee866a26f4d078c78445fc1f4526468d4a0` |
| Current preservation probe | `9ff3d3883a63e79f4486b2857cbc1a31a8f995446f9b2a07ce6b0640bcc29db3` |
| Extended replay of `factory.py` | `552f05434959925fcb196337ae79651a131575f0cd7d1bd0db9a0d00839668ae` |

[upstream]: https://github.com/coleam00/ai-software-factory/tree/3c696c853f519da20459e91fc52c1112c5d262f8
[ci]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/harness/ci.py

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
