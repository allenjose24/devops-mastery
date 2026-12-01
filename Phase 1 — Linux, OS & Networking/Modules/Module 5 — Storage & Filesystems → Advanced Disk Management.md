# Module 5 — Storage & Filesystems → Advanced Disk Management

> Part of: DevOps Mastery Roadmap — Phase 1 (Linux + OS + Networking)
> Learning mode: Basic → Intermediate → Advanced, in one continuous ladder
> Tags: **[OS]** = Operating Systems theory · **[CN]** = Networking · **[SEC]** = Security · **[PERF]** = Performance · **[DS/ALGO]** = Data Structures & Algorithms · **[DM]** = Discrete Math / Formal Models · **[DBMS]** = Databases · **[SE]** = Software Engineering

---

## 0. How to use this file
This is a **topic map**, not a tutorial. For every leaf node:
1. Learn the concept (article/docs/man page).
2. Run the related command(s) yourself on a real Linux box/VM.
3. Write one line in your own words explaining "why this exists."
4. Check it off.

**Safety rule for this module:** practise on **loop devices, spare virtual disks, or a throwaway VM only**. Partitioning, `mkfs`, `mdadm`, `dd` and LVM commands destroy data when pointed at the wrong device. Always confirm the device name with `lsblk` immediately before any destructive command.

**Prerequisites:** Module 1 (FHS, inodes, links, /proc and /sys, systemd mount units), Module 2 (permissions, ACLs, xattrs, mount options such as noexec/nosuid), Module 3 (D-state, I/O wait, ionice), Module 4 (page cache, dirty-page writeback, swap). This module is where those ideas meet real disks.

**Version notes (verify against current docs while teaching):**
- Block-layer I/O scheduler names changed with multi-queue (blk-mq): current choices are typically `none`, `mq-deadline`, `bfq`, `kyber`. Older names `cfq`, `deadline`, `noop` are legacy.
- XFS cannot be shrunk. ext4 can only be shrunk offline (unmounted).
- Btrfs RAID5/RAID6 profiles have had stability caveats; check current Btrfs status docs before recommending.
- AWS EBS volume types, IOPS/throughput limits and resize rules change over time; check current AWS documentation before quoting numbers.
- Kubernetes storage features (CSI capabilities, volume snapshots, expansion) differ by version and by driver.
- `iostat`'s `%util` is not a reliable saturation measure on NVMe/parallel devices.

---

## 1. Mindmap Overview

