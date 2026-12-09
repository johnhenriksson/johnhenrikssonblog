---
title: 'ONTAP Ransomware Protection (ARP): Set Up, Test, Recover, Tune'
date: 2026-12-09
description: 'Set up ONTAP Autonomous Ransomware Protection with locked snapshots, run a safe test attack, recover the data and tune false positives. Tested on ONTAP 9.19.1.'
tags: [netapp, ontap, security]
---

*A practical guide to Autonomous Ransomware Protection (ARP) for ONTAP admins. Every command and output in this guide was run
on ONTAP 9.19.1 in my homelab (ONTAP Select). There's a [video of the whole walkthrough](https://youtu.be/ntY4TiMmqvQ) on YouTube.*

{{< youtube ntY4TiMmqvQ >}}

**What you'll do**

1. Understand what ARP watches, and what it doesn't do
2. Check the prerequisites
3. Turn ARP on: one volume, many volumes, the default for new volumes, System Manager
4. Build a snapshot schedule with locked snapshots (the part that gets your data back)
5. Protect ARP itself with multi-admin verification
6. Run a safe test attack and verify what ONTAP found
7. Recover: pick the clean snapshot, restore files or the whole volume
8. Handle false positives and tune detection
9. Troubleshoot the errors you'll actually see
10. Check every volume, every day

Throughout the guide, `SVM` and `VOL` stand for your storage VM and volume. In my lab they are `demo_svm` and `team_share`.

---

## 1. What ARP watches

ARP runs inside ONTAP and analyzes the data as it's written to a NAS volume (NFS or SMB). There's nothing to install on the
clients. It looks at:

- **Entropy.** Encrypted data looks random. A surge of high-entropy writes is a strong signal.
- **File extensions.** Extensions this volume has never seen before, like `.locked`.
- **File activity.** Surges in files created, renamed or deleted.

It combines these into an **attack probability** (`none`, `low`, `moderate`, `high`). When it's confident, it takes a snapshot
named `Anti_ransomware_attack_backup.<date>`, raises the EMS event `callhome.arw.activity.seen` (severity ALERT), shows the
alert in System Manager, and waits for an admin to decide whether it was real.

What it is **not**: a backup. ARP's own snapshot is taken *after* the attack has started, so encrypted files are already in
it. Your restore point comes from your own snapshot schedule (section 4).

> Since ONTAP 9.16.1, NetApp calls the NAS feature ARP/AI: an AI model that works from day one, without the learning period
> earlier releases needed. On my 9.19.1 lab, a volume goes straight to active mode when ARP is enabled. Check NetApp's
> "ARP feature availability by release" page for your version.

## 2. Before you start

| Check | Command | What to look for |
|---|---|---|
| ONTAP version | `version` | 9.16.1 or later for ARP/AI on NAS |
| License | `system license show-status -license Anti_ransomware` | `valid` (ARP is part of ONTAP One) |
| SnapLock license (for locked snapshots) | `system license show-status -license SnapLock` | `valid` (also in ONTAP One) |
| Compliance clock (for locked snapshots) | `snaplock compliance-clock show` | initialized on every node |
| SVM default for new volumes | `vserver show -vserver SVM -fields anti-ransomware-default-volume-state` | `disabled`, `dry-run` or `enabled` |
| Which volumes have ARP | `security anti-ransomware volume show -vserver SVM -state !enabled -fields state` | every data volume you want protected is missing from this list |

Supported volumes: NAS data volumes (FlexVol, and FlexGroup on recent releases). Not supported: the SVM root volume, and
SnapMirror Synchronous destinations (both errors are in section 9). SAN volumes have their own, entropy-only detection on
newer releases; this guide is about NAS.

**Who runs it.** Everything in this guide works with the cluster `admin` role. For day-to-day work, create a smaller role (more on admin accounts in my [ONTAP hardening guide](/blog/2024/ontap-hardening/)):

```text
security login role create -role arp_admin -cmddirname "security anti-ransomware volume" -access all -query "-vserver SVM"
security login role create -role arp_admin -cmddirname "volume snapshot" -access all -query "-vserver SVM"
security login role create -role arp_admin -cmddirname "volume" -access readonly -query "-vserver SVM"
```

For the daily check in section 10, a read-only REST account is enough.

## 3. Turn ARP on

