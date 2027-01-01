# DGKN Code Local 3.0.0 · Enterprise Edition

Use `dgkn -m auto` to choose a local model with tool support, or `dgkn --ops --model auto plan "Add a health check"` for a read-only plan. Explicit model names still work. The package remains `dgkn-code` and the command remains `dgkn`.

- Administrators can bind managed access to real OS accounts and set the Ollama endpoint and Docker image.
- A trusted model digest allows startup on a matching local replica when the primary is unavailable. Partial responses are never replayed.
- English CLI help, all command menu entries, trust and approval controls, dashboard estimates and context preview are available with `DGKN_LANG=en`. Some advanced dialogs and diagnostics still use German.
- Updates can verify the wheel against the release workflow and exact version tag using GitHub CLI. A custom Ed25519 key remains an alternative for separate distribution channels.
- The endurance workflow records availability, answer correctness and process memory separately. Its results are independent of the platform test matrix.

## Installation

Download the wheel from the release and verify it using a current authenticated GitHub CLI. Run these commands in a dedicated Python 3.10+ virtual environment.

```sh
gh attestation verify dgkn_code-3.0.0-py3-none-any.whl --repo dogenc/dgkn-code-local --signer-workflow dogenc/dgkn-code-local/.github/workflows/release.yml --source-ref refs/tags/v3.0.0 --deny-self-hosted-runners
python -m pip install ./dgkn_code-3.0.0-py3-none-any.whl
dgkn --version
```

Only install after successful verification. For an existing 2.5.0 installation use this manual upgrade once. Its older updater expects a separate Ed25519 signature. Check the [operations guide](https://github.com/dogenc/dgkn-code-local/blob/main/docs/OPERATIONS.md) before deployment. Enterprise Edition is the edition name. Each operator remains responsible for OS isolation, access controls and validating workloads on their own hardware.
