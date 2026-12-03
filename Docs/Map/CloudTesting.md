# Testing in Unreal from the 2017 MacBook: AWS GPU VM

The MacBook can't run UE 5.8. To test without the Mac mini, rent a Windows GPU instance on AWS and stream its
desktop to the laptop with NICE DCV. Decided 2026-12-03. Prices are rough (us-east-1, late 2026): check the AWS
pricing page before relying on them.

Alternative when the mini is on: stream the mini itself (Parsec or Jump Desktop, plus Tailscale for away from home).
That costs nothing and needs no setup.

## One-time setup

1. **GPU quota (do this first, approval takes hours to days).** Service Quotas -> Amazon EC2 ->
   "Running On-Demand G and VT instances" -> request **8** vCPUs. New accounts start at 0.
   For spot instances, also request "All G and VT Spot Instance Requests".
2. **Region.** us-east-1 is cheapest. sa-east-1 (São Paulo) has lower latency from Brazil, but is pricier. Check
   that it offers g5/g6.
3. **Spending safeguards before anything else.** AWS Budgets -> monthly cost budget ~$30 with an email alert.
4. **Launch the instance.**
   * Type: **g5.2xlarge** (8 vCPU, 32 GB RAM, NVIDIA A10G 24 GB). g5.xlarge has only 16 GB RAM, which is tight
     for the editor with the big areas (Copacabana is 9.2 M triangles).
   * Image: **Windows Server 2022**. Easier: the **NVIDIA RTX Virtual Workstation** Marketplace image, which has
     the drivers preinstalled (small extra hourly fee).
   * Disk: **200 GB gp3** (engine ~60 GB + Content + GeoData + DDC).
   * Security group: TCP **8443** (DCV) and **3389** (RDP, first login only) from **My IP** only.
   * Key pair: create one to decrypt the Administrator password.
5. **Inside the VM** (RDP in the first time):
   * NVIDIA driver (skip if using the RTX Virtual Workstation image): AWS docs, "Install NVIDIA drivers on
     Windows instances", GRID driver from the AWS S3 bucket.
   * **NICE DCV Server** (free on EC2). After that, connect with DCV instead of RDP: RDP doesn't use the GPU.
   * Epic Games Launcher -> **UE 5.8** (same version as the mini).
   * Git for Windows + **git-lfs**, then a **full clone with LFS** (the MacBook clone only has pointer files):
     `git clone <repo> && cd Brasil && git lfs pull`, then `git checkout macbook/centro` (or whichever branch).
   * If the project gets C++ code later: Visual Studio 2022 with the "Game development with C++" workload.
   * Pipeline outputs: either run the GeoPipeline on the VM (Python + `requirements.txt`, the normal wheels work
     on Windows x64) or copy `GeoData/` exports up. The build commands are in `HANDOFF.md` -> Checklist.
6. **On the MacBook:** install the NICE DCV client for macOS. Connect to `https://<public-ip>:8443`.
7. **Optional auto-stop:** CloudWatch alarm on the instance, "CPUUtilization < 5% for 30 min" -> action
   "Stop instance". This catches a forgotten session.

## Each session

1. EC2 console -> Start instance. The **public IP changes on every start** (fine for DCV, just copy the new one).
   If your home IP changed, update the security group's "My IP" rules.
2. Connect with the DCV client. `git pull` (and `git lfs pull`), open the project, test.
3. Write findings in `MacBookSessionNotes.md` as usual.
4. **Stop the instance when done.** Use Stop, not Terminate: Terminate deletes the disk and the setup.

## Cost (rough)

| Item | Cost |
|---|---|
| g5.2xlarge Windows, on-demand | ~$1.50 / hr running |
| g5.xlarge Windows, on-demand | ~$1.20 / hr running |
| 200 GB gp3 disk | ~$16 / month, **also while stopped** |
| Public IPv4 | ~$0.005 / hr while running |
| Data out (streaming) | ~$0.10-0.30 / hr; first 100 GB / month free |
| Spot instances | ~60-70% off, but AWS can reclaim them mid-session (save often) |

Estimate: **~$16 / month + ~$1.50 per hour played.** A forgotten running instance costs ~$1,000 / month, so
keep the budget alert and the auto-stop alarm.

## Tips

* Wired connection or strong 5 GHz Wi-Fi. Latency matters more than bandwidth.
* In DCV, set the display to the MacBook's resolution and use "Best responsiveness" for flying around.
* The 2017 MacBook decodes H.264 / HEVC in hardware, so streaming is light on the laptop.
* When you're done with cloud testing for good: snapshot the disk (cheaper than keeping it), then terminate.