![ONTAP CLI: ARP on demo_svm team_share shows state disabled, then enabled with attack probability none after security anti-ransomware volume enable](img/01_c3_enable.png)

### One volume

```text
ots::> security anti-ransomware volume show -vserver SVM -volume VOL -fields state,attack-probability
vserver  volume     state    attack-probability
-------- ---------- -------- ------------------
demo_svm team_share disabled -

ots::> security anti-ransomware volume enable -vserver SVM -volume VOL

ots::> security anti-ransomware volume show -vserver SVM -volume VOL -fields state,attack-probability
vserver  volume     state   attack-probability
-------- ---------- ------- ------------------
demo_svm team_share enabled none
```

`enabled` is active mode. `dry-run` is learning mode: ARP analyzes the workload but doesn't flag attacks the same way.

### Many existing volumes

The volume name takes wildcards and queries:

```text
security anti-ransomware volume enable -vserver SVM -volume proj*
security anti-ransomware volume show -vserver SVM -state !enabled -fields state
```

Run the `show` first to see what a wildcard will match.

### The default for new volumes

```text
ots::> vserver modify -vserver SVM -anti-ransomware-default-volume-state enabled
ots::> volume create -vserver SVM -volume archive -aggregate AGGR -size 5g -junction-path /archive -policy EXPORT_POLICY
ots::> volume show -vserver SVM -volume archive -fields anti-ransomware-state
vserver  volume  anti-ransomware-state
-------- ------- ---------------------
demo_svm archive enabled
```

You can also set the state at creation time with `volume create … -anti-ransomware-state enabled`. On my 9.19.1 lab, a new
volume came up `enabled` even while the SVM default was `dry-run`: with ARP/AI there's no learning mode to stay in on NAS.
Set the default anyway, so the intent is explicit. (There's also a cluster-wide `security anti-ransomware auto-enable` setting
with a warm-up period; it was off in my lab.)

### System Manager

**Storage > Volumes > VOL > Security tab.** The toggle shows "Enabled in active mode". From the same tab you can **Pause
anti-ransomware**, and open **Event severity settings**:

| Event | Default |
|---|---|
| Detected new file extensions | Don't generate an event |
| Created a ransomware snapshot | Don't generate an event |
| Detected a ransomware attack | Alert (fixed) |

The CLI equivalent is `security anti-ransomware volume event-log modify -vserver SVM -volume VOL
-is-enabled-on-new-file-extension-seen true -is-enabled-on-snapshot-copy-creation true` (and `security anti-ransomware vserver
event-log modify` for the SVM default). Turn the new-extension event on for a while after enabling ARP: it shows you what's
normal on that volume.

## 4. The snapshot schedule: restore points an attacker can't delete

![ONTAP CLI: snapshot before_test on team_share, created Dec 08 18:37, with a SnapLock expiry time of 12/9/2026 20:00](img/02_c4_lock.png)

ARP detects. Snapshots recover. And attackers know that: deleting snapshots is one of the first things they try with stolen
admin credentials. So the schedule should have **locked** (tamperproof) snapshots that nobody, including admin, can delete
before they expire.

### Suggested policy

| Schedule | Keep | Lock | Why |
|---|---|---|---|
| hourly | 24 | none | Fine-grained restore points for the last day; ARP usually flags an attack within that window |
| daily | 14 | 7 days | Survives an attacker who deletes everything unlocked |
| weekly | 8 | 30 days | Survives a slow or late-discovered attack |

Adjust to your change rate and capacity: busy shares with lots of churn may want fewer hourly copies; home directories and
project shares usually benefit from more. Locked snapshots hold their blocks until they expire, so size the volume (or its
autosize limit) for that.

```text
ots::> volume snapshot policy create -vserver SVM -policy arp_protect -enabled true
         -schedule1 hourly -count1 24 -prefix1 hourly
         -schedule2 daily  -count2 14 -prefix2 daily  -retention-period2 "7 days"
         -schedule3 weekly -count3 8  -prefix3 weekly -retention-period3 "30 days"

ots::> volume snapshot policy show -vserver SVM -policy arp_protect
    Schedule       Count  Prefix        SnapMirror Label    Retention Period
    -------------- -----  ------------- ------------------  ------------------
    hourly            24  hourly        -                   0 seconds
    daily             14  daily         -                   7 days
    weekly             8  weekly        -                   30 days
```

