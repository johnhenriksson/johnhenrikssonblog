---
title: 'Self-Service VMs on Proxmox VE with vm-portal 0.2'
date: 2026-12-15
description: 'Install vm-portal with Docker, connect Proxmox VE with an API token, build a template with Packer and let users create VMs. Tested with vm-portal 0.2.0.'
tags: [proxmox, packer, terraform, homelab]
---

Every team that runs its own virtualization ends up with the same queue: "can I get a VM?" Someone opens a ticket, an admin clones a template, picks an address from a spreadsheet, pastes in an SSH key and replies two days later. It works, but it doesn't scale, and it isn't much fun for anyone.

[vm-portal](https://vm-portal.com/) removes that queue. It's a small, open-source web portal that runs next to your Proxmox VE cluster or vCenter. Users pick an image, a size and an address, and get a working VM a few minutes later. They never touch the hypervisor. As the admin, you decide what they can build: you define the images, build the templates with Packer, and set the IP pools. The portal does the rest with OpenTofu and keeps a full log of every job.

This guide takes you from nothing to a first VM on Proxmox VE, step by step. It's tested with vm-portal 0.2.0 on Proxmox VE 9.2. vSphere works the same way; I point out the differences where they matter.

{{< hint type=note title="About the screenshots" >}}
The screenshots and the video come from a demo setup with made-up data: example.com names and documentation IP ranges. The pages are the real portal; only the cluster behind them is simulated.
{{< /hint >}}

## Watch it instead

The whole walkthrough is also on YouTube, with narration:

{{< youtube djhnyK5KrfU >}}

## What you need

- **A Linux host with Docker**, close to your cluster. The portal runs as one container. It uses host networking, so the IP scanner sees the LAN and Packer can reach build VMs.
- **Proxmox VE 8 or 9**, and an API token for the portal (step 3).
- **The installer ISO** for the image you want to build, uploaded to an ISO storage on the cluster. In this guide, that's the Debian 13 netinst ISO.
- **An open port range for Debian builds.** The build VM fetches its preseed file from the Docker host over HTTP, on a TCP port between 8000 and 9000 that Packer opens during the build. If a firewall blocks that, the build fails.

## Step 1: Install with Docker Compose

Clone the [vm-portal repository](https://github.com/johnhenriksson/vm-portal) and start it:

```bash
git clone https://github.com/johnhenriksson/vm-portal.git
cd vm-portal
docker compose up -d
docker compose logs portal | grep "setup token"
```

Compose pulls the released image. Its build provenance is signed, so you can check where it came from. On first start, the portal prints a one-time **setup token** to its log. That token makes sure nobody else on your network can claim the admin account before you do.

![A terminal: docker compose up starts the portal, and the log shows the one-time setup token](img/install.png)

## Step 2: Create the admin account

Open `http://<docker-host>:8080`. Paste the setup token, choose the admin's username and a good password (at least 12 characters), and click **Create admin account**.

![The first-run page: setup token, username and password for the admin account](img/setup.png)

A short wizard now walks you through the first backend.

## Step 3: Create a Proxmox API token

The portal never uses a password for Proxmox. It signs in with an API token that has only the permissions it needs. In a shell on a Proxmox VE node:

```bash
pveum user add vmportal@pve
pveum role add VMPortal -privs "VM.Allocate VM.Clone VM.Audit VM.Config.CDROM VM.Config.CPU VM.Config.Disk VM.Config.HWType VM.Config.Memory VM.Config.Network VM.Config.Options VM.PowerMgmt VM.Console VM.GuestAgent.Audit VM.GuestAgent.FileRead Datastore.Audit Datastore.AllocateSpace Datastore.AllocateTemplate Datastore.Allocate SDN.Use Sys.Audit"
pveum acl modify / -user vmportal@pve -role VMPortal
pveum user token add vmportal@pve vmportal        # prints the secret, once
pveum acl modify / -token 'vmportal@pve!vmportal' -role VMPortal
```

Both `acl` lines are needed: a privilege-separated token can't do more than its user, and gets nothing until it has a role of its own. Copy the token secret now; Proxmox shows it only once. On Proxmox VE 8, use `VM.Monitor` instead of the two `VM.GuestAgent` privileges.

![The pveum commands in a shell on a Proxmox node, with the new token's secret](img/proxmox-token.png)

This gives the role on the whole cluster. To narrow it down to specific storages, a bridge, a node and a pool, see the [Proxmox VE section of the documentation](https://vm-portal.com/proxmox/).

## Step 4: Connect Proxmox VE

In the wizard, choose **Proxmox VE** and give the backend a name. Users see that name when they choose where a VM goes.

![The setup wizard asks where VMs should run: VMware vSphere or Proxmox VE](img/setup-backend.png)

Enter the server, the token ID (`vmportal@pve!vmportal`) and the secret. If the node uses Proxmox's own self-signed certificate, paste its SHA-256 fingerprint from the node's **System > Certificates**: the portal never turns certificate checks off. Then click **Connect**.

Once connected, the portal lists what the token can see. Pick the node where templates are built, the storage for VM disks, the ISO storage and the network bridge. A resource pool, a VLAN tag and more nodes for VMs are optional.

![Connected to Proxmox VE: node, VM disk storage, ISO storage, bridge and pool picked from dropdowns](img/setup-placement.png)

## Step 5: IP pool and SSH keys

Give the portal a range of addresses it may hand out, the gateway and the DNS server. Users can then pick a free static address or use DHCP. Add the SSH keys every VM should trust, such as your team's admin key.

![The network step: IP pool start and end, gateway, DNS and the default SSH keys](img/setup-network.png)

That's the setup done. The dashboard is empty: there's nothing to create a VM from yet.

![The empty dashboard: no virtual machines and no templates yet](img/dashboard-empty.png)

## Step 6: Build your first template

Open **Images > Image definitions**. The portal comes with Ubuntu 26.04 and Debian 13 (both with Docker and cloud-init), Rocky Linux 10 (with cloud-init) and Windows Server 2025. Each one is a Packer template that the portal runs for you, and you can add your own.

![The built-in image definitions: Debian, Rocky Linux, Ubuntu and Windows Server](img/image-definitions.png)

Click **Configure** on Debian 13, choose the installer ISO from the cluster's ISO storage, and **Save**.

![The Debian image's settings with the netinst ISO chosen on the cluster's ISO storage](img/image-iso.png)

Now click **Build template**. Packer creates a VM, installs Debian unattended, adds Docker and cloud-init, and turns it into a template. A real build takes ten to fifteen minutes, and you can follow it live. When a newer build succeeds, the portal deletes the oldest templates and keeps as many as you choose.

![The build log: Packer installs Debian, provisions it and converts the VM to a template](img/build-log.png)

If you want to know what Packer does under the hood, my earlier post [Build Ubuntu 24.04 VM on vSphere with Packer](/blog/2025/build-ubuntu-vm-on-vsphere-with-packer/) walks through a build file by hand. The portal runs the same kind of build for you.

## Step 7: Create a VM

This is what your users will do. Click **Create VM**, pick the image and a size, and choose how the VM gets its address. **Find free IPs** checks both the pool and the network, so two VMs never get the same address.

![The end of the create form: hostname app-01, an optional compose.yaml, and the summary with 2 vCPU, 4 GB and the address 198.51.100.20](img/create-vm.png)

Give it a name and click **Create VM**. The portal runs OpenTofu, clones the template and hands the VM its hostname, address and SSH keys through cloud-init. You see every line of the log as it happens.

![The create job's log: OpenTofu clones the template and the VM is ready](img/create-job.png)

## Step 8: Day two

The VM's page has everything after day one:

- **Power**: on, off, restart.
- **Console** in the browser.
- **Resize** CPUs, memory and disk.
- **Start with its host**, so it comes back after a power cut.
- **Notes and an owner**, so everyone knows what runs there and who to ask.

![The VM page: status, address, power menu, console, resize, autostart and notes](img/vm-detail.png)

## Windows Server on Proxmox VE

On Proxmox VE, the portal also builds **Windows Server 2025**. You bring the Windows ISO and the VirtIO drivers ISO. The portal builds the template with an answer file and installs Cloudbase-Init. When users create a Windows VM, they set the Administrator password, and Cloudbase-Init does the rest on first boot. Licensing and activation are yours to handle; the [Windows page](https://vm-portal.com/docs/windows/) explains the details.

![The Windows Server 2025 image settings: the VirtIO drivers ISO, the edition, an optional product key and the language](img/windows-image.png)

![Creating a Windows VM: the Administrator password field](img/create-vm-windows.png)

## Users, HTTPS and backups

- **Users and roles.** Users sign in with their own account. A user sees and manages their own VMs. An admin sees all of them, builds templates and manages the settings. Every change goes to the audit log.

  ![Settings > Users: admins and users](img/users.png)

- **HTTPS.** For anything beyond a lab, put the portal behind a reverse proxy with HTTPS. Then turn on **Settings > Security > HTTPS only** from an HTTPS connection, so the session cookie is never sent in the clear.
- **Backups.** The database and the OpenTofu state are how the portal knows which VM is which, so back them up. Download an encrypted backup or schedule them to a share. You can restore in the browser: the whole portal, or just some VMs.

  ![Settings > Backup: download a backup encrypted with a passphrase, or open one to restore](img/backup.png)

## Upgrading

Take a backup first, then `git pull && docker compose up -d`. The changelog says what changed and whether anything needs your attention.

## Wrapping up

You now have a portal where your users create their own VMs, from templates you control, with addresses that never collide and a log of everything. It's open source under the Apache 2.0 license.

The documentation, the install guide and the source are at [vm-portal.com](https://vm-portal.com/).
