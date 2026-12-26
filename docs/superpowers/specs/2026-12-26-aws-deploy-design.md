# Running the game on AWS — design

**Intent.** Game nights away from the home LAN: one small EC2 instance in us-east-2 with a public address, brought up and torn down with Terraform. The user's words: "im gonna need some terraform to deploy this to EC2 with a public IP, us-east-2. Shouldn't need a big instance to run this." … "we will need to have it wide open on whatever port it runs on." … "The next run i want to run in AWS via terraform."

**Goals.** `terraform apply` from a laptop with an SSO login produces a running game at `http://<ip>` in a couple of minutes. Redeploying a new commit is one command. Spend is bounded and alarmed. Nothing on the instance can create AWS resources.

**Non-goals.** No domain name or TLS (http on a bare IP; a DNS record can be added by hand later). No CI pipeline. No multi-instance or load balancer. No Docker on the box.

**Anti-goals.** The Werkzeug debugger reachable from the internet (remote code execution). An instance role that could launch instances or touch billing. Unlimited CPU credits.

**Constraints.** Region us-east-2, AWS CLI profile `sandbox` via SSO (the user runs `aws sso login` and `terraform apply`; Claude cannot). The repo is public on GitHub (`supahcraig/scotland_pYard`), so the instance clones it with no credentials. Flask-SocketIO refuses its Werkzeug server with no terminal attached unless told the risk is accepted.

**Approaches.**
1. *Git clone in user data + systemd* (chosen): no registry, no build step, the instance pulls the branch it is told to. Redeploy = `git pull` over SSM or replace the instance.
2. *Docker image in ECR*: a build and push step and a registry for no gain at this size.
3. *Lightsail / App Runner*: fewer knobs but websockets and a fixed public IP are awkward on App Runner, and Lightsail is not where the user's other infrastructure lives.

**The design.**
- `deploy/` holds the Terraform: one instance (`instance_type` variable, default `t3.micro`, `cpu_credits = "standard"`), Amazon Linux 2023, gp3 root volume, IMDSv2 required, an Elastic IP, a security group opening `game_port` (default 80) to `allowed_cidrs` (default everywhere) and nothing else, no SSH key, an instance profile with only `AmazonSSMManagedInstanceCore`. Default VPC and a default subnet.
- User data (first boot): install git, Python 3.11 and `dnf-automatic` (security updates on); create an unprivileged `game` user; clone the repo to `/opt/scotland_pyard` at `git_ref` (default `main`); venv + `pip install -r requirements.txt`; read the public IP from IMDSv2 into `/etc/scotland_pyard.env` as `GAME_HOST`, with `PORT` and `GAME_LOG=/var/log/scotland_pyard/server.log`; a systemd unit with `Restart=always` and `AmbientCapabilities=CAP_NET_BIND_SERVICE` so an unprivileged process binds port 80.
- Guardrails when `alert_email` is set: an AWS Budget emailing at `monthly_budget_usd` (default 15), and a CloudWatch alarm on `NetworkOut` through an SNS topic to the same address.
- Outputs: `public_ip`, `url`, `instance_id`.
- Scripts: `deploy/redeploy.sh` (SSM Run Command: `git pull`, `pip install`, `systemctl restart`), `deploy/power.sh stop|start` (stopped instances cost only the address). Replacing the instance (`terraform apply -replace=aws_instance.game`) rebuilds from the branch tip; the address stays.
- App: `GAME_DEBUG=1` turns the reloader and debugger on; off by default. With debug off the server passes `allow_unsafe_werkzeug=True`, so systemd (no terminal) can start it and the local pty wrapper is no longer needed. Werkzeug's threaded server with simple-websocket is the server in both places: it carried every game so far, and it keeps local and AWS identical. (The earlier thought of adding eventlet is dropped: it would change the async model under the background tasks and local dev for no need at this load.)
- README: a "Running it on AWS" section: login, apply, the URL, redeploy, stop/start, destroy, cost.

**Decided by the builder.** Architecture follows `instance_type` through an `architecture` variable (`x86_64` default; `arm64` for t4g). The lock file is committed. State is local (`deploy/*.tfstate`, git-ignored).
