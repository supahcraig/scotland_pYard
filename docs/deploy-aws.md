# Running Psychland Yard in AWS

For a game night away from the home network, `deploy/` holds Terraform that runs the game on one small EC2
instance in `us-east-2` with a fixed public address. The box clones the public GitHub repository itself on first
boot, so no code or credentials leave your laptop; Terraform only builds the infrastructure.

## What you need

- An AWS account and the AWS CLI signed in, for example with `aws sso login --profile <profile>`.
- Terraform 1.5 or newer.
- `jq`, which `redeploy.sh` uses to read Systems Manager output.

Every command below runs from the `deploy/` folder with `AWS_PROFILE` set to your profile (or pass `-var
profile=...`).

## First launch

The box runs whatever `git_ref` (default `main`) holds on GitHub at the moment it boots, so push first.

```
aws sso login --profile sandbox          # or whatever your profile is called
cd deploy
cp terraform.tfvars.example terraform.tfvars   # set alert_email; narrow allowed_cidrs if you like
AWS_PROFILE=sandbox terraform init
AWS_PROFILE=sandbox terraform apply
```

`apply` prints the `url`; the game is answering about two minutes after it finishes (the first boot installs
Python and clones the repository, about four and a half minutes on a `t3.micro`). Point a TV at `<url>/tv` and the
phones at the QR code as usual. Terraform state, `terraform.tfvars` and `.terraform/` stay in `deploy/` and are
git-ignored.

### Variables

| Variable | Default | Meaning |
|---|---|---|
| `alert_email` | `""` | Where the budget and outbound-traffic alarms go; empty for none. Confirm the SNS subscription email once. |
| `monthly_budget_usd` | 15 | Budget that emails at 80% actual and 100% forecast. It is account-wide, not filtered to this box. |
| `git_ref` | `main` | Branch, tag or commit the box runs. |
| `allowed_cidrs` | `["0.0.0.0/0"]` | Who may reach the game port. Narrow it to one house's address when you can. |
| `instance_type` | `t3.micro` | `t3.nano` is enough too; the server idles at 50 MB. |
| `game_port` | 80 | The port the game answers on. |
| `region`, `profile`, `name`, `architecture`, `repo_url` | see `variables.tf` | Rarely changed. |

## What you get, and why it is safe to leave open

- A `t3.micro` on Amazon Linux 2023 with standard CPU credits, an encrypted disk and IMDSv2 only.
- A security group that opens only the game port to `allowed_cidrs`. No SSH. If you ever need a shell:
  `aws ssm start-session --target <instance_id>`.
- An instance role that can talk to Systems Manager and nothing else, so even a compromised box cannot create AWS
  resources. The app runs as an unprivileged user with the debugger off, and security updates apply themselves.
- With `alert_email` set: the monthly budget above, and an alarm if more than 5 GB an hour leaves the box.
- `ignore_changes = [ami]`, so a routine `apply` never replaces the box under you; a new image is an explicit
  `-replace`.

## Day to day

- **New code**: push to GitHub, then `./redeploy.sh` (or `./redeploy.sh <branch-or-commit>`) pulls it onto the
  running box and restarts the game over Systems Manager. Or rebuild the box from the branch tip with
  `terraform apply -replace=aws_instance.game`; the address stays.
- **Between game nights**: `./power.sh stop`. A stopped instance costs only its address, about $3.60 a month;
  running, the whole thing is roughly $10. `./power.sh start` brings it back at the same URL;
  `./power.sh status` says which it is.
- **Looking at the log**: the game's own log is `/var/log/scotland_pyard/server.log` on the box; Socket.IO's connection
  log (`GAME_SOCKET_LOG=1` in `/etc/scotland_pyard.env`) goes to the systemd journal, readable over Systems
  Manager with `journalctl -u scotland_pyard --since "10 min ago"`.
- **Done with it**: `terraform destroy` removes everything, address included.

The design and its reasoning are in [superpowers/specs/2026-12-26-aws-deploy-design.md](superpowers/specs/2026-12-26-aws-deploy-design.md).
