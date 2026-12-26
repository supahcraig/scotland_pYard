# AWS deploy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `terraform apply` in `deploy/` runs the game on one small EC2 instance with a public IP in us-east-2.
**Architecture:** Terraform provisions the instance, address, security group, SSM role and optional alarms; a user-data script clones the public repo and installs a systemd unit. The app gains a `GAME_DEBUG` switch so it runs with debug off under systemd.
**Tech Stack:** Terraform 1.7, AWS provider 5.x, Amazon Linux 2023, systemd, bash, Python unittest.
**Spec:** docs/superpowers/specs/2026-12-26-aws-deploy-design.md

## Global Constraints
- Region `us-east-2`; no SSH ingress; instance role = `AmazonSSMManagedInstanceCore` only; IMDSv2 required; `cpu_credits = "standard"`; debug off on the box.
- Tests: `/Users/cnelson/sandbox/scotland_pYard/venv/bin/python -m unittest discover -s tests -t .`; Terraform checks run only if `terraform` is on PATH and skip otherwise.

## Review Focus
- `terraform apply` with every variable at its default must plan cleanly (cannot be run here: SSO expired; `validate` is the proxy).
- User data must not leave the Werkzeug debugger on, and must survive a reboot (unit enabled, env file persistent).
- A `git_ref` that is a branch name and one that is a commit hash both check out.
- `allowed_cidrs` narrowed to one address must still let the instance reach GitHub (egress is separate from ingress).
- The app's startup mDNS probe must not run on the box (GAME_HOST set skips it: pinned by an existing test path).

### Task 1: debug switch in the app
**Files:** Modify `app.py` (run block, constants); Test `tests/test_deploy.py`.
- [ ] Test `test_debug_off_by_default_allows_the_dev_server`: `server_options({})` → `{'debug': False, 'allow_unsafe_werkzeug': True}`; `server_options({'GAME_DEBUG': '1'})` → `{'debug': True, 'allow_unsafe_werkzeug': False}`.
- [ ] Run; expect NameError. Implement `server_options(env=os.environ)` in `app.py`; the run block uses it. README dev note.
- [ ] Run; expect PASS. Commit "feat: GAME_DEBUG switch; debug off by default".

### Task 2: Terraform
**Files:** Create `deploy/versions.tf`, `main.tf`, `variables.tf`, `outputs.tf`, `user_data.sh`, `alerts.tf`, `redeploy.sh`, `power.sh`, `terraform.tfvars.example`; Modify `.gitignore`; Test `tests/test_deploy.py`.
- [ ] Tests: `test_user_data_is_valid_bash_and_sets_the_guardrails` (bash -n; contains `X-aws-ec2-metadata-token`, `AmbientCapabilities=CAP_NET_BIND_SERVICE`, `Restart=always`, `git checkout "${git_ref}"`, `dnf-automatic`, no `GAME_DEBUG=1`); `test_terraform_formats_and_validates` (skip without terraform; `terraform fmt -check -recursive`, `terraform init -backend=false -input=false`, `terraform validate`); `test_no_ssh_ingress_and_locked_down_instance` (text: no `from_port = 22`, has `http_tokens = "required"`, `cpu_credits = "standard"`, `AmazonSSMManagedInstanceCore`).
- [ ] Run; expect FAIL (files missing). Write the files. Run; expect PASS. Commit "feat: terraform for one EC2 instance in us-east-2".

### Task 3: README
- [ ] Test `test_readme_covers_the_aws_run`: section "## Running it on AWS" with `aws sso login`, `terraform apply`, `redeploy.sh`, `power.sh`, `terraform destroy`.
- [ ] Run; FAIL. Write the section. PASS. Commit "docs: running it on AWS".
