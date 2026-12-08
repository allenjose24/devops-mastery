# Module 7 — Containers From First Principles (Namespaces, cgroups, Images, Security, Runtimes)

> Part of: DevOps Mastery Roadmap — Phase 1 (Linux + OS + Networking)
> Learning mode: Basic → Intermediate → Advanced, in one continuous ladder
> This is the **payoff module of Phase 1**: a container is not a mini virtual machine, it is an ordinary Linux process wrapped in namespaces, limited by cgroups, given a layered root filesystem, and restricted by capabilities, seccomp and an LSM. Everything in Modules 1-6 is used here.
> Tags: **[OS]** = Operating Systems theory · **[CN]** = Networking · **[SEC]** = Security · **[PERF]** = Performance · **[DS/ALGO]** = Data Structures & Algorithms · **[DM]** = Discrete Math / Formal Models · **[SE]** = Software Engineering

---

## 0. How to use this file
This is a **topic map**, not a tutorial. For every leaf node:
1. Learn the concept (man pages, kernel docs, OCI specs).
2. Run the related command(s) yourself on a real Linux VM, as the primitive first and as Docker/Podman second. **Build it by hand before you use the tool.**
3. Write one line in your own words explaining "why this exists."
4. Check it off.

**Safety rules for this module:**
- Use a **throwaway VM** with snapshots. You will create namespaces, mounts, cgroups and network devices as root; mistakes can hang or break the host.
- Never run experimental containers with `--privileged`, mounted Docker socket, or host root mounts on a machine you care about.
- When you test limits (memory, pids, CPU), do it inside a cgroup so the kernel kills the experiment, not your session.
- Treat "container escape" content as defensive study only, on systems you own.

**Prerequisites:** Module 1 (syscalls, /proc, systemd), Module 2 (capabilities, SELinux/AppArmor), Module 3 (signals, PID 1, fork/exec, scheduling), Module 4 (cgroup memory controller, OOM, PSI), Module 5 (mounts, OverlayFS, loop devices), Module 6B (network namespaces, veth, bridges, iptables).

**Version notes (verify against current docs while teaching):**
- cgroups v2 is the default on current mainstream distributions; v1 and hybrid layouts still exist. Detect with `stat -fc %T /sys/fs/cgroup` (`cgroup2fs` means v2).
- Namespace availability by kernel: cgroup namespace 4.6, time namespace 5.6; `cgroup.kill` and `cpu.max.burst` need 5.14 or newer.
- Some distributions restrict **unprivileged** user namespaces by default (for example through an AppArmor sysctl); rootless tooling may need configuration.
- Kubernetes removed dockershim in 1.24; cgroup v2 support and the `systemd` cgroup driver recommendations depend on version; MemoryQoS and swap support are version-dependent.
- Docker's default seccomp profile blocks a few dozen syscalls; the exact list changes between releases.
- Rootless networking (slirp4netns vs pasta), rootless overlay support, and cgroup delegation behaviour vary by Podman/Docker version and distribution.
- AWS Fargate, Bottlerocket and similar managed runtimes change; confirm isolation technology and limits in current AWS docs.

---

## 1. Mindmap Overview

