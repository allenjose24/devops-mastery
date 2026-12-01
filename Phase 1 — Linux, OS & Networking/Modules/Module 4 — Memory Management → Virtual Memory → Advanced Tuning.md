# Module 4 — Memory Management → Virtual Memory → Advanced Tuning

> Part of: DevOps Mastery Roadmap — Phase 1 (Linux + OS + Networking)
> Learning mode: Basic → Intermediate → Advanced, in one continuous ladder
> Tags: **[OS]** = Operating Systems theory · **[CN]** = Networking · **[SEC]** = Security · **[PERF]** = Performance · **[DS/ALGO]** = Data Structures & Algorithms · **[DM]** = Discrete Math / Formal Models · **[DBMS]** = Databases · **[SE]** = Software Engineering

---

## 0. How to use this file
This is a **topic map**, not a tutorial. For every leaf node:
1. Learn the concept (article/docs/man page).
2. Run the related command(s) yourself on a real Linux box/VM (use a throwaway VM: you will push it into out-of-memory on purpose).
3. Write one line in your own words explaining "why this exists."
4. Check it off.

**Prerequisites:** Module 1 (/proc, syscalls, sysctl), Module 3 (process address space, fork/COW, signals, PID 1). Memory is the resource behind the most common production incidents in containers (OOMKilled, evictions, swapping, leaks), so treat the "Tie-Backs" section as the payoff of the whole module.

**Version notes (verify against current docs while teaching):**
- cgroups v2 is the default on modern distributions; v1 file names differ (`memory.limit_in_bytes` vs `memory.max`).
- Multi-Gen LRU (MGLRU) is available in newer kernels (6.1+) and may or may not be enabled on a given distro.
- Kubernetes swap support (NodeSwap) has changed across versions; check the current release notes before stating defaults.
- Pressure Stall Information (PSI) needs kernel 4.20+.
- x86-64 uses 4-level page tables by default; 5-level exists on newer hardware/kernels.

---

## 1. Mindmap Overview