(The policy is one command; it's split over lines here for reading.)

### Turn on locking and assign the policy

```text
ots::> volume modify -vserver SVM -volume VOL -snapshot-locking-enabled true -snapshot-policy arp_protect
ots::> volume show -vserver SVM -volume VOL -fields snapshot-policy,snapshot-locking-enabled
vserver  volume     snapshot-policy snapshot-locking-enabled
-------- ---------- --------------- ------------------------
demo_svm team_share arp_protect     true
```

Turn locking on in the same command, or before. In my lab, ONTAP accepted a policy with retention periods on a volume that
didn't have locking enabled, without a warning. Check `snapshot-locking-enabled` on every volume that uses the policy.

### Lock a manual snapshot before a risky change

```text
ots::> volume snapshot create -vserver SVM -volume VOL -snapshot before_test -snaplock-expiry-time "12/09/2026 20:00:00"
ots::> volume snapshot show -vserver SVM -volume VOL -fields create-time,snaplock-expiry-time
```

**Gotcha: the compliance clock.** Locks expire by the SnapLock compliance clock (`snaplock compliance-clock show`), not the
system clock. My lab cluster had been powered off, and its compliance clock was about two days behind the system clock, so
every lock lasted about two days longer than the expiry time I typed. Check it before you pick expiry times. You can extend a
lock later (`volume snapshot modify-snaplock-expiry-time`), but never shorten it.

### Keep a copy somewhere else

Snapshots live on the same system. Replicate them with SnapMirror (a vault policy that keeps the daily and weekly copies) to
a second cluster, with locked snapshots there too. Use `-snapmirror-label1/2/3` in the policy so the vault knows which
copies to keep.

## 5. Protect the protection: multi-admin verification

With stolen admin credentials, an attacker will try to switch ARP off, pause it, or delete snapshots before encrypting
anything. Multi-admin verification (MAV) makes those commands wait for a second admin's approval:

```text
security multi-admin-verify approval-group create -name storage-approvers -approvers USER1,USER2
security multi-admin-verify rule create -operation "security anti-ransomware volume disable" -query "-vserver SVM"
security multi-admin-verify rule create -operation "security anti-ransomware volume pause"   -query "-vserver SVM"
security multi-admin-verify rule create -operation "volume snapshot delete"                  -query "-vserver SVM"
security multi-admin-verify modify -approval-groups storage-approvers -required-approvers 1 -enabled true
```

In my MAV lab (SVM `corp_fs`), an admin who tries to disable ARP on a protected SVM gets:

```text
ots::> security anti-ransomware volume disable -vserver corp_fs -volume projects

Error: command failed: The security multi-admin-verify request (index 1) is auto-generated and requires
       approval.
```

Nothing changes until someone in the approval group approves the request. (Careful: once MAV is on, turning it *off* also
needs approval. My separate guide covers [MAV with AD, change tickets and chat approvals](/blog/2026/ontap-mav-integration/).)

## 6. Test attack, and how to verify what ONTAP found

![ONTAP CLI: team_share has attack probability moderate, attack timeline 12/8/2026 19:07:32, detected by file_analysis, one attack](img/03_c6_detect.png)

**Only ever test on a test volume with test data.** I used a 5 GB volume with 1000 small text documents in four folders, and
a simulator that does what ransomware does to files: it overwrites each `.txt` file with random bytes, renames it to
`.locked`, and drops a ransom note. (It refuses to run outside the directory you set in `ARP_TEST_ROOT`.) The simulator, `arp_test_workloads.py`, is in the [ontap-arp-guide repo on GitHub](https://github.com/johnhenriksson/ontap-arp-guide). Below, `ransom` is short for `./arp_test_workloads.py ransom`.

```text
client $ find team_share -type f | wc -l
1000
client $ ransom team_share
☠  ransomware simulator: encrypting 1000 files ...
☠  1000 files encrypted
```

Detection takes some minutes and varies. Don't stand there watching: that's what the EMS alert is for.

### What ONTAP reports

```text
ots::> security anti-ransomware volume show -vserver SVM -volume VOL -attack
                            Attack
Vserver    Volume           Probability Attack Timeline     Attack Detected By
---------- ---------------- ----------- ------------------- ------------------
demo_svm   team_share       moderate    12/8/2026 19:07:32  file_analysis

ots::> security anti-ransomware volume show -vserver SVM -volume VOL -fields attack-probability,attack-timeline,no-of-attacks
vserver  volume     attack-probability attack-timeline      no-of-attacks
-------- ---------- ------------------ -------------------- -------------
demo_svm team_share moderate           "12/8/2026 19:07:32" 1
```

- **Attack probability**: `moderate` is already an alert. Treat `low` as "look at it today", `moderate`/`high` as an incident.
- **Attack timeline**: when the attack *started*. This is the time you compare snapshots against.
- **Attack detected by**: `file_analysis` here (entropy and extensions of the written files).

### ARP's own snapshot

```text
ots::> volume snapshot show -vserver SVM -volume VOL -fields create-time
vserver  volume     snapshot                                        create-time
-------- ---------- ----------------------------------------------- ------------------------
demo_svm team_share before_test                                     Tue Dec 08 18:37:11 2026
demo_svm team_share Anti_ransomware_periodic_backup.2026-12-08_1842 Tue Dec 08 18:42:47 2026
demo_svm team_share hourly.2026-12-08_1905                          Tue Dec 08 19:05:01 2026
demo_svm team_share Anti_ransomware_attack_backup.2026-12-08_1920   Tue Dec 08 19:20:25 2026
```

`Anti_ransomware_attack_backup` was taken when ARP flagged the volume, *after* the encryption: keep it as evidence, don't
restore from it. Everything older than the attack timeline is clean: my locked `before_test`, a periodic snapshot ARP took on
its own (`Anti_ransomware_periodic_backup`), and the hourly snapshot from the policy.

### The report

```text
ots::> security anti-ransomware volume attack generate-report -vserver SVM -volume VOL -dest-path reports/
```

`-dest-path` is `[vserver:]volume/[sub-dir]`. The directory must exist. Write the report to a different volume than the one
you're about to restore, or the restore removes it.

The report is a text file with one line per suspect file:

```text
client $ wc -l < reports/report_file_demo_svm_team_share_08-12-2026_19-22-09
684
client $ head -2 reports/report_file_*
1 12/8/2026 19:07:32 csq_min=275 csq_avg=234 unsafe_extn=1 file_hdr=0 safe_extn=0 score=0.9999999289083479 locked /finance/invoice_0000.txt.locked
2 12/8/2026 19:07:41 csq_min=350 csq_avg=284 unsafe_extn=1 file_hdr=0 safe_extn=0 score=0.9999999001417901 locked /legal/contract_0001.txt.locked
```

Per line: when the file was written, chi-square statistics of the data (`csq_min`, `csq_avg`: low values mean the bytes are
evenly distributed, i.e. random-looking), whether the extension is unsafe/safe, whether a known file header was found, a
score, the extension and the path. ARP listed 684 of the 1000 files as suspects: it doesn't need every file to decide. Use
the list to scope the damage (which folders, which users' shares) and to pick between restoring files or the whole volume.

![Client shell reading the ARP report: 684 lines, each with a timestamp, chi-square values, extension flags, a score and the path of a .locked file](img/04_c6_readrep.png)

![System Manager Suspected file types dialog for team_share listing the locked extension with high entropy, in front of the abnormal volume activity warning with 684 suspected files](img/05_sm_alert.png)

### System Manager and EMS

System Manager: **Storage > Volumes > VOL > Security** shows "Abnormal volume activity detected", the number of suspected
files (684), and **Review suspected file types**: a list of extensions (here `locked`, entropy High) that you can mark as false
positive or potential ransomware attack directly in the UI. EMS:

| Event | Severity | When |
|---|---|---|
| `callhome.arw.activity.seen` | ALERT | ransomware activity detected; ARP snapshot created |
| `arw.volume.state` | NOTICE | ARP state of a volume changed (enabled, paused, disabled) |
| `arw.snapshot.created` | NOTICE | ARP took a snapshot (if enabled in event settings) |
| `arw.new.file.extn.seen` | NOTICE | new extension seen (if enabled in event settings) |
| `arw.analytics.probability`, `arw.analytics.suspects` | ERROR | probability rose / suspect list grew |

Forward at least `callhome.arw.activity.seen` and `arw.volume.state` to your SIEM or chat (`event filter create` +
`event notification create`). My guide on [sending ONTAP ransomware alerts to Wazuh and Mattermost](/blog/2026/ontap-soc-integration/) shows how.

## 7. Recover

![ONTAP CLI: volume snapshot restore to hourly.2026-12-08_1905 fails because the newer snapshot Anti_ransomware_attack_backup.2026-12-08_1920 is in use](img/06_c7_noforce.png)

### 1. Pick the restore point

Compare the attack timeline with the snapshot creation times, and take the **newest snapshot from before the attack
started**. Not ARP's attack snapshot (it's after), and not "the last snapshot" (it may be after, too).

Attack timeline `12/8/2026 19:07:32` → the newest snapshot before it is `hourly.2026-12-08_1905`.

### 2a. A few files: restore just those

```text
ots::> volume snapshot restore-file -vserver SVM -volume VOL -snapshot SNAP -path /board/minutes_0003.txt
         -restore-path /board/minutes_0003_restored.txt
```

Without `-restore-path` it overwrites the file in place. You can also copy files out of `.snapshot` (NFS) or Previous
Versions (SMB), if the snapshot directory is visible to clients.

### 2b. The whole volume

First, tell ARP what it was:

```text
ots::> security anti-ransomware volume attack clear-suspect -vserver SVM -volume VOL -false-positive false
ots::> security anti-ransomware volume show -vserver SVM -volume VOL -fields clear-suspect-phase
```

`-false-positive false` records a real attack. Wait until `clear-suspect-phase` is `done`. Then restore:

```text
ots::> volume snapshot restore -vserver SVM -volume VOL -snapshot SNAP
Error: command failed: Failed to promote snapshot "hourly.2026-12-08_1905" because one or more newer
       snapshots are currently used as a reference snapshot for data protection operations:
       Anti_ransomware_attack_backup.2026-12-08_1920.

ots::> volume snapshot restore -vserver SVM -volume VOL -snapshot SNAP -force true
```

Without `-force`, the restore is refused because newer ARP snapshots exist. `-force true` restores and deletes every snapshot
newer than SNAP, including ARP's. **If newer snapshots are locked**, the volume restore is refused completely (locked snapshots
can't be deleted): restore files instead, or create a FlexClone from the clean snapshot and move clients to it.

Then check from a client:

```text
client $ find team_share -name '*.locked' | wc -l
0
client $ find team_share -name '*.txt' | wc -l
1000
```

Before you give the share back: find out how the attacker got in, reset the credentials involved, and check the other volumes
(`security anti-ransomware volume show -attack`).

![Client shell after the restore: 0 .locked files, 1000 .txt files, and invoice_0000.txt readable again](img/07_c7_check.png)

## 8. False positives and tuning

![ONTAP CLI: the archive volume flagged with probability moderate by file_analysis, and workload-behavior show listing the txt and enc extensions](img/08_c8_flag.png)

Some legitimate jobs look exactly like ransomware: encrypting archive or backup jobs, media encoding, compression, bulk
renames by scripts, database files that are encrypted at the application level. In my lab, a job that encrypted 400 old
reports with AES-256 into `.enc` files (`arp_test_workloads.py archive` in the repo) was flagged exactly like the attack: probability `moderate`, detected by
`file_analysis`, and `workload-behavior show` listed `enc` as a new extension next to `txt`.

### Mark it as a false positive first

```text
ots::> security anti-ransomware volume attack clear-suspect -vserver SVM -volume VOL -false-positive true
```

ARP learns from it. Like the real-attack case, the clear runs in the background: watch `clear-suspect-phase` (it went through
`file_extension_processing` to `done`), and only then does the attack probability go back to `none`. `security anti-ransomware volume workload-behavior show -vserver SVM -volume VOL` shows what it has learned
(extensions observed, peak rates, surge values). If the surge was a known, legitimate event, `workload-behavior
update-baseline-from-surge` takes it into the baseline.

### Detection parameters (per volume)

```text
ots::> security anti-ransomware volume attack-detection-parameters show -vserver SVM -volume VOL
```

| Parameter | Default | Meaning |
|---|---|---|
| `based-on-high-entropy-data-rate` | true | use the volume-level high-entropy rate (file-level entropy is always used) |
| `based-on-never-seen-before-file-extension` | true | use new extensions as a signal |
| `based-on-file-create-rate` / `-rename-rate` / `-delete-rate` | true | use operation surges as signals |
| `relaxing-popular-file-extensions` | true | be less strict about common extensions |
| `high-entropy-data-surge-notify-percentage` | 100 | report a surge this many % above the usual high-entropy rate |
| `file-create-` / `-delete-` / `-rename-rate-surge-notify-percentage` | 100 | same, for operation rates |
| `never-seen-before-file-extn-count-notify-threshold` | 5 | new extensions needed … |
| `never-seen-before-file-extn-duration-in-hours` | 48 | … within this many hours |
| `block-device-custom-encryption-threshold` | 0% | SAN only; 0 = use the learned threshold |

Rules for tuning: mark false positives first; change **one** parameter at a time; only on the volume that needs it; write down
why. Every change that removes alerts also delays real detection.

```text
ots::> security anti-ransomware volume attack-detection-parameters modify -vserver SVM -volume VOL
         -never-seen-before-file-extn-count-notify-threshold 10
```

### Pause for a planned bulk job

```text
ots::> security anti-ransomware volume pause  -vserver SVM -volume VOL      (state: enable-paused)
ots::> security anti-ransomware volume resume -vserver SVM -volume VOL      (state: enabled)
```

Paused means unprotected: keep the window short, and consider a MAV rule on `pause`.

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Operation is not supported on a Vserver root volume.` | ARP on an SVM root volume | Only data volumes can be protected |
| `… not allowed on a SnapMirror Synchronous destination.` | ARP on an SM-S destination | Protect the source volume |
| `Illegal operation on snapshot locked by SnapLock.` | Deleting a locked snapshot | By design. Wait for expiry; extend if needed, never shorten |
| `Failed to promote snapshot … newer snapshots are currently used as a reference snapshot … Anti_ransomware_attack_backup…` | ARP's attack snapshot is newer than the restore point | `clear-suspect`, wait for `done`, then `volume snapshot restore … -force true` |
| Volume restore refused, `This operation can destroy worm snapshots` | Newer **locked** snapshots | Restore files (`restore-file`), or clone from the clean snapshot |
| Locks last longer than expected | Compliance clock behind the system clock | `snaplock compliance-clock show`; plan expiry times with it |
| `… multi-admin-verify request (index N) … requires approval` | MAV rule on that command | Get the request approved, or delete your own pending request |
| A volume can't be deleted | Unexpired locked snapshots | Rename and unmount it, delete after the locks expire |
| No alert after a test | Test didn't look like an attack, ARP paused/dry-run, wrong volume | `volume show -fields state`; test with many files, real random data, a new extension |
| Too many alerts | Legitimate encrypting/renaming workload | Section 8: false positive, baseline, then one parameter |
| `generate-report`: `Path … does not exist` | Destination directory missing | Create the directory first; `-dest-path volume/dir` |
| Space | ARP snapshots and logs | `security anti-ransomware volume space show -vserver SVM -volume VOL` |

Two more things I noticed in the lab:
- `security anti-ransomware volume entropy-stat …` commands exist, but returned nothing for NAS volumes: they're for block
  devices (SAN).
- After a real attack was cleared (`-false-positive false`) and the volume restored, `workload-behavior show` still listed
  `locked` as an observed extension. In an earlier lab test, ONTAP still detected a second attack with the same extension on
  the same volume, so this doesn't switch detection off; but don't rely on new-extension signals alone.

## 10. Check every volume, every day

![arp-check output for demo_svm: 13 volumes, 9 flagged for no snapshot policy or unlocked snapshots, 4 ok including team_share with arp_protect and locking](img/09_c10_check.png)

A read-only REST account is enough. The script `arp_check.py` ([in the repo](https://github.com/johnhenriksson/ontap-arp-guide)) prints one line per data volume: ARP state, attack
probability, snapshot policy, snapshot locking, and what to do. It exits with 1 if anything needs attention, so it fits cron or
your monitoring.

```text
$ ONTAP_HOST=cluster.example.com ONTAP_USER=monitor ONTAP_PASS=… ./arp_check.py --exclude '*_old_*' SVM
```

```text
SVM       VOLUME        ARP       ATTACK  SNAP POLICY  LOCKED  CHECK
demo_svm  archive       enabled   none    none         no      no snapshot policy
demo_svm  prod_db       enabled   none    default      no      snapshots not locked
…
demo_svm  shop_dr       disabled  none    none         -       ok (mirror destination: protect the source)
demo_svm  team_share    enabled   none    arp_protect  yes     ok

13 volumes, 9 need attention
```

It checks the REST fields `anti_ransomware.state`, `anti_ransomware.attack_probability`, `snapshot_policy.name` and
`snapshot_locking_enabled` of `/api/storage/volumes`.

## Cheat sheet

All commands on one page (also in the repo as [docs/commands.md](https://github.com/johnhenriksson/ontap-arp-guide/blob/main/docs/commands.md)). `SVM` = storage VM, `VOL` = volume, `SNAP` = snapshot.

### Check

```text
version
system license show-status -license Anti_ransomware
system license show-status -license SnapLock
snaplock compliance-clock show
vserver show -vserver SVM -fields anti-ransomware-default-volume-state
security anti-ransomware volume show -vserver SVM -state !enabled -fields state
```

### Turn on

```text
security anti-ransomware volume enable -vserver SVM -volume VOL
security anti-ransomware volume enable -vserver SVM -volume proj*            (wildcards and queries work)
vserver modify -vserver SVM -anti-ransomware-default-volume-state enabled
volume create … -anti-ransomware-state enabled
security anti-ransomware volume event-log modify -vserver SVM -volume VOL -is-enabled-on-new-file-extension-seen true -is-enabled-on-snapshot-copy-creation true
```

### Snapshot schedule with locked snapshots

```text
volume snapshot policy create -vserver SVM -policy arp_protect -enabled true -schedule1 hourly -count1 24 -prefix1 hourly -schedule2 daily -count2 14 -prefix2 daily -retention-period2 "7 days" -schedule3 weekly -count3 8 -prefix3 weekly -retention-period3 "30 days"
volume modify -vserver SVM -volume VOL -snapshot-locking-enabled true -snapshot-policy arp_protect
volume snapshot create -vserver SVM -volume VOL -snapshot before_change -snaplock-expiry-time "MM/DD/YYYY HH:MM:SS"
volume snapshot show -vserver SVM -volume VOL -fields create-time,snaplock-expiry-time
```

### Protect ARP (multi-admin verification)

```text
security multi-admin-verify rule create -operation "security anti-ransomware volume disable" -query "-vserver SVM"
security multi-admin-verify rule create -operation "security anti-ransomware volume pause" -query "-vserver SVM"
security multi-admin-verify rule create -operation "volume snapshot delete" -query "-vserver SVM"
```

### Detect and verify

```text
security anti-ransomware volume show -vserver SVM -volume VOL -attack
security anti-ransomware volume show -vserver SVM -volume VOL -fields attack-probability,attack-timeline,no-of-attacks
volume snapshot show -vserver SVM -volume VOL -fields create-time
security anti-ransomware volume attack generate-report -vserver SVM -volume VOL -dest-path OTHER_VOL/dir
event catalog show -message-name callhome.arw.activity.seen -instance
```

### Recover

```text
volume snapshot restore-file -vserver SVM -volume VOL -snapshot SNAP -path /dir/file -restore-path /dir/file_restored
security anti-ransomware volume attack clear-suspect -vserver SVM -volume VOL -false-positive false
security anti-ransomware volume show -vserver SVM -volume VOL -fields clear-suspect-phase
volume snapshot restore -vserver SVM -volume VOL -snapshot SNAP -force true
```

### False positives and tuning

```text
security anti-ransomware volume attack clear-suspect -vserver SVM -volume VOL -false-positive true
security anti-ransomware volume workload-behavior show -vserver SVM -volume VOL
security anti-ransomware volume workload-behavior update-baseline-from-surge -vserver SVM -volume VOL
security anti-ransomware volume attack-detection-parameters show -vserver SVM -volume VOL
security anti-ransomware volume attack-detection-parameters modify -vserver SVM -volume VOL -never-seen-before-file-extn-count-notify-threshold 10
security anti-ransomware volume pause -vserver SVM -volume VOL
security anti-ransomware volume resume -vserver SVM -volume VOL
```

### Housekeeping

```text
security anti-ransomware volume space show -vserver SVM -volume VOL
```

---

*Lab: ONTAP 9.19.1 on ONTAP Select in my homelab, simulated attack on test data. Detection time varies and depends on the
workload; I don't quote numbers from a lab VM. Read NetApp's ARP documentation for your release before using this in
production.*