```
MODULE 5: STORAGE & FILESYSTEMS → ADVANCED DISK MANAGEMENT
│
├── 1. Storage Fundamentals & Hardware                    [OS][PERF]
│   ├── Block vs file vs object storage (three different abstractions)
│   ├── HDD internals: platters, heads, seek time, rotational latency, CMR vs SMR (awareness)
│   ├── SSD internals: NAND flash, SLC/MLC/TLC/QLC, flash translation layer (FTL)
│   │   ├── Wear levelling and write amplification
│   │   ├── TRIM/discard and garbage collection
│   │   └── Over-provisioning
│   ├── Interfaces: SATA, SAS, NVMe over PCIe, virtio-blk/virtio-scsi in VMs
│   ├── NVMe concepts: namespaces, deep multi-queue design
│   ├── Sector sizes: 512n, 512e, 4Kn; alignment and why it matters
│   ├── Metrics: IOPS, throughput (MB/s), latency, queue depth
│   ├── Access patterns: sequential vs random, read vs write, block-size effects
│   └── Units: KB vs KiB, MB vs MiB, GB vs GiB (decimal vs binary) and why df and vendors disagree
│
├── 2. Block Devices, Naming & Discovery                  [OS]
│   ├── Device files: /dev/sdX, /dev/nvme0n1, /dev/vdX, /dev/xvdX, /dev/mmcblkX
│   ├── Block vs character devices; major and minor numbers
│   ├── Why names like /dev/sdb are unstable across reboots
│   ├── Persistent names: /dev/disk/by-uuid, by-id, by-label, by-path, by-partuuid
│   ├── udev: how device nodes appear, udev rules, udevadm
│   ├── Discovery tools: lsblk, blkid, lsscsi, lspci, lshw, ls /sys/block
│   ├── Health tools: smartctl (SMART attributes, self-tests), nvme-cli, hdparm
│   └── Rescanning and online growth (SCSI rescan, partprobe) for virtual/cloud disks
│
├── 3. Partitioning & Disk Layout                         [OS]
│   ├── MBR vs GPT (limits, redundancy, protective MBR)
│   ├── Partition types and GUIDs: EFI System Partition, BIOS boot, Linux filesystem, LVM, swap, RAID
│   ├── Tools: fdisk, gdisk, parted, sfdisk, partprobe, wipefs
│   ├── Alignment (1 MiB convention)
│   ├── Layout design: separate /, /boot, /home, /var, /tmp, swap — why and when
│   ├── Growing a partition after the underlying disk grows (growpart)
│   └── Cloud pattern: grow EBS volume → growpart → resize filesystem
│
├── 4. Filesystem Theory & the VFS                        [OS][DS/ALGO]
│   ├── What a filesystem is: naming, allocation, metadata, consistency
│   ├── On-disk layout (ext-style): superblock, block groups, bitmaps, inode table, data blocks
│   ├── Inode contents: mode, owner, size, timestamps (atime/mtime/ctime), link count, block map
│   ├── Directories as files mapping names to inodes; hard link vs symlink revisited
│   ├── Block mapping methods: direct/indirect pointers vs extents
│   ├── Allocation methods: contiguous, linked (FAT), indexed (inode)
│   ├── Free-space tracking: bitmaps vs free lists
│   ├── Directory lookup structures: linear, hashed, B-tree / htree
│   ├── Journaling (write-ahead logging) and crash consistency
│   │   ├── Journal modes: data=ordered, writeback, journal
│   │   └── What a journal protects (metadata consistency) vs what it does not (your data)
│   ├── Copy-on-write filesystems: never overwrite in place
│   ├── Sparse files and holes
│   ├── The Virtual File System (VFS) layer
│   │   ├── Objects: superblock, inode, dentry, file
│   │   ├── dentry cache and inode cache
│   │   └── How one open() works across ext4, XFS, NFS, procfs alike
│   ├── File descriptors, open file table, inode: the three-level relationship
│   └── Timestamps and mount options (atime/relatime/noatime)
│
├── 5. Linux Filesystems in Practice                      [OS][PERF]
│   ├── ext4: extents, delayed allocation, journal, htree
│   │   └── Tools: mkfs.ext4, tune2fs, dumpe2fs, e2fsck, resize2fs, debugfs
│   ├── XFS: allocation groups, scalability, reflinks, project quotas
│   │   └── Tools: mkfs.xfs, xfs_info, xfs_growfs, xfs_repair, xfs_admin
│   ├── Btrfs: copy-on-write, subvolumes, snapshots, checksums, send/receive
│   │   └── Tools: btrfs subvolume, btrfs scrub, btrfs balance (awareness-plus)
│   ├── ZFS (OpenZFS) — awareness: pools, datasets, ARC; licensing/out-of-tree status
│   ├── F2FS (flash-oriented) — awareness
│   ├── Memory-backed: tmpfs, ramfs
│   ├── Non-Linux / interchange: FAT32, exFAT, NTFS (ntfs-3g), ISO9660
│   ├── Pseudo filesystems recap: proc, sysfs, devtmpfs, cgroup2, debugfs
│   ├── FUSE: filesystems in userspace
│   ├── Choosing a filesystem: workload and feature comparison table
│   └── Limits: max file size, max volume size, shrink/grow support per filesystem
│
├── 6. Mounting & fstab                                   [OS]
│   ├── mount, umount, findmnt, /proc/mounts, /proc/self/mountinfo
│   ├── /etc/fstab: six fields (device, mount point, type, options, dump, pass)
│   ├── Using UUID/LABEL instead of device names
│   ├── Important mount options
│   │   ├── Performance: noatime, relatime, nodiratime, discard (vs periodic fstrim)
│   │   ├── Security: noexec, nosuid, nodev, ro   (ties to Module 2) [SEC]
│   │   ├── Resilience: errors=remount-ro, nofail, x-systemd.device-timeout
│   │   └── On-demand: x-systemd.automount, autofs (awareness)
│   ├── Remount, bind mounts, loop mounts (losetup, mount -o loop)
│   ├── systemd .mount and .automount units
│   ├── Mount propagation: shared, private, slave (preview of Module 7)
│   ├── "target is busy": lsof, fuser, lazy unmount
│   └── Safe testing of fstab changes: mount -a, findmnt --verify
│
├── 7. LVM & Device Mapper                                [OS]
│   ├── Why LVM: flexible resizing, spanning disks, snapshots
│   ├── Building blocks: Physical Volume (PV) → Volume Group (VG) → Logical Volume (LV)
│   ├── Physical/Logical Extents (PE/LE)
│   ├── Commands: pvcreate/pvs/pvdisplay, vgcreate/vgextend/vgreduce/vgs, lvcreate/lvextend/lvreduce/lvresize/lvs
│   ├── Growing online: lvextend -r (resize LV and filesystem together)
│   ├── Shrinking (risks and filesystem constraints)
│   ├── Moving data: pvmove; removing disks safely
│   ├── Snapshots: copy-on-write, snapshot size, merge/revert
│   ├── Thin provisioning: thin pools, over-provisioning and the full-pool danger
│   ├── Striped and mirrored LVs; LVM cache (awareness)
│   ├── Metadata backup/restore: vgcfgbackup, vgcfgrestore
│   ├── Device mapper: /dev/mapper, dmsetup, how LVM/dm-crypt/multipath sit on it
│   └── Alternatives (awareness): Stratis, VDO, Btrfs/ZFS built-in volume management
│
├── 8. Software RAID                                      [OS][DS/ALGO][DM]
│   ├── Techniques: striping, mirroring, parity
│   ├── Levels: RAID 0, 1, 5, 6, 10 (and 01/50/60 awareness)
│   ├── Capacity, fault tolerance and performance trade-offs per level (comparison table)
│   ├── XOR parity: how one lost disk is rebuilt   [DS/ALGO]
│   ├── RAID 6 dual parity and Reed–Solomon codes — awareness   [DM]
│   ├── Write penalty and the RAID5/6 "write hole"
│   ├── Rebuild risk on large disks (unrecoverable read errors, long rebuild windows)
│   ├── mdadm: create, assemble, detail, monitor, fail, remove, add, hot spares, grow
│   ├── /proc/mdstat, /etc/mdadm/mdadm.conf, scrubbing (check/repair)
│   ├── Hardware RAID vs software RAID vs firmware ("fake") RAID
│   └── RAID is not a backup (disk failure ≠ deletion, corruption, ransomware, fire)
│
├── 9. The I/O Stack, Schedulers & Durability             [OS][PERF][DBMS]
│   ├── Path of a write: application → libc → syscall → VFS → page cache → filesystem → block layer → scheduler → driver → device cache → media
│   ├── Buffered I/O vs direct I/O (O_DIRECT) vs synchronous (O_SYNC)
│   ├── Durability calls: fsync, fdatasync, sync, syncfs; what "written" really means
│   ├── Write barriers / cache flush / FUA; volatile disk write caches; power-loss protection
│   ├── Why databases use write-ahead logs and fsync   [DBMS]
│   ├── Read-ahead and writeback (links to dirty-page tuning in Module 4)
│   ├── Block layer: bio and requests, multi-queue (blk-mq)
│   ├── I/O schedulers: none, mq-deadline, bfq, kyber — when each fits (NVMe vs HDD vs VM)
│   ├── Tunables under /sys/block/<dev>/queue/: scheduler, nr_requests, read_ahead_kb, rotational
│   ├── Asynchronous I/O: libaio and io_uring (awareness)
│   ├── I/O control: ionice (Module 3), cgroup v2 io.max / io.weight / io.stat / io.pressure, systemd IOWeight= and IOReadBandwidthMax=
│   └── Why a "successful" write can still be lost on power failure
│
├── 10. I/O Performance Measurement                       [PERF]
│   ├── iostat -x field-by-field: r/s, w/s, rkB/s, wkB/s, await, r_await, w_await, aqu-sz, %util (and its limits)
│   ├── Per-process: iotop, pidstat -d, /proc/<pid>/io
│   ├── System-wide: vmstat (bi/bo, wa), sar -d, /proc/diskstats
│   ├── Latency thinking: averages vs percentiles
│   ├── Little's Law (queue length = throughput × latency) applied to disks   [DM]
│   ├── Benchmarking: fio (rw modes, bs, iodepth, direct=1, ioengine, runtime, job files)
│   ├── Why dd is a poor benchmark (and safe dd flags: oflag=direct, conv=fdatasync)
│   ├── Other tools: hdparm -tT, ioping, blktrace/blkparse (awareness)
│   ├── Interpreting %iowait: what it does and does not mean
│   └── Saturation signs: rising await with flat throughput, long queues, PSI io pressure (/proc/pressure/io)
│
├── 11. Capacity, Inodes & Quotas                         [OS][PERF]
│   ├── df -h vs df -i; du -sh, du --max-depth, ncdu
│   ├── Why df and du disagree: deleted-but-open files (lsof +L1), reserved blocks, mounts hiding data
│   ├── Inode exhaustion: causes and cleanup
│   ├── Reserved blocks on ext4 (tune2fs -m)
│   ├── Sparse files: truncate, ls -l vs du, fallocate
│   ├── Finding space hogs: find with -size, -xdev; log growth; package caches; container layers
│   ├── Quotas: user, group, project quotas (ext4 and XFS); edquota, quota, repquota, setquota
│   ├── fstrim and periodic TRIM (fstrim.timer)
│   └── Capacity planning habits: alert thresholds on both space and inodes
│
├── 12. Integrity, Health & Repair                        [OS][SEC]
│   ├── Clean vs unclean shutdown; journal replay on mount
│   ├── fsck family: fsck, e2fsck, xfs_repair; never fsck a mounted filesystem
│   ├── Why filesystems remount read-only on errors (errors= option)
│   ├── Reading I/O errors in dmesg / journalctl -k
│   ├── Disk health: smartctl -a, short/long self-tests, smartd alerts
│   ├── Bad blocks: badblocks (awareness)
│   ├── Scrubbing: btrfs scrub, mdadm check, ZFS scrub (awareness) — detecting silent corruption
│   ├── Checksums and bit rot: which filesystems detect it and which don't
│   ├── lost+found and recovery realities (undelete tools: limits and expectations)
│   └── Immutable and append-only attributes revisited (chattr +i, +a)  (Module 2)
│
├── 13. Backup, Archiving & Copying                       [OS][SE]
│   ├── tar: create/list/extract, compression flags, --exclude, preserving permissions/ACLs/xattrs, incremental (--listed-incremental)
│   ├── Compression tools and trade-offs: gzip, bzip2, xz, zstd (speed vs ratio comparison table)
│   ├── Compression basics: dictionary methods and entropy coding — awareness   [DS/ALGO]
│   ├── cp -a / --reflink, cpio (awareness)
│   ├── dd: disk imaging and cloning, dangers, bs and conv options
│   ├── rsync: -a, -v, -z, -n (dry run), --delete, --partial, --checksum, --link-dest, trailing-slash semantics, over SSH
│   ├── Hard-link snapshot backups with rsync --link-dest
│   ├── Backup concepts: full/incremental/differential, RPO and RTO, 3-2-1 rule, snapshots vs backups
│   ├── Verifying backups: sha256sum, restore drills (an untested backup is a hope)
│   └── Tool awareness: restic, borg, rclone
│
├── 14. Encryption & Secure Erase                         [SEC]
│   ├── Threat model: lost device vs live compromised host
│   ├── LUKS/dm-crypt: cryptsetup luksFormat/open/close/status, header, key slots
│   ├── Passphrase vs keyfile; /etc/crypttab for unlock at boot
│   ├── Performance impact and hardware acceleration (AES-NI awareness)
│   ├── fscrypt / eCryptfs (awareness); encryption at filesystem vs block level
│   ├── Secure deletion: why shred is unreliable on SSD/CoW; blkdiscard, ATA secure erase, nvme format, crypto-erase
│   └── Cloud tie: encrypted EBS volumes and KMS (awareness)
│
├── 15. Special Files & Devices                           [OS]
│   ├── File types in ls -l: regular, directory, symlink, char, block, FIFO, socket
│   ├── /dev/null, /dev/zero, /dev/full, /dev/random, /dev/urandom
│   ├── Loop devices: losetup, creating test disks from files
│   ├── Device nodes: mknod, devtmpfs, udev
│   ├── Extended attributes and file capabilities (Module 2) in the storage context
│   └── RAM disks via tmpfs and /dev/shm (Module 4)
│
├── 16. Network & Cloud Storage                           [CN][SE]
│   ├── DAS vs NAS vs SAN
│   ├── NFS: exports, mounting, versions, locking, stale file handles, root_squash   [SEC]
│   ├── SMB/CIFS mounting (awareness)
│   ├── iSCSI: initiator/target, IQN, sessions (awareness) ; NBD (awareness)
│   ├── Distributed storage awareness: Ceph, GlusterFS, Longhorn
│   ├── Object storage concepts (S3 model: buckets, keys, eventual-consistency history) — preview for Phase 4
│   ├── AWS EBS: volume types and performance characteristics, snapshots, attach/detach, resizing, NVMe device naming on Nitro instances
│   ├── AWS instance store (ephemeral) vs EBS (persistent) vs EFS (NFS) vs S3 (object)
│   └── Azure managed disks (awareness, for cross-cloud comparison)
│
├── 17. Tie-Backs to Containers, Kubernetes & Cloud       [OS][SE][CN]
│   ├── OverlayFS: lowerdir, upperdir, workdir, merged; copy-up; whiteouts
│   ├── Docker storage driver overlay2: image layers on disk under /var/lib/docker
│   ├── Docker volumes vs bind mounts vs tmpfs mounts; docker system df
│   ├── Container ephemeral storage and logs filling the node disk
│   ├── Kubernetes: emptyDir, hostPath (risks), PV, PVC, StorageClass, CSI drivers
│   ├── Access modes (RWO, ROX, RWX), reclaim policies, volume expansion, volume snapshots
│   ├── StatefulSets and volumeClaimTemplates
│   ├── ephemeral-storage requests/limits and node disk-pressure evictions
│   ├── securityContext: fsGroup, readOnlyRootFilesystem (Module 2 tie-back)
│   └── Node-level hazards: inode exhaustion, image garbage collection, log rotation
│
├── 18. Troubleshooting Runbooks                          [PERF][OS]
│   ├── Disk full / inode full: find, free, prevent
│   ├── df says full but du doesn't add up: deleted-but-open files
│   ├── "Read-only file system": causes and recovery
│   ├── Slow disk / high iowait: separate device, filesystem, scheduler, noisy neighbour
│   ├── Boot stuck in emergency mode due to a bad fstab entry; using nofail
│   ├── Wrong device name / swapped UUIDs after adding a disk
│   ├── Failed RAID member: detect, replace, rebuild
│   ├── Extending a full volume online (cloud disk → partition → LVM → filesystem)
│   └── Suspected corruption: stop writes, snapshot/image first, then repair
│
└── 19. Module 5 Capstone Checkpoint
    ├── Task: Using loop devices, create a GPT partition table, an ext4 and an XFS filesystem; mount both by UUID through /etc/fstab and prove they survive a reboot
    ├── Task: Use dumpe2fs and debugfs on ext4 to locate the superblock, inspect an inode, and show a file's extents; create hard links and watch the link count change
    ├── Task: Exhaust inodes on a small filesystem with many tiny files, diagnose it with df -i, and fix it
    ├── Task: Create a sparse file and explain the difference between ls -l and du output
    ├── Task: Build PV → VG → LV across two loop devices, extend the LV online with -r, take a snapshot, modify data, and revert
    ├── Task: Create a thin pool, over-provision it, and observe what happens as it fills
    ├── Task: Build RAID 1 and RAID 5 with mdadm on loop devices; fail one disk, replace it, watch the rebuild in /proc/mdstat; hand-compute an XOR parity block to prove recovery
    ├── Task: Use fio to compare 4K random vs 1M sequential performance and compare the none and mq-deadline schedulers where available
    ├── Task: Run iostat -x during a fio load and explain await, aqu-sz and %util in your own words
    ├── Task: Reproduce a "deleted but still open" file that keeps df full; locate it with lsof +L1 and release the space
    ├── Task: Encrypt a loop device with LUKS, write data, close it, reopen it, and show the data is unreadable without the key
    ├── Task: Build hard-link snapshot backups with rsync --link-dest, then do a restore test and verify with checksums
    ├── Task: Mount OverlayFS manually (lower/upper/work/merged) and demonstrate copy-up and whiteouts (preview of Module 7)
    └── Task: Write a one-page "disk full / read-only filesystem" incident runbook with commands for each decision
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | Block vs file vs object storage | Basic | [OS][CN] | conceptual |
| 2 | HDD vs SSD internals, TRIM, write amplification | Basic/Intermediate | [OS][PERF] | `lsblk -d -o NAME,ROTA`, `fstrim -v` |
| 3 | IOPS, throughput, latency, queue depth | Basic/Intermediate | [PERF] | `iostat -x 1` |
| 4 | Binary vs decimal units, sector sizes | Basic | [OS] | `lsblk -b`, `blockdev --getss` |
| 5 | Device naming and persistent names | Basic | [OS] | `ls -l /dev/disk/by-uuid`, `blkid` |
| 6 | Discovery and rescan of disks | Basic/Intermediate | [OS] | `lsblk, lsscsi, partprobe` |
| 7 | udev and device nodes | Intermediate | [OS] | `udevadm info`, `/etc/udev/rules.d/` |
| 8 | Disk health with SMART and NVMe | Intermediate | [OS][PERF] | `smartctl -a, nvme smart-log` |
| 9 | MBR vs GPT and partition tools | Basic/Intermediate | [OS] | `fdisk, gdisk, parted` |
| 10 | Alignment and layout design | Intermediate | [OS][PERF] | `parted align-check` |
| 11 | Growing partitions after disk resize | Intermediate | [OS] | `growpart, partprobe` |
| 12 | Superblock, block groups, inode table | Intermediate | [OS][DS/ALGO] | `dumpe2fs -h, stat` |
| 13 | Inode contents, directories, link counts | Intermediate | [OS] | `stat, ls -i, ls -l` |
| 14 | Block mapping: indirect pointers vs extents | Advanced | [OS][DS/ALGO] | `debugfs -R "stat file"`, `filefrag -v` |
| 15 | Allocation methods and free-space tracking | Intermediate | [OS][DS/ALGO] | conceptual exercises |
| 16 | Directory structures: linear, hash, B-tree | Advanced | [OS][DS/ALGO] | conceptual |
| 17 | Journaling and crash consistency | Intermediate/Advanced | [OS][DBMS] | `tune2fs -l`, `dumpe2fs` journal info |
| 18 | Copy-on-write filesystems | Advanced | [OS] | `btrfs filesystem show` |
| 19 | VFS: superblock, inode, dentry, file objects | Advanced | [OS] | `strace -e openat`, `/proc/slabinfo` |
| 20 | File descriptor vs open file vs inode | Intermediate | [OS] | `ls -l /proc/self/fd`, `lsof -p` |
| 21 | ext4 administration | Intermediate | [OS] | `mkfs.ext4, tune2fs, resize2fs, e2fsck` |
| 22 | XFS administration | Intermediate | [OS] | `mkfs.xfs, xfs_info, xfs_growfs, xfs_repair` |
| 23 | Btrfs basics: subvolumes, snapshots, scrub | Advanced | [OS] | `btrfs subvolume snapshot`, `btrfs scrub start` |
| 24 | tmpfs, ramfs, FAT/exFAT/NTFS, FUSE | Basic/Intermediate | [OS] | `mount -t tmpfs`, `ntfs-3g` |
| 25 | Choosing a filesystem | Intermediate | [OS][PERF] | comparison table exercise |
| 26 | mount, umount, findmnt | Basic | [OS] | `mount, findmnt, umount` |
| 27 | /etc/fstab fields and UUID usage | Basic/Intermediate | [OS] | `/etc/fstab`, `findmnt --verify` |
| 28 | Mount options: performance, security, resilience | Intermediate | [OS][SEC][PERF] | `noatime, noexec, nosuid, nodev, nofail` |
| 29 | Bind and loop mounts | Intermediate | [OS] | `mount --bind, losetup -fP` |
| 30 | systemd mount and automount units | Intermediate | [OS] | `systemctl list-units --type=mount` |
| 31 | Mount propagation (preview) | Advanced | [OS] | `findmnt -o TARGET,PROPAGATION` |
| 32 | Handling "target is busy" | Intermediate | [OS] | `lsof +f -- /mnt/data`, `fuser -vm /mnt/data` |
| 33 | LVM core: PV, VG, LV | Intermediate | [OS] | `pvcreate, vgcreate, lvcreate, lvs` |
| 34 | Online grow/shrink and pvmove | Intermediate/Advanced | [OS] | `lvextend -r, lvreduce, pvmove` |
| 35 | LVM snapshots | Advanced | [OS] | `lvcreate -s, lvconvert --merge` |
| 36 | LVM thin provisioning and its risks | Advanced | [OS][PERF] | `lvcreate --type thin-pool`, `lvs -a` |
| 37 | Device mapper internals | Advanced | [OS] | `dmsetup ls, ls /dev/mapper` |
| 38 | RAID levels, capacity and fault tolerance | Intermediate | [OS][DS/ALGO] | comparison table, calculations |
| 39 | XOR parity and rebuild math | Advanced | [DS/ALGO][DM] | paper exercise |
| 40 | RAID write penalty, write hole, rebuild risk | Advanced | [OS][PERF] | conceptual |
| 41 | mdadm management lifecycle | Intermediate/Advanced | [OS] | `mdadm --create, --detail, --fail, --add`, `cat /proc/mdstat` |
| 42 | Hardware vs software vs fake RAID | Intermediate | [OS] | conceptual |
| 43 | Path of a write through the I/O stack | Advanced | [OS][PERF] | `strace -e write,fsync`, `blktrace` (awareness) |
| 44 | Buffered vs direct vs sync I/O | Advanced | [OS][PERF][DBMS] | `dd oflag=direct`, `fio --direct=1` |
| 45 | fsync, write barriers, disk caches | Advanced | [OS][DBMS] | `hdparm -W`, `sync` |
| 46 | I/O schedulers and queue tunables | Advanced | [OS][PERF] | `cat /sys/block/sda/queue/scheduler` |
| 47 | io_uring and async I/O (awareness) | Advanced | [OS][PERF] | man 7 io_uring |
| 48 | iostat -x interpretation | Intermediate/Advanced | [PERF] | `iostat -x 1` |
| 49 | Per-process I/O accounting | Intermediate | [PERF] | `iotop, pidstat -d, cat /proc/<pid>/io` |
| 50 | fio benchmarking | Advanced | [PERF] | `fio --name=test --rw=randread --bs=4k --iodepth=32 --direct=1` |
| 51 | Little's Law and latency percentiles | Advanced | [PERF][DM] | calculation exercises |
| 52 | PSI for I/O and iowait caveats | Advanced | [PERF][OS] | `cat /proc/pressure/io` |
| 53 | cgroup v2 I/O control | Advanced | [OS][PERF] | `io.max, io.weight, io.stat` |
| 54 | df, du, ncdu, space hunting | Basic | [OS] | `df -h, du -sh, ncdu, find -xdev -size +1G` |
| 55 | Inodes: df -i, exhaustion | Intermediate | [OS] | `df -i, find / -xdev -type f` |
| 56 | Deleted-but-open files | Intermediate | [OS] | `lsof +L1` |
| 57 | Sparse files and fallocate | Intermediate | [OS] | `truncate -s, fallocate -l, du --apparent-size` |
| 58 | Disk quotas | Intermediate/Advanced | [OS] | `edquota, repquota, xfs_quota` |
| 59 | fsck, xfs_repair, read-only remounts | Intermediate | [OS] | `e2fsck -f, xfs_repair` |
| 60 | Reading disk errors in logs | Intermediate | [OS][PERF] | `dmesg -T, journalctl -k` |
| 61 | Scrubbing and silent corruption | Advanced | [OS][SEC] | `btrfs scrub, echo check > /sys/block/md0/md/sync_action` |
| 62 | tar and compression trade-offs | Basic/Intermediate | [OS] | `tar czf, tar xf, zstd, xz` |
| 63 | rsync mastery | Intermediate/Advanced | [OS] | `rsync -avzn, --delete, --link-dest` |
| 64 | dd imaging and cloning | Intermediate | [OS] | `dd if= of= bs= status=progress` |
| 65 | Backup strategy: 3-2-1, RPO, RTO, restore tests | Intermediate | [SE] | `sha256sum`, restore drill |
| 66 | LUKS/dm-crypt | Advanced | [SEC] | `cryptsetup luksFormat, open, close`, `/etc/crypttab` |
| 67 | Secure erase on SSDs and CoW systems | Advanced | [SEC] | `blkdiscard`, `nvme format` |
| 68 | File types and device nodes | Basic/Intermediate | [OS] | `ls -l /dev, mknod, stat` |
| 69 | Loop devices for lab disks | Intermediate | [OS] | `losetup, truncate` |
| 70 | NFS essentials and security | Intermediate | [CN][SEC] | `/etc/exports, exportfs, showmount` |
| 71 | iSCSI, NBD, SAN vs NAS (awareness) | Advanced | [CN] | `iscsiadm` (awareness) |
| 72 | AWS EBS, instance store, EFS, S3 differences | Intermediate | [CN][SE] | `lsblk` on EC2, AWS docs |
| 73 | OverlayFS mechanics | Advanced | [OS] | `mount -t overlay overlay -o lowerdir=...,upperdir=...,workdir=...` |
| 74 | Docker storage: layers, volumes, bind mounts | Intermediate | [OS][SE] | `docker system df, docker volume ls` |
| 75 | Kubernetes PV, PVC, StorageClass, CSI | Advanced | [SE][CN] | `kubectl get pv,pvc,sc` |
| 76 | ephemeral-storage limits and node disk pressure | Advanced | [OS][SE] | `kubectl describe node` |
| 77 | Incident runbooks (disk full, read-only, slow disk) | Advanced | [PERF][OS] | combined toolset |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 Hardware & Devices
- [ ] Why does an SSD need TRIM and over-provisioning, and what is write amplification? **[OS][PERF]**
- [ ] Why can `/dev/sdb` become `/dev/sdc` after a reboot, and what should you use in /etc/fstab instead?
- [ ] What is the difference between a block device and a character device?
- [ ] What do IOPS, throughput and latency each describe, and how can a disk be good at one and bad at another?
- [ ] Why does a "1 TB" disk show less than 1 TB in tools? (Decimal vs binary units.)

### 3.2 Partitioning & Boot Layout
- [ ] What problems of MBR does GPT solve?
- [ ] Why align partitions to 1 MiB?
- [ ] After enlarging an EBS volume, which layers (partition, LVM, filesystem) must each be grown, and in what order?

### 3.3 Filesystem Theory
- [ ] What is stored in an inode, and what is *not* stored there (hint: the file name)? **[OS]**
- [ ] How do hard links, symbolic links, directories and link counts relate to inodes?
- [ ] Why do extents replace indirect block pointers in modern filesystems? **[DS/ALGO]**
- [ ] What does a journal actually guarantee after a crash, and what can still be lost? **[OS][DBMS]**
- [ ] How does a copy-on-write filesystem make snapshots nearly free?
- [ ] What is the VFS, and how can one `open()` work on ext4, NFS and /proc alike?
- [ ] What is the relationship between a file descriptor, an open file description and an inode?

### 3.4 Filesystems in Practice
- [ ] Why can XFS grow but not shrink, and what are the consequences for planning?
- [ ] When would you choose ext4, XFS or Btrfs?
- [ ] What does `relatime` do compared with `atime` and `noatime`, and why does it matter for performance?
- [ ] What is the effect of `noexec`, `nosuid` and `nodev` on a mounted filesystem, and where would you use them? **[SEC]**

### 3.5 Mounting & fstab
- [ ] What do the six fields of an fstab line mean, and what does the last field (pass) control?
- [ ] Why is `nofail` important for non-critical or network mounts?
- [ ] How do you safely test an fstab change before rebooting?

### 3.6 LVM & RAID
- [ ] Explain PV, VG, LV, PE and LE with a diagram in your own words.
- [ ] What is the risk of growing a thin-provisioned volume past what the pool can actually hold?
- [ ] How does an LVM snapshot work, and why does a full snapshot become invalid?
- [ ] For RAID 0, 1, 5, 6 and 10: usable capacity, number of survivable failures, and write penalty? **[OS][DS/ALGO]**
- [ ] How does XOR parity let you reconstruct a missing disk? **[DS/ALGO]**
- [ ] Why is rebuilding a large RAID 5 array risky, and why is RAID not a backup?

### 3.7 I/O Stack & Performance
- [ ] What happens between `write()` returning in an application and the data being physically on media? **[OS]**
- [ ] What is the difference between `fsync`, `fdatasync` and `O_DIRECT`? **[OS][DBMS]**
- [ ] Why do databases call fsync on their write-ahead log? **[DBMS]**
- [ ] When is `none` the right I/O scheduler, and when is `mq-deadline` or `bfq`?
- [ ] What do `await`, `aqu-sz` and `%util` mean in `iostat -x`, and why is `%util` misleading on NVMe? **[PERF]**
- [ ] How does Little's Law connect queue depth, latency and throughput? **[DM][PERF]**
- [ ] Why does high `%iowait` not necessarily mean the disk is the bottleneck?

### 3.8 Capacity, Integrity & Backup
- [ ] Why can `df` report a full disk while `du` shows far less used space?
- [ ] How can you run out of inodes with free space left?
- [ ] Why should you never run `fsck` on a mounted filesystem?
- [ ] What kinds of corruption does a checksumming filesystem detect that ext4/XFS cannot? **[SEC]**
- [ ] What are RPO and RTO, and how do they drive your backup design?
- [ ] What does the trailing slash in `rsync src/ dest/` change?
- [ ] Why is an untested backup not a backup?

### 3.9 Security
- [ ] What does LUKS protect against, and what does it not protect against? **[SEC]**
- [ ] Why is `shred` unreliable on SSDs and copy-on-write filesystems, and what works instead?
- [ ] Why does `root_squash` exist on NFS exports? **[CN][SEC]**

### 3.10 Cloud, Containers & Kubernetes
- [ ] How do EBS, instance store, EFS and S3 differ in persistence, protocol and typical use? **[CN][SE]**
- [ ] How does OverlayFS present image layers as one filesystem, and what is copy-up? **[OS]**
- [ ] Why do container logs and image layers fill node disks, and what evicts pods when that happens?
- [ ] What is the difference between a PersistentVolume, a PersistentVolumeClaim and a StorageClass?
- [ ] Why is `hostPath` risky, and how do `fsGroup` and `readOnlyRootFilesystem` tie back to Module 2?

### 3.11 Tie-Back Questions
- [ ] How does the page cache and dirty-page behaviour from Module 4 shape what you see in `iostat`?
- [ ] How do D-state processes and `iowait` from Module 3 show up when a disk is failing?
- [ ] How do the mount options `noexec`, `nosuid`, `nodev` extend the permission model of Module 2?

---

## 4. Capstone Checklist
- [ ] Partitioned loop disks (GPT), created ext4 and XFS, mounted by UUID via fstab, verified after reboot
- [ ] Inspected an ext4 filesystem with `dumpe2fs` and `debugfs`, and tracked link counts
- [ ] Caused and fixed inode exhaustion
- [ ] Created a sparse file and explained `ls -l` vs `du`
- [ ] Built an LVM stack, extended it online, snapshotted and reverted
- [ ] Over-provisioned a thin pool and observed the failure mode
- [ ] Built, broke and rebuilt RAID 1 and RAID 5; computed an XOR parity block by hand
- [ ] Benchmarked with fio (random 4K vs sequential 1M) and compared schedulers
- [ ] Interpreted `iostat -x` output during load
- [ ] Reproduced and fixed a deleted-but-open file that kept the disk full
- [ ] Encrypted, closed and reopened a LUKS volume
- [ ] Built rsync `--link-dest` snapshots and passed a restore test with checksum verification
- [ ] Mounted OverlayFS manually and demonstrated copy-up and whiteouts
- [ ] Wrote a "disk full / read-only filesystem" incident runbook
- [ ] One-paragraph summary, in your own words: "Trace a `write()` from an application all the way to the physical disk and back after a power cut: which layers buffer it, which layers can lose it, and which calls make it durable?"

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 5 from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