```
MODULE 4: MEMORY MANAGEMENT → VIRTUAL MEMORY → ADVANCED TUNING
│
├── 1. Memory Fundamentals                              [OS][PERF]
│   ├── Memory hierarchy: registers → L1/L2/L3 cache → RAM → SSD/NVMe → HDD → network
│   ├── Latency and capacity trade-offs (orders of magnitude, not exact numbers)
│   ├── Locality of reference: temporal and spatial
│   ├── Physical addresses vs virtual addresses
│   ├── The MMU (Memory Management Unit) and address translation in hardware
│   └── Why virtual memory exists: isolation, abstraction, overcommit, sharing
│
├── 2. Process Address Space                            [OS]
│   ├── Layout: text (code), rodata, data, bss, heap, mmap region, stack, kernel space
│   ├── Growth directions: heap up, stack down
│   ├── System calls behind allocation: brk/sbrk and mmap
│   ├── User-space allocators: malloc/free, glibc ptmalloc arenas (jemalloc/tcmalloc: awareness)
│   ├── Static vs dynamic linking, shared libraries, ldd
│   ├── Inspecting: /proc/<pid>/maps, pmap, readelf/size (awareness)
│   └── Stack: frames, stack size limit (ulimit -s), stack overflow
│
├── 3. Allocation Theory & Fragmentation                [OS][DS/ALGO]
│   ├── Contiguous allocation: fixed vs variable partitions
│   ├── Placement strategies: first fit, best fit, worst fit
│   ├── Internal vs external fragmentation
│   ├── Compaction
│   ├── Buddy allocator (power-of-two blocks, split and merge)
│   ├── Slab / SLUB allocator (object caches for kernel structures)
│   └── Swapping whole processes (historical) vs paging (modern)
│
├── 4. Paging & Address Translation                     [OS][DS/ALGO]
│   ├── Pages and frames; page size (4 KiB default)
│   ├── Page tables: single-level and why it fails (size)
│   ├── Multi-level page tables (radix tree structure; x86-64 four levels)
│   ├── Page table entry (PTE) bits: present, read/write, user/supervisor, accessed, dirty, NX
│   ├── Inverted and hashed page tables (awareness)
│   ├── Segmentation vs paging; the x86 history
│   ├── TLB: hit, miss, flush, effective access time (EAT) calculation
│   ├── Worked example: translate a virtual address using a given page table
│   └── Copy-on-write at the page level (ties back to fork in Module 3)
│
├── 5. Page Faults & Demand Paging                      [OS]
│   ├── Demand paging: map lazily, load on first touch
│   ├── Page fault types
│   │   ├── Minor — page in memory, mapping missing (no disk I/O)
│   │   ├── Major — page must be read from disk/swap
│   │   ├── Invalid — access to unmapped/protected area → SIGSEGV
│   │   └── COW fault — write to a shared copy-on-write page
│   ├── Fault handling steps (trap → kernel handler → allocate/map → resume)
│   ├── Measuring: /usr/bin/time -v, ps -o min_flt,maj_flt, perf stat (awareness)
│   └── Page fault rate as a performance signal
│
├── 6. Page Replacement & Thrashing                     [OS][DS/ALGO]
│   ├── Frame allocation and replacement scope (local vs global)
│   ├── Algorithms
│   │   ├── FIFO and Belady's anomaly
│   │   ├── Optimal (OPT) — theoretical benchmark
│   │   ├── LRU — exact vs approximations
│   │   ├── Clock / second-chance
│   │   └── NRU, LFU (awareness)
│   ├── Working set model and locality
│   ├── Thrashing: causes, symptoms, remedies
│   ├── Linux in practice: active/inactive lists, reclaim, kswapd (and MGLRU if enabled)
│   └── Hands-on: simulate reference strings and count page faults per algorithm
│
├── 7. Linux Memory Architecture                        [OS][PERF]
│   ├── Zones: DMA, DMA32, Normal (and why zones exist)
│   ├── NUMA nodes (preview in section 11)
│   ├── Kernel allocators: kmalloc, vmalloc, slab caches
│   ├── Anonymous pages vs file-backed pages
│   ├── Page cache: how file reads/writes are cached
│   ├── Buffer cache, dentry and inode caches
│   ├── tmpfs and shared memory live in RAM
│   ├── Page cache vs a database's own buffer pool (double caching, O_DIRECT)   [DBMS]
│   └── Reading /proc/meminfo field by field
│       ├── MemTotal, MemFree, MemAvailable
│       ├── Buffers, Cached, SwapCached
│       ├── Active/Inactive (anon and file)
│       ├── AnonPages, Mapped, Shmem
│       ├── Dirty, Writeback
│       ├── Slab, SReclaimable, SUnreclaim
│       ├── Committed_AS, CommitLimit
│       └── HugePages_*, AnonHugePages
│
├── 8. Measuring Memory Correctly                       [PERF]
│   ├── Tools: free, vmstat, top/htop, smem, pmap, pidstat -r, sar -r
│   ├── Per-process metrics: VSZ vs RSS vs PSS vs USS
│   ├── /proc/<pid>/status (VmSize, VmRSS, VmSwap), smaps, smaps_rollup
│   ├── "Free" vs "available": why unused RAM is wasted RAM
│   ├── Why summing RSS over-counts shared memory
│   └── Memory leak vs cache growth vs fragmentation: how to tell them apart
│
├── 9. Swap & Reclaim                                   [OS][PERF]
│   ├── Swap partition vs swap file: mkswap, swapon/swapoff, /etc/fstab
│   ├── vm.swappiness and what it really tunes
│   ├── Compressed swap alternatives: zswap and zram
│   ├── Swap thrashing and its symptoms (si/so in vmstat)
│   ├── Reclaim machinery: kswapd, direct reclaim, watermarks (min/low/high)
│   ├── Related sysctls: vm.min_free_kbytes, vm.vfs_cache_pressure
│   ├── Dirty page writeback: dirty_ratio, dirty_background_ratio, dirty_expire_centisecs
│   ├── drop_caches (what it does and why it is not a fix)
│   └── When to disable swap (and why Kubernetes historically required it off)
│
├── 10. Overcommit & the OOM Killer                     [OS][PERF]
│   ├── Overcommit policy: vm.overcommit_memory modes 0, 1, 2; vm.overcommit_ratio
│   ├── CommitLimit and Committed_AS
│   ├── Why malloc() can succeed and the process still die later
│   ├── OOM killer: when it runs, how a victim is chosen (badness score)
│   ├── Tuning: oom_score, oom_score_adj (-1000 to 1000), protecting critical services
│   ├── Reading the kernel log: dmesg / journalctl -k OOM report
│   ├── Global OOM vs cgroup-scoped OOM
│   ├── User-space OOM handlers: systemd-oomd, earlyoom (awareness)
│   ├── Exit code 137 (128 + SIGKILL) as the container signature
│   └── Hands-on: trigger and read an OOM event safely in a VM or cgroup
│
├── 11. Huge Pages & NUMA                               [OS][PERF][DBMS]
│   ├── Why huge pages: fewer TLB entries, fewer page-table levels walked
│   ├── Transparent Huge Pages (THP): always / madvise / never
│   ├── Explicit huge pages: hugetlbfs, vm.nr_hugepages, 2 MiB and 1 GiB
│   ├── Trade-offs: latency spikes, memory bloat, fragmentation
│   ├── Why some databases recommend disabling THP   [DBMS]
│   ├── NUMA basics: local vs remote memory access cost
│   ├── Tools: numactl, numastat, lscpu
│   └── Policies: bind, interleave, preferred; automatic NUMA balancing (awareness)
│
├── 12. Memory-Mapped I/O & Shared Memory               [OS]
│   ├── mmap: anonymous vs file-backed, private vs shared
│   ├── msync, madvise, mlock/mlockall (pinning pages)
│   ├── POSIX shared memory, /dev/shm, memfd (awareness)
│   ├── Kernel Samepage Merging (KSM) — awareness
│   ├── Copy-on-write revisited with mmap private mappings
│   └── Why shared libraries are cheap (shared file-backed pages)
│
├── 13. Memory Protection & Security                    [SEC][OS]
│   ├── Page-level permissions and the NX (no-execute) bit; W^X principle
│   ├── ASLR and kernel.randomize_va_space; KASLR (awareness)
│   ├── Memory corruption classes: buffer overflow, use-after-free, double free
│   ├── Defences: stack canaries, RELRO, PIE, fortify (awareness of compiler flags)
│   ├── Reading a segmentation fault: dmesg segfault line, core dump, gdb basics
│   ├── Spectre/Meltdown-class issues and KPTI performance cost (awareness)   [PERF]
│   ├── mprotect and sandboxing ideas
│   └── Process isolation as a security boundary (and why containers share a kernel)
│
├── 14. Memory in Application Runtimes                  [SE][PERF]
│   ├── Stack vs heap in practice; leaks vs bloat
│   ├── C/C++ tooling: valgrind, AddressSanitizer, heaptrack (awareness)
│   ├── Garbage-collected runtimes: JVM heap flags (-Xms, -Xmx), metaspace, GC logs
│   ├── JVM and container awareness (percentage-based heap sizing)
│   ├── Go (GOMEMLIMIT) and Python (reference counting + GC) awareness
│   ├── Why Jenkins, Maven and other JVM tools need explicit memory settings
│   └── Native memory vs heap memory (why a JVM can exceed -Xmx)
│
├── 15. cgroup Memory Controller & Pressure Metrics     [OS][PERF]
│   ├── cgroups v2 memory files
│   │   ├── memory.max — hard limit (OOM when exceeded)
│   │   ├── memory.high — throttle threshold
│   │   ├── memory.min / memory.low — protection
│   │   ├── memory.swap.max
│   │   ├── memory.current and memory.stat
│   │   └── memory.events (high, max, oom, oom_kill)
│   ├── Page cache is charged to the cgroup
│   ├── "Working set" memory vs raw usage
│   ├── PSI: /proc/pressure/memory (some vs full)
│   ├── v1 vs v2 naming differences (awareness)
│   └── systemd resource directives: MemoryMax=, MemoryHigh=, MemorySwapMax=
│
├── 16. Triage & Tuning Playbook                        [PERF][OS]
│   ├── USE method for memory: Utilisation, Saturation (swap activity, PSI, reclaim), Errors (OOM)
│   ├── Step-by-step: is memory the problem? → who uses it? → leak or cache? → fix
│   ├── Tools: vmstat 1, sar -B, slabtop, /proc/slabinfo, pidstat -r, smem, numastat
│   ├── Kernel memory growth (slab leaks) vs userspace leaks
│   ├── eBPF/bcc tools (awareness): memleak, cachestat, oomkill
│   ├── sysctl tuning checklist and risks of each knob
│   └── Writing a memory-incident runbook
│
├── 17. Tie-Backs to Containers, Kubernetes & Cloud     [OS][SE][PERF]
│   ├── Docker: --memory, --memory-swap, --oom-kill-disable, exit code 137
│   ├── Kubernetes requests vs limits: how limits become memory.max
│   ├── QoS classes (Guaranteed, Burstable, BestEffort) and their oom_score_adj values
│   ├── OOMKilled (kernel/cgroup) vs Evicted (kubelet) — different mechanisms
│   ├── Kubelet eviction thresholds and node allocatable memory
│   ├── Swap on Kubernetes nodes (version-dependent; verify)
│   ├── Huge pages as a Kubernetes resource (awareness)
│   ├── Sizing JVM/Go/Node workloads inside limits
│   └── Cloud awareness: memory-optimised instance families on AWS, and why memory-to-vCPU ratio matters
│
└── 18. Module 4 Capstone Checkpoint
    ├── Task: Write a small C program that allocates memory gradually, and watch VSZ, RSS, and page faults change via /proc and /usr/bin/time -v
    ├── Task: mmap a large file and compare minor vs major faults on first and second read (page cache effect)
    ├── Task: Hand-translate five virtual addresses with a given two-level page table, and compute effective access time with a given TLB hit ratio
    ├── Task: Build a page-replacement simulator (FIFO, LRU, OPT, Clock) and demonstrate Belady's anomaly with FIFO
    ├── Task: Trigger the OOM killer in a VM, read the dmesg report line by line, then protect a critical process with oom_score_adj
    ├── Task: Create a cgroup v2 with memory.max, run a memory hog inside it, and observe memory.events (oom_kill increments)
    ├── Task: Enable zram swap, create memory pressure, and compare behaviour using vmstat and /proc/pressure/memory
    └── Task: Write a one-page "node under memory pressure" incident runbook with decision steps and commands
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | Memory hierarchy and locality | Basic | [OS][PERF] | `lscpu`, `getconf -a` |
| 2 | Physical vs virtual addresses, role of the MMU | Basic | [OS] | conceptual |
| 3 | Process address space layout | Basic/Intermediate | [OS] | `/proc/<pid>/maps`, `pmap <pid>` |
| 4 | brk/sbrk and mmap; malloc and free | Intermediate | [OS][SE] | `strace -e brk,mmap,munmap <cmd>` |
| 5 | Shared libraries and dynamic linking | Intermediate | [OS][SE] | `ldd, readelf -d` |
| 6 | Stack frames and stack limits | Intermediate | [OS] | `ulimit -s` |
| 7 | Contiguous allocation and fragmentation | Basic/Intermediate | [OS][DS/ALGO] | exercises |
| 8 | Buddy and slab allocators | Advanced | [OS][DS/ALGO] | `cat /proc/buddyinfo`, `slabtop` |
| 9 | Paging and page tables | Intermediate | [OS] | conceptual, worked examples |
| 10 | Multi-level page tables and PTE bits | Advanced | [OS][DS/ALGO] | conceptual |
| 11 | TLB and effective access time | Advanced | [OS][PERF] | calculation exercises |
| 12 | Demand paging and page fault types | Intermediate | [OS] | `/usr/bin/time -v`, `ps -o min_flt,maj_flt` |
| 13 | Segmentation faults and invalid access | Intermediate | [OS][SEC] | `dmesg`, `gdb` |
| 14 | Page replacement: FIFO, LRU, OPT, Clock | Intermediate | [OS][DS/ALGO] | simulator exercise |
| 15 | Belady's anomaly, working set, thrashing | Advanced | [OS] | simulator exercise |
| 16 | Linux zones, anon vs file-backed pages | Intermediate | [OS] | `cat /proc/zoneinfo` |
| 17 | Page cache behaviour | Intermediate | [OS][PERF] | `free -h`, `vmtouch` (awareness) |
| 18 | Reading /proc/meminfo | Intermediate | [OS][PERF] | `cat /proc/meminfo` |
| 19 | free vs available memory | Basic | [PERF] | `free -h` |
| 20 | VSZ vs RSS vs PSS vs USS | Intermediate | [PERF] | `ps aux, smem, /proc/<pid>/smaps_rollup` |
| 21 | Swap setup and swappiness | Intermediate | [OS][PERF] | `swapon --show, mkswap, sysctl vm.swappiness` |
| 22 | zswap and zram | Advanced | [PERF] | `zramctl`, `/sys/module/zswap` |
| 23 | Reclaim, kswapd, watermarks | Advanced | [OS][PERF] | `/proc/vmstat`, `sysctl vm.min_free_kbytes` |
| 24 | Dirty page writeback tuning | Advanced | [PERF][DBMS] | `sysctl vm.dirty_ratio vm.dirty_background_ratio` |
| 25 | Overcommit modes and CommitLimit | Advanced | [OS] | `sysctl vm.overcommit_memory`, `grep Commit /proc/meminfo` |
| 26 | OOM killer and oom_score_adj | Intermediate/Advanced | [OS][PERF] | `cat /proc/<pid>/oom_score, dmesg` |
| 27 | systemd-oomd and earlyoom | Advanced | [OS] | `oomctl` |
| 28 | Huge pages and THP | Advanced | [OS][PERF][DBMS] | `cat /sys/kernel/mm/transparent_hugepage/enabled` |
| 29 | NUMA topology and policies | Advanced | [OS][PERF] | `numactl --hardware, numastat` |
| 30 | mmap, msync, madvise, mlock | Advanced | [OS] | man 2 mmap |
| 31 | Shared memory and tmpfs | Intermediate | [OS] | `df -h /dev/shm`, `ipcs -m` |
| 32 | NX bit, ASLR, memory-safety defences | Advanced | [SEC] | `sysctl kernel.randomize_va_space` |
| 33 | Memory corruption classes (overview) | Advanced | [SEC][SE] | conceptual |
| 34 | JVM heap and native memory in containers | Intermediate/Advanced | [SE][PERF] | `java -Xmx, -XX:MaxRAMPercentage` |
| 35 | Leak-hunting tools | Advanced | [SE][PERF] | `valgrind`, `heaptrack` (awareness) |
| 36 | cgroups v2 memory controller | Advanced | [OS][PERF] | `/sys/fs/cgroup/<grp>/memory.max, memory.events` |
| 37 | Pressure Stall Information (PSI) | Advanced | [OS][PERF] | `cat /proc/pressure/memory` |
| 38 | Memory triage workflow (USE method) | Advanced | [PERF] | `vmstat 1, sar -B, pidstat -r` |
| 39 | Docker memory flags and exit code 137 | Intermediate | [OS][SE] | `docker run --memory 256m` |
| 40 | Kubernetes limits, QoS classes, OOMKilled vs Evicted | Advanced | [OS][SE] | `kubectl describe pod`, `kubectl top` |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 Virtual Memory Basics
- [ ] Why does every process believe it owns a huge contiguous address space, and who creates that illusion? **[OS]**
- [ ] What does the kernel gain by mapping memory lazily instead of allocating everything up front?
- [ ] What is the difference between the text, data, bss and heap segments, and which ones are backed by the executable file?
- [ ] Why are shared libraries cheap in memory even if 100 processes use them?

### 3.2 Paging & Translation
- [ ] Why would a single flat page table for a 64-bit address space be impossible, and how do multi-level tables fix it? **[OS][DS/ALGO]**
- [ ] What does the TLB cache, and what has to happen to it on a context switch?
- [ ] Given a TLB hit ratio and access times, how do you compute effective access time?
- [ ] What exactly is a page fault, and why is it not always an error?
- [ ] What is the difference between a minor and a major page fault, and how would you spot each one?

### 3.3 Replacement & Reclaim
- [ ] Why can FIFO give more page faults with more frames (Belady's anomaly) but LRU cannot? **[OS][DS/ALGO]**
- [ ] Why does Linux use approximations of LRU instead of exact LRU?
- [ ] What is thrashing, and what two measurements would reveal it quickly?
- [ ] What does `kswapd` do, and when does a process have to do "direct reclaim" itself?

### 3.4 Reading the Numbers
- [ ] Why does `free` show almost no "free" memory on a healthy server, and what number should you watch instead? **[PERF]**
- [ ] Why is summing RSS across processes wrong, and which metric fixes that?
- [ ] How can you tell a memory leak apart from growing page cache?
- [ ] What do the `si` and `so` columns in `vmstat` tell you?

### 3.5 Swap, Overcommit & OOM
- [ ] What does `vm.swappiness` actually change, and what does setting it to 0 not do?
- [ ] Why can `malloc()` succeed on a machine that doesn't have the memory? **[OS]**
- [ ] How does the OOM killer decide which process dies, and how does `oom_score_adj` shift that choice?
- [ ] Why does exit code 137 appear when a container is OOM-killed? (Connect it to signals from Module 3.)
- [ ] What is the difference between a global OOM and a cgroup OOM?

### 3.6 Huge Pages, NUMA & Mapping
- [ ] How do huge pages reduce TLB pressure, and why can THP still hurt tail latency? **[PERF][DBMS]**
- [ ] What is the cost of accessing remote NUMA memory, and how would you notice it?
- [ ] What is the difference between a private and a shared `mmap`?

### 3.7 Security & Runtimes
- [ ] What do NX and ASLR each prevent, and why do you need both? **[SEC]**
- [ ] What is the difference between a stack buffer overflow and a use-after-free?
- [ ] Why can a JVM use more memory than `-Xmx`, and how does that matter inside a container limit? **[SE]**

### 3.8 cgroups, Pressure & Orchestration
- [ ] What happens when a cgroup crosses `memory.high` vs `memory.max`?
- [ ] Why does page cache count toward a container's memory usage, and why can that look like a leak?
- [ ] What does PSI "some" vs "full" mean for memory pressure?
- [ ] Why is "OOMKilled" a different event from "Evicted" in Kubernetes, and who performs each? **[OS][SE]**
- [ ] How do Kubernetes QoS classes map to `oom_score_adj`, and what does that decide?

### 3.9 Tie-Back Questions
- [ ] Which concepts from Module 3 (fork/COW, signals, PID 1) reappear in this module?
- [ ] How does the memory controller you studied here become the "resource limit" you will set in Docker and Kubernetes?
- [ ] How would you size a Jenkins or Maven JVM on an EC2 instance so it doesn't trigger the OOM killer?

---

## 4. Capstone Checklist
- [ ] Wrote and observed a gradual-allocation program (VSZ vs RSS vs faults)
- [ ] Compared cold vs warm file reads to prove the page cache effect (minor vs major faults)
- [ ] Hand-translated virtual addresses and computed effective access time
- [ ] Built a page-replacement simulator and reproduced Belady's anomaly
- [ ] Triggered and decoded an OOM-killer log, then protected a service via `oom_score_adj`
- [ ] Limited a cgroup v2 with `memory.max` and observed `memory.events`
- [ ] Enabled zram and compared behaviour under pressure using `vmstat` and PSI
- [ ] Wrote a memory-pressure incident runbook
- [ ] One-paragraph summary, in your own words: "When a process asks for memory and later the system runs out, what exactly happens, from malloc() to the OOM killer or an evicted pod, and which kernel mechanisms are involved at each step?"

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 4 from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