```
MODULE 7: CONTAINERS FROM FIRST PRINCIPLES
│
├── 1. What a Container Really Is                           [OS][SE]
│   ├── Definition: a process (tree) with isolated views, limited resources and reduced privileges
│   ├── Containers vs virtual machines (shared kernel vs separate kernels; hypervisor types)
│   │   └── Comparison table: isolation strength, start-up time, density, overhead, kernel flexibility
│   ├── The four building blocks
│   │   ├── Isolation of views → namespaces
│   │   ├── Resource control → cgroups
│   │   ├── Filesystem → layered images + mount namespace + pivot_root
│   │   └── Privilege reduction → capabilities, seccomp, LSMs, user namespaces
│   ├── History: chroot → FreeBSD jails → Solaris zones → LXC → Docker → OCI → Kubernetes
│   ├── What the kernel does NOT know: there is no "container" object in the kernel
│   ├── Implications of a shared kernel (security boundary, kernel version/syscall dependency)
│   ├── Isolation spectrum: chroot < container < sandboxed runtime (gVisor) < microVM (Kata, Firecracker) < full VM
│   ├── System containers vs application containers (LXC/LXD, systemd-nspawn vs Docker)
│   └── Awareness: WebAssembly runtimes, unikernels, Windows containers
│
├── 2. Namespaces                                           [OS]
│   ├── Concept and syscalls: clone() with CLONE_NEW* flags, unshare(), setns()
│   ├── Inspecting: /proc/<pid>/ns/*, lsns, nsenter, unshare command, readlink on ns links
│   ├── Namespace lifetime: held by processes, open fds, or bind mounts
│   ├── Types
│   │   ├── Mount (mnt): private mount table; propagation (shared, private, slave, unbindable); chroot vs pivot_root
│   │   ├── PID: process IDs start at 1; nested views; PID 1 duties (signals, reaping); remounting /proc
│   │   ├── Network (net): interfaces, routes, iptables, sockets (Module 6B)
│   │   ├── UTS: hostname and domain name
│   │   ├── IPC: System V IPC and POSIX message queues
│   │   ├── User: UID/GID mapping (uid_map, gid_map), root-inside vs root-outside, capabilities scoped to the namespace
│   │   │   ├── /etc/subuid, /etc/subgid, newuidmap/newgidmap
│   │   │   └── Security considerations of unprivileged user namespaces
│   │   ├── Cgroup: virtualised view of the cgroup tree
│   │   └── Time: per-namespace offsets for monotonic and boot clocks
│   ├── Joining namespaces: nsenter, setns(); how `docker exec` works
│   ├── Sharing namespaces on purpose (--pid=host, --net=container:X, Kubernetes Pods)
│   ├── What namespaces do NOT isolate: the kernel itself, many /proc/sys and /sys entries, kernel logs (dmesg), devices unless restricted, kernel modules, some keyrings
│   └── Hands-on: create every namespace type one at a time and compare ns inode numbers with the host
│
├── 3. Control Groups (cgroups)                             [OS][PERF]
│   ├── Purpose: hierarchical accounting, limiting, prioritising and controlling groups of processes
│   ├── v1 vs v2: multiple hierarchies vs one unified hierarchy; delegation; "no internal processes" rule; hybrid mode
│   ├── The cgroup filesystem: /sys/fs/cgroup, cgroup.procs, cgroup.controllers, cgroup.subtree_control, cgroup.events, cgroup.type, cgroup.max.depth, cgroup.stat
│   ├── Creating and populating cgroups by hand (mkdir, enable controllers, move PIDs)
│   ├── Controllers (v2)
│   │   ├── cpu: cpu.weight (relative share), cpu.max (quota/period), cpu.stat (nr_throttled, throttled_usec), cpu.pressure, cpu.max.burst
│   │   ├── cpuset: cpuset.cpus, cpuset.mems, partitions
│   │   ├── memory: memory.max, memory.high, memory.min, memory.low, memory.swap.max, memory.current, memory.stat, memory.events, memory.oom.group (Module 4)
│   │   ├── io: io.max, io.weight, io.stat, io.pressure (Module 5)
│   │   ├── pids: pids.max, pids.current — fork-bomb protection
│   │   ├── hugetlb, rdma, misc, perf_event (awareness)
│   │   ├── freezer: cgroup.freeze; process killing with cgroup.kill
│   │   └── devices: device allowlists (eBPF-based in v2; devices.allow/deny in v1)
│   ├── Pressure Stall Information per cgroup (cpu/memory/io .pressure)
│   ├── How limits compose in a hierarchy (parent caps, sibling weights)
│   ├── v1 → v2 name mapping (memory.limit_in_bytes → memory.max, cpu.cfs_quota_us/cpu.cfs_period_us → cpu.max, cpu.shares → cpu.weight, blkio → io)
│   ├── CPU throttling in depth
│   │   ├── CFS bandwidth control: quota per period
│   │   ├── Why a container can be throttled while average CPU looks low
│   │   └── Mitigations: raise or remove limits, burst, right-size requests, thread counts
│   ├── systemd and cgroups
│   │   ├── Slices (-.slice, system.slice, user.slice, machine.slice), scopes, services
│   │   ├── Resource directives: CPUWeight=, CPUQuota=, MemoryMax=, TasksMax=, IOWeight=, Delegate=
│   │   ├── systemd-run --scope / --slice, systemd-cgls, systemd-cgtop
│   │   └── Why Kubernetes recommends the systemd cgroup driver
│   ├── Metrics path: cAdvisor and `docker stats` read cgroup files
│   └── Legacy tooling awareness: cgroup-tools (cgcreate, cgexec)
│
├── 4. Filesystem Isolation & Images                        [OS][SE][DS/ALGO]
│   ├── chroot: what it changes, what it doesn't, why it is not a security boundary
│   ├── pivot_root and mount namespaces: the correct way to change root
│   ├── Building a root filesystem: busybox, Alpine minirootfs, debootstrap, docker export
│   ├── Minimal mounts inside a container: /proc, /sys (read-only), /dev (tmpfs + selected devices), /dev/pts, /dev/shm
│   ├── Masked and read-only paths (/proc/kcore, /proc/sys, /sys/firmware)
│   ├── OverlayFS recap (Module 5): lowerdir stack, upperdir, workdir, merged; copy-up; whiteouts
│   ├── Image anatomy
│   │   ├── Layers as tar archives; content-addressable storage by SHA-256 digest   [DS/ALGO][SEC]
│   │   ├── Manifest, config JSON, image index (multi-architecture)
│   │   ├── Layer caching and why ordering matters
│   │   └── Tags (mutable) vs digests (immutable)
│   ├── OCI image spec and registry (distribution) spec — awareness
│   ├── Snapshotters and storage drivers: overlay2, native overlay, fuse-overlayfs (rootless), btrfs/zfs drivers, lazy-pull (awareness)
│   ├── Volumes, bind mounts and tmpfs mounts as mount-namespace tricks
│   ├── Image-building fundamentals: multi-stage builds, minimal bases (scratch, distroless, Alpine/musl vs Debian/glibc trade-offs), .dockerignore
│   └── Inspecting images by hand: docker save → unpack tar, read manifest.json and layer tars
│
├── 5. Container Security Primitives                        [SEC][OS]
│   ├── Capabilities in containers: default set, `--cap-drop ALL --cap-add ...`, bounding set, no_new_privs, setuid binaries inside images
│   ├── seccomp
│   │   ├── Syscall filtering with BPF; modes and return actions (ERRNO, KILL, LOG, TRAP, user notification)
│   │   ├── Docker's default profile and custom profiles
│   │   ├── Building a profile from observed syscalls (strace)
│   │   └── Kubernetes seccompProfile: RuntimeDefault
│   ├── Linux Security Modules in containers: AppArmor (docker-default), SELinux (container types, MCS labels)
│   ├── Landlock (awareness)
│   ├── User namespaces and rootless containers
│   │   ├── Why: root in the container is not root on the host
│   │   └── Limits: privileged ports, networking helpers (slirp4netns / pasta), overlay support, cgroup delegation
│   ├── Privileged containers: what `--privileged` actually grants (all capabilities, all devices, relaxed seccomp/LSM)
│   ├── Dangerous patterns: mounting the Docker socket, host PID/network/IPC namespaces, writable host mounts, CAP_SYS_ADMIN
│   ├── Shared-kernel risk: classes of container escapes (runtime bugs, kernel bugs, misconfiguration)
│   ├── Stronger isolation options: gVisor, Kata Containers, Firecracker microVMs (awareness)
│   ├── Image and supply-chain security: scanning, SBOM, signing (awareness: Trivy, cosign), non-root USER, read-only root filesystem, keeping secrets out of layers and environment
│   ├── Verifying what a container is allowed: capsh --print, /proc/self/status (Cap*, Seccomp, NoNewPrivs), checking AppArmor/SELinux labels
│   └── Defence-in-depth checklist for running a workload
│
├── 6. Runtime Stack & Standards                            [SE][OS]
│   ├── Layers: CLI (docker/podman/nerdctl/crictl) → engine/daemon → high-level runtime (containerd, CRI-O) → shim → low-level runtime (runc, crun, youki, runsc, kata) → kernel
│   ├── OCI runtime spec: config.json (process, root, mounts, linux.namespaces, linux.resources, capabilities, seccomp, hooks)
│   ├── What runc does, step by step: create namespaces → set up rootfs → pivot_root → apply cgroups → drop capabilities → apply seccomp → exec the process
│   ├── runc by hand: runc spec, edit config.json, runc run from an OCI bundle
│   ├── containerd: content store, snapshotter, tasks, containerd namespaces (e.g. moby, k8s.io), ctr and nerdctl
│   ├── CRI: Kubernetes ↔ runtime gRPC interface; crictl; dockershim removal; cri-dockerd (awareness)
│   ├── Docker architecture: dockerd → containerd → containerd-shim → runc; docker-proxy
│   ├── Podman: daemonless, conmon, rootless-first, systemd integration (awareness: Quadlet)
│   ├── What `docker run` does at the syscall level (clone flags, mounts, cgroup writes) — trace it with strace -f
│   ├── Container processes from the host's view: ps forest, /proc/<pid>/cgroup, ns links, mountinfo, root
│   ├── Logging path: stdout/stderr → shim → log driver (json-file, journald); rotation (Module 5)
│   ├── On-disk locations: /var/lib/docker, /var/lib/containerd, runtime state directories
│   ├── PID 1 in containers: init processes (tini, --init), signal forwarding, zombie reaping (Module 3)
│   └── Supervision features: restart policies, health checks
│
├── 7. Container Networking Recap & Gaps                    [CN][OS]
│   ├── Recap from 6B: netns + veth + bridge + NAT (docker0), port publishing via DNAT, embedded DNS on user-defined networks
│   ├── Network modes: bridge, host, none, container:<id>, overlay (awareness), macvlan
│   ├── Rootless networking: slirp4netns / pasta and their limitations
│   ├── Sharing a network namespace across containers (the Pod model)
│   └── Observing a container's network from the host: nsenter -n, ip netns identify, tcpdump on the veth
│
├── 8. Resource Management in Practice                      [PERF][SE]
│   ├── Docker flag → kernel mechanism mapping
│   │   ├── --memory → memory.max   ·   --memory-swap → memory.swap.max (relationship)
│   │   ├── --cpus → cpu.max   ·   --cpu-shares → cpu.weight   ·   --cpuset-cpus → cpuset.cpus
│   │   ├── --pids-limit → pids.max
│   │   ├── --device-read-bps / write-bps → io.max
│   │   └── --ulimit → per-process rlimits (not cgroups)
│   ├── Kubernetes resources → kernel
│   │   ├── CPU request → cpu.weight; CPU limit → cpu.max; memory limit → memory.max
│   │   ├── QoS classes (Guaranteed, Burstable, BestEffort), cgroup placement and oom_score_adj (Module 4)
│   │   └── CPU manager policies and cpuset pinning (awareness)
│   ├── Requests vs limits as design decisions; overcommit and noisy neighbours
│   ├── Runtime awareness pitfalls
│   │   ├── Tools that read /proc/meminfo, /proc/cpuinfo or nproc see the host, not the cgroup
│   │   ├── JVM: container-aware sizing, -XX:MaxRAMPercentage, active processor count
│   │   ├── Go: GOMAXPROCS vs CPU quota; GOMEMLIMIT
│   │   ├── Node.js, Python worker counts, thread pools sized from host CPUs
│   │   └── lxcfs (awareness) and why `free` inside a container misleads
│   ├── Page cache is charged to the cgroup; "working set" vs usage (Module 4)
│   ├── Disk and ephemeral storage limits (Module 5); log growth
│   ├── Observability: docker stats, systemd-cgtop, cgroup files, cAdvisor, PSI
│   └── Fork-bomb and runaway-process protection with pids.max
│
├── 9. Debugging & Forensics                                [PERF][OS]
│   ├── From the host: lsns, ps --forest, nsenter -t <pid> (-m -u -i -n -p -C), /proc/<pid>/{ns,cgroup,mountinfo,root,status}
│   ├── Entering a container without Docker: nsenter with the right flags
│   ├── Debugging minimal/distroless images: debug sidecars, --pid=container:X, kubectl debug (awareness)
│   ├── Exit codes: 0, 1, 125, 126, 127, 137 (SIGKILL / OOM), 139 (SIGSEGV), 143 (SIGTERM) — links to Module 3 signals
│   ├── Proving an OOM: docker inspect State.OOMKilled, memory.events, kernel log (Module 4)
│   ├── Diagnosing throttling: cpu.stat nr_throttled / throttled_usec
│   ├── "Cannot fork" / "resource temporarily unavailable": pids.max or NPROC limits
│   ├── Stuck stops: PID 1 ignoring SIGTERM; graceful shutdown handling
│   ├── Tracing: strace/perf on container PIDs from the host; tcpdump inside the netns
│   ├── Disk problems: docker system df, overlay2 growth, inode exhaustion, log rotation
│   ├── Common error messages decoded: "exec format error" (architecture mismatch), "permission denied" (userns/LSM/seccomp), "no space left on device", "OCI runtime create failed"
│   └── Core dumps in containers (core_pattern is host-global)
│
├── 10. Build Your Own Container Runtime                    [OS]
│   ├── Step 1: obtain a root filesystem (Alpine minirootfs or busybox)
│   ├── Step 2: unshare with --pid --fork --mount --uts --ipc --net (and optionally --user --map-root-user)
│   ├── Step 3: set the hostname; mount a fresh /proc; set up /dev and read-only /sys
│   ├── Step 4: pivot_root into the rootfs and unmount the old root
│   ├── Step 5: network — veth pair to a host bridge, address, default route, NAT (Module 6B)
│   ├── Step 6: cgroup v2 — create a group, set memory.max, cpu.max, pids.max, move the process in
│   ├── Step 7: drop capabilities, set no_new_privs, add a seccomp filter (stretch)
│   ├── Step 8: layered root via OverlayFS (lower image, upper writable layer)
│   ├── Step 9: lifecycle — start, exec into (nsenter), stop, and clean up (unmount, delete cgroup, remove netns/veth)
│   ├── Step 10: volumes (bind mounts), environment variables, entrypoint/command
│   ├── Implementation levels: shell script first; then C or Go using clone flags (stretch)
│   ├── Verification checklist: PID 1 in the container, different hostname, only its own interfaces, host mounts invisible, limits enforced, reduced capabilities
│   └── Compare against runc: same namespaces (lsns), same cgroup files, same config.json concepts
│
├── 11. Tie-Backs: Pods, Kubernetes & Cloud                 [SE][OS]
│   ├── Pod model: shared net/IPC/UTS namespaces via the pause (infra) container; shareProcessNamespace
│   ├── kubelet → CRI → containerd/CRI-O → runc; cgroup driver; kubepods hierarchy
│   ├── securityContext fields mapped to kernel features
│   │   ├── runAsUser/runAsGroup/runAsNonRoot → process credentials (Module 2)
│   │   ├── capabilities add/drop → capability sets
│   │   ├── allowPrivilegeEscalation → no_new_privs
│   │   ├── readOnlyRootFilesystem → read-only mount
│   │   ├── privileged, hostPID, hostNetwork, hostIPC → what is not isolated
│   │   ├── seccompProfile, appArmorProfile, seLinuxOptions → syscall and MAC controls
│   │   └── fsGroup, sysctls
│   ├── Pod Security Standards: privileged, baseline, restricted
│   ├── Eviction vs OOMKilled vs throttling (Modules 4 and 7)
│   ├── Cloud awareness: AWS ECS/EKS/Fargate (microVM-based isolation, verify), container-optimised host OS (Bottlerocket), ECR
│   └── Master table: every Docker/Kubernetes feature mapped to the Linux primitive behind it
│
└── 12. Module 7 Capstone Checkpoint
    ├── Task: Create each namespace type with unshare; verify with /proc/self/ns and lsns; explain what changed in each
    ├── Task: PID namespace — run a shell as PID 1, create zombies with and without an init, and observe reaping and signal behaviour
    ├── Task: User namespace — map yourself to root, show reduced host privilege, try a privileged operation, and inspect file ownership from both sides
    ├── Task: Mount namespace — show a private mount invisible to the host, and demonstrate shared vs private propagation
    ├── Task: Build cgroup v2 groups by hand — enforce cpu.max and read nr_throttled, force a memory.max OOM and read memory.events, enforce pids.max against a fork loop, pin with cpuset
    ├── Task: Recreate the same limits with systemd-run and compare the resulting cgroup files
    ├── Task: Build a rootfs, use chroot to show what it does and does not isolate, then switch to pivot_root with a mount namespace
    ├── Task: Layer an OverlayFS root, write inside it, and show copy-up and whiteouts on the host
    ├── Task: Inspect an image by hand (docker save → tar), find layers, manifest and config, and verify a digest with sha256sum
    ├── Task: Test capabilities — show ping needing CAP_NET_RAW and port 80 binding needing CAP_NET_BIND_SERVICE; run with all capabilities dropped
    ├── Task: Test seccomp — run with the default profile, write a deny profile for one syscall, and observe the failure
    ├── Task: Build the runtime from the 10-step design (bash first), then compare its lsns and /proc/<pid>/cgroup output with a Docker container
    ├── Task: Run a container with runc directly from an OCI bundle and map each field of config.json to what you saw by hand
    ├── Task: Start Docker containers with --memory, --cpus and --pids-limit and prove the exact cgroup files on the host match the flags
    ├── Task: Reproduce and diagnose OOMKilled (exit 137), CPU throttling, and a pids.max failure
    ├── Task: Demonstrate runtime-awareness problems (host vs cgroup CPU/memory visibility) in a JVM or Go program and fix them
    └── Task: Write a one-page "container isolation audit" listing what is isolated, what is shared with the host, and how each gap is mitigated
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | Container vs VM and the "process in a box" model | Basic | [OS][SE] | comparison table exercise |
| 2 | History: chroot, jails, zones, LXC, Docker, OCI | Basic | [SE] | reading |
| 3 | Isolation spectrum: container, gVisor, Kata, Firecracker | Advanced | [SEC][OS] | conceptual |
| 4 | Namespace syscalls: clone, unshare, setns | Intermediate | [OS] | man 2 clone, man 7 namespaces |
| 5 | Inspecting namespaces | Basic/Intermediate | [OS] | `lsns, ls -l /proc/self/ns, readlink /proc/$$/ns/pid` |
| 6 | UTS and IPC namespaces | Basic | [OS] | `unshare --uts, unshare --ipc` |
| 7 | PID namespace and PID 1 semantics | Intermediate | [OS] | `unshare --pid --fork --mount-proc bash` |
| 8 | Mount namespace and propagation | Intermediate/Advanced | [OS] | `unshare --mount, findmnt -o TARGET,PROPAGATION` |
| 9 | Network namespace (recap of 6B) | Intermediate | [OS][CN] | `ip netns add/exec` |
| 10 | User namespace and UID/GID mapping | Advanced | [OS][SEC] | `unshare --user --map-root-user, cat /proc/self/uid_map` |
| 11 | subuid/subgid and rootless setup | Advanced | [SEC][OS] | `/etc/subuid, /etc/subgid, newuidmap` |
| 12 | Cgroup and time namespaces | Advanced | [OS] | `unshare --cgroup, unshare --time` |
| 13 | Joining and sharing namespaces | Intermediate | [OS] | `nsenter -t PID -a, docker run --pid=host` |
| 14 | What namespaces do not isolate | Advanced | [OS][SEC] | conceptual |
| 15 | cgroups v1 vs v2 and detection | Intermediate | [OS] | `stat -fc %T /sys/fs/cgroup, mount -t cgroup2` |
| 16 | cgroupfs layout and creating groups by hand | Intermediate | [OS] | `mkdir /sys/fs/cgroup/demo, echo PID > cgroup.procs` |
| 17 | Enabling controllers and delegation | Advanced | [OS] | `cat cgroup.controllers, echo "+cpu +memory" > cgroup.subtree_control` |
| 18 | cpu controller: weight, max, stat | Advanced | [OS][PERF] | `cpu.weight, cpu.max, cpu.stat` |
| 19 | CPU throttling analysis | Advanced | [PERF][OS] | `grep throttled cpu.stat` |
| 20 | memory controller in containers | Advanced | [OS][PERF] | `memory.max, memory.high, memory.events, memory.stat` |
| 21 | pids controller | Intermediate | [OS][SEC] | `pids.max, pids.current` |
| 22 | io controller | Advanced | [OS][PERF] | `io.max, io.weight, io.stat` |
| 23 | cpuset controller | Advanced | [OS][PERF] | `cpuset.cpus, cpuset.mems` |
| 24 | Freezer and cgroup.kill | Advanced | [OS] | `echo 1 > cgroup.freeze, echo 1 > cgroup.kill` |
| 25 | Per-cgroup PSI | Advanced | [PERF] | `cat memory.pressure cpu.pressure io.pressure` |
| 26 | v1 to v2 name mapping | Intermediate | [OS] | mapping table |
| 27 | systemd slices, scopes and resource directives | Intermediate | [OS][PERF] | `systemd-run --scope -p MemoryMax=200M, systemd-cgls, systemd-cgtop` |
| 28 | Kubernetes cgroup driver (systemd vs cgroupfs) | Advanced | [SE][OS] | kubelet configuration (awareness) |
| 29 | chroot and its limits | Basic/Intermediate | [OS][SEC] | `chroot /rootfs /bin/sh` |
| 30 | pivot_root and building a rootfs | Intermediate/Advanced | [OS] | `pivot_root, busybox, alpine minirootfs` |
| 31 | Container mounts: /proc, /sys, /dev, masked paths | Advanced | [OS][SEC] | `mount -t proc proc /proc, mount -t tmpfs` |
| 32 | OverlayFS layers, copy-up, whiteouts | Advanced | [OS] | `mount -t overlay overlay -o lowerdir=...,upperdir=...,workdir=...` |
| 33 | Image anatomy: layers, manifest, config, digests | Intermediate | [DS/ALGO][SEC] | `docker save image -o img.tar, tar -tf img.tar` |
| 34 | Tags vs digests and mutability risks | Intermediate | [SEC][SE] | `docker images --digests` |
| 35 | Storage drivers and snapshotters | Advanced | [OS] | `docker info, ctr snapshots ls` |
| 36 | Volumes, bind mounts, tmpfs | Basic/Intermediate | [OS] | `docker run -v, --mount type=bind` |
| 37 | Image build fundamentals: multi-stage, minimal bases | Intermediate | [SE] | Dockerfile review |
| 38 | Capabilities in containers | Advanced | [SEC][OS] | `docker run --cap-drop ALL --cap-add NET_BIND_SERVICE, capsh --print` |
| 39 | no_new_privs and setuid in images | Advanced | [SEC][OS] | `--security-opt no-new-privileges, grep NoNewPrivs /proc/self/status` |
| 40 | seccomp filtering and profiles | Advanced | [SEC][OS] | `--security-opt seccomp=profile.json, grep Seccomp /proc/self/status` |
| 41 | AppArmor and SELinux for containers | Advanced | [SEC][OS] | `aa-status, ps -eZ, ls -Z` |
| 42 | Rootless containers and limitations | Advanced | [SEC][OS] | `podman run, newuidmap, slirp4netns` |
| 43 | What --privileged really does | Intermediate/Advanced | [SEC] | `docker run --privileged` in a throwaway VM, `capsh --print` |
| 44 | Docker socket and host namespace risks | Intermediate | [SEC] | `-v /var/run/docker.sock` risk analysis |
| 45 | Escape classes and kernel-sharing risk | Advanced | [SEC][OS] | conceptual, defensive study |
| 46 | Image scanning, SBOM, signing | Intermediate/Advanced | [SEC][SE] | `trivy image, cosign` (awareness) |
| 47 | Runtime stack layers | Intermediate | [SE][OS] | `docker info, containerd --version, runc --version` |
| 48 | OCI runtime spec and config.json | Advanced | [SE][OS] | `runc spec, config.json` |
| 49 | runc by hand from an OCI bundle | Advanced | [OS][SE] | `runc run, runc list` |
| 50 | containerd, ctr, nerdctl, containerd namespaces | Advanced | [SE][OS] | `ctr -n moby containers ls, nerdctl ps` |
| 51 | CRI and crictl | Advanced | [SE] | `crictl ps, crictl images` |
| 52 | Docker engine internals and docker-proxy | Intermediate | [SE][CN] | `ps -ef, grep docker` |
| 53 | Podman and daemonless design | Intermediate | [SE][SEC] | `podman ps, podman info` |
| 54 | Tracing what docker run does | Advanced | [OS] | `strace -f -e trace=clone,unshare,mount,pivot_root -p PID` |
| 55 | Container processes from the host | Intermediate | [OS] | `ps -ef --forest, cat /proc/PID/cgroup, nsenter -t PID -a` |
| 56 | Logging drivers and rotation | Intermediate | [SE][OS] | `docker logs, docker info, journalctl CONTAINER_NAME=` |
| 57 | PID 1, init processes and zombies in containers | Intermediate | [OS] | `docker run --init, tini` |
| 58 | Restart policies and health checks | Intermediate | [SE] | `--restart, --health-cmd` |
| 59 | Network modes recap and rootless networking | Intermediate | [CN][OS] | `docker network inspect, nsenter -t PID -n ip a` |
| 60 | Docker flags mapped to cgroup files | Intermediate/Advanced | [PERF][OS] | `docker run --memory 256m --cpus 0.5, cat /sys/fs/cgroup/.../memory.max` |
| 61 | Kubernetes requests/limits to cgroups and QoS | Advanced | [SE][OS][PERF] | `kubectl describe pod, cat kubepods.slice files` |
| 62 | Runtime awareness: JVM, Go, nproc, free | Advanced | [PERF][SE] | `java -XX:+PrintFlagsFinal, nproc, cat /sys/fs/cgroup/cpu.max` |
| 63 | Container observability | Intermediate | [PERF] | `docker stats, systemd-cgtop, cAdvisor` |
| 64 | Exit codes and OOM proof | Intermediate | [OS][PERF] | `docker inspect, memory.events, dmesg` |
| 65 | Diagnosing throttling and pids exhaustion | Advanced | [PERF][OS] | `cpu.stat, pids.current` |
| 66 | Debugging distroless images | Advanced | [SE] | `docker run --pid=container:X, kubectl debug` |
| 67 | Common container error messages decoded | Intermediate | [OS][SE] | error-message catalogue |
| 68 | Build-your-own runtime (shell version) | Advanced | [OS] | unshare, pivot_root, cgroups, veth |
| 69 | Runtime in C or Go with clone flags (stretch) | Advanced | [OS][SE] | man 2 clone, language bindings |
| 70 | Pod model, pause container, shared namespaces | Advanced | [SE][OS] | `crictl pods, lsns` |
| 71 | securityContext fields mapped to kernel features | Advanced | [SEC][SE] | `kubectl explain pod.spec.securityContext` |
| 72 | Pod Security Standards | Advanced | [SEC][SE] | `kubectl label namespace, pod-security.kubernetes.io` |
| 73 | Master table: Docker/Kubernetes feature to Linux primitive | Advanced | [OS][SE] | concept-map exercise |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 What a Container Is
- [ ] Why is "a container is a lightweight VM" wrong, and what is the more accurate description? **[OS]**
- [ ] Which four kernel features together create what we call a container?
- [ ] What does the kernel know about "containers"? (Hint: nothing; there is no container object.)
- [ ] What are the isolation trade-offs of containers vs gVisor vs Kata/Firecracker vs full VMs?
- [ ] Why does a shared kernel change the security model?

### 3.2 Namespaces
- [ ] What is the difference between `clone()`, `unshare()` and `setns()`?
- [ ] How can you tell from /proc whether two processes share a namespace? **[OS]**
- [ ] What happens in a PID namespace when its PID 1 exits?
- [ ] Why does a process in a new PID namespace still need a new /proc mount to see correct PIDs?
- [ ] How does the user namespace let a process be "root" without being root on the host, and what are the risks? **[SEC]**
- [ ] What do `uid_map` and `gid_map` contain, and who is allowed to write them?
- [ ] What does mount propagation control, and why can it leak mounts between namespaces?
- [ ] How does `docker exec` enter an existing container?
- [ ] What state does a namespace need to stay alive after its last process exits?
- [ ] Name three things namespaces do not isolate.

### 3.3 cgroups
- [ ] What are the key design differences between cgroups v1 and v2? **[OS]**
- [ ] Why does v2 forbid processes in internal nodes of the hierarchy while controllers are enabled?
- [ ] How do `cpu.weight` and `cpu.max` differ in what they guarantee and what they cap? **[PERF]**
- [ ] Why can a container be throttled even if average CPU is far below its limit?
- [ ] How does `memory.high` differ from `memory.max`, and when does the OOM killer act? (Module 4)
- [ ] What does `memory.oom.group` change?
- [ ] How does `pids.max` stop a fork bomb?
- [ ] How do systemd slices relate to cgroup directories?
- [ ] Why is the systemd cgroup driver recommended for Kubernetes nodes?
- [ ] Where do `docker stats` and cAdvisor get their numbers?

### 3.4 Filesystems & Images
- [ ] Why is `chroot` alone not a container boundary? **[SEC]**
- [ ] What does `pivot_root` do that `chroot` doesn't, and why does it need a mount namespace?
- [ ] How does OverlayFS present several image layers as one filesystem, and what is copy-up?
- [ ] What is a whiteout, and how does a container "delete" a file from a read-only layer?
- [ ] What is in an image manifest vs the image config, and how do digests make layers content-addressable? **[DS/ALGO][SEC]**
- [ ] Why are tags unsafe as a deployment reference, and what should you pin instead?
- [ ] Why does Dockerfile instruction order affect build cache efficiency?
- [ ] Which mounts does a container runtime create inside the container root, and why are some paths masked?

### 3.5 Security
- [ ] What does dropping all capabilities change for a typical web server, and which capability does it need to bind port 80? **[SEC]**
- [ ] How does seccomp decide which syscalls are allowed, and what happens when a blocked one is called?
- [ ] What is `no_new_privs`, and which attack does it block?
- [ ] What does `--privileged` actually grant, and why is it equivalent to root on the host in many setups?
- [ ] Why is mounting `/var/run/docker.sock` into a container dangerous?
- [ ] What are the three broad classes of container escape?
- [ ] What do rootless containers protect against, and what do they give up?
- [ ] How do AppArmor and SELinux add protection on top of capabilities and seccomp?
- [ ] Which parts of a secure workload definition belong in the image, and which in the runtime configuration?

### 3.6 Runtime Stack
- [ ] What is the role of each layer: Docker CLI, dockerd, containerd, shim, runc?
- [ ] What does the OCI runtime spec's config.json describe, and how does runc use it?
- [ ] Why did Kubernetes introduce CRI, and what changed when dockershim was removed?
- [ ] Why does the containerd shim stay running after runc exits?
- [ ] What makes Podman "daemonless", and what are the consequences for security and systemd integration?
- [ ] What is the difference between a high-level and a low-level runtime?

### 3.7 Resources & Runtime Awareness
- [ ] Which Docker flags map to which cgroup files? **[PERF]**
- [ ] Why does `--ulimit` not use cgroups?
- [ ] How do Kubernetes CPU requests and limits translate to `cpu.weight` and `cpu.max`?
- [ ] Why does a JVM or Go program behave badly in a container if it sizes itself from host CPU/memory?
- [ ] Why does `free` or `nproc` inside a container sometimes report host values?
- [ ] Why might a container be OOM-killed even if the application heap looks under the limit? (Page cache, native memory, working set.)

### 3.8 Debugging
- [ ] What does exit code 137 mean, and how do you prove an OOM kill vs an external SIGKILL?
- [ ] How do you enter a container's network namespace from the host to run `tcpdump`?
- [ ] How would you debug a distroless container that has no shell?
- [ ] Why can `docker stop` take the full timeout and end in SIGKILL?
- [ ] What does "exec format error" almost always mean?

### 3.9 Runtime From Scratch
- [ ] In what order must you create namespaces, mount /proc, pivot_root, and apply cgroups, and why?
- [ ] Which pieces of your runtime correspond to which fields of an OCI `config.json`?
- [ ] What did your runtime leave out compared with runc (seccomp, LSM, user namespaces, hooks, console handling)?

### 3.10 Tie-Back Questions
- [ ] How do Kubernetes Pods get their shared network and IPC, and which namespace/containers make that work?
- [ ] Which `securityContext` setting maps to which kernel feature?
- [ ] Which concepts from Modules 2, 3, 4, 5 and 6B directly reappear in this module, and where?

---

## 4. Capstone Checklist
- [ ] Created and inspected every namespace type by hand
- [ ] Demonstrated PID 1 behaviour, zombies and reaping
- [ ] Demonstrated user namespace mapping and its limits
- [ ] Demonstrated mount namespace isolation and propagation modes
- [ ] Enforced CPU, memory, pids and cpuset limits with cgroup v2 by hand, and read the evidence files
- [ ] Reproduced the same limits with systemd-run
- [ ] Built a rootfs; contrasted chroot with pivot_root in a mount namespace
- [ ] Used OverlayFS for a layered root and showed copy-up and whiteouts
- [ ] Unpacked an image by hand and verified a layer digest
- [ ] Tested capabilities and seccomp effects
- [ ] Built a working container runtime (shell first, then optionally C/Go)
- [ ] Ran a container with runc from an OCI bundle and mapped config.json to kernel actions
- [ ] Proved Docker flags equal cgroup file values on the host
- [ ] Reproduced and diagnosed OOMKilled, CPU throttling and pids exhaustion
- [ ] Demonstrated and fixed runtime-awareness problems in a JVM or Go program
- [ ] Wrote a container isolation audit
- [ ] One-paragraph summary, in your own words: "When I run `docker run --memory 256m --cpus 0.5 -p 8080:80 nginx`, list every Linux primitive that gets created or configured, in order, and the file or command that would prove each one on the host."

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 7 from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
