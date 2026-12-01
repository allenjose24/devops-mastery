# Module 3 — Processes → Scheduling → Concurrency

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

**Prerequisites:** Module 1 (syscalls, /proc, systemd basics) and Module 2 (process credentials: real/effective UID). A process is the thing every permission check, signal and resource limit is attached to.

**Version note:** Linux scheduler internals changed in recent kernels (the CFS scheduler was replaced by EEVDF starting with kernel 6.6). Any teaching of "how Linux picks the next task" should state which kernel version it describes and verify against current kernel documentation.

---

## 1. Mindmap Overview

```
MODULE 3: PROCESSES → SCHEDULING → CONCURRENCY
│
├── 1. Process Fundamentals                             [OS: process abstraction]
│   ├── Program vs process (static file vs running instance)
│   ├── Process identity: PID, PPID, PGID, SID, UID/GID (ties to Module 2)
│   ├── The process tree: PID 1 (systemd/init), pstree
│   ├── Process Control Block (PCB) — what the kernel stores per process
│   ├── Process address space layout (text, data, bss, heap, stack, mmap regions)
│   ├── Process states
│   │   ├── R — running/runnable
│   │   ├── S — interruptible sleep
│   │   ├── D — uninterruptible sleep (usually I/O wait)
│   │   ├── T — stopped (job control or ptrace)
│   │   ├── Z — zombie (exited, not yet reaped)
│   │   └── I — idle kernel thread
│   ├── State transition diagram (new → ready → running → waiting → terminated)
│   └── Process creation model
│       ├── fork() — duplicate the parent
│       ├── exec() family — replace the program image
│       ├── wait()/waitpid() — parent collects exit status
│       ├── exit() and exit codes
│       ├── Copy-on-write (COW) optimisation
│       └── clone() — the Linux syscall behind fork and threads
│
├── 2. Inspecting Processes                             [OS][PERF]
│   ├── ps (aux, -ef, -eo custom columns, --forest)
│   ├── top / htop (fields: PR, NI, VIRT, RES, SHR, %CPU, %MEM, S)
│   ├── pgrep, pidof, pstree, pidstat
│   ├── lsof, fuser — what files/ports a process holds
│   ├── /proc/<pid>/ deep dive
│   │   ├── status, stat, cmdline, environ
│   │   ├── fd/ (open file descriptors), cwd, exe, root
│   │   ├── maps, smaps (memory layout; preview Module 4)
│   │   ├── limits, cgroup, ns/ (namespaces; preview Module 7)
│   │   └── wchan, stack (what a sleeping process waits on)
│   └── Load average: what the three numbers really mean (runnable + D-state tasks)
│
├── 3. Job Control, Sessions & Daemons                  [OS: terminals, sessions]
│   ├── Foreground vs background: &, Ctrl+C, Ctrl+Z, jobs, fg, bg
│   ├── Surviving logout: nohup, disown, setsid
│   ├── Terminal multiplexers: tmux, screen (practical for remote servers)
│   ├── Process groups, sessions, controlling terminal (TTY)
│   ├── What a daemon is (no controlling terminal, double-fork pattern)
│   └── Modern approach: let systemd supervise instead of self-daemonising
│
├── 4. Signals                                          [OS: asynchronous notification]
│   ├── What a signal is and how the kernel delivers it
│   ├── Key signals
│   │   ├── SIGTERM (15) — polite termination request
│   │   ├── SIGKILL (9) — cannot be caught or ignored
│   │   ├── SIGINT (2) — Ctrl+C
│   │   ├── SIGHUP (1) — hangup / reload config convention
│   │   ├── SIGSTOP / SIGCONT — pause and resume (SIGSTOP uncatchable)
│   │   ├── SIGCHLD — child changed state
│   │   ├── SIGUSR1 / SIGUSR2 — application-defined
│   │   ├── SIGPIPE — write to a closed pipe
│   │   └── SIGSEGV / SIGBUS — memory faults (preview Module 4)
│   ├── Sending: kill, killall, pkill, kill -l
│   ├── Handling: default action, ignore, custom handler
│   ├── Shell: trap command for cleanup in scripts
│   ├── Graceful shutdown pattern (catch SIGTERM → finish work → exit)
│   └── Signals and containers: how `docker stop` and Kubernetes pod termination use them
│
├── 5. Zombies, Orphans & Reaping                       [OS: process lifecycle]
│   ├── Zombie: exited child whose parent has not called wait()
│   ├── Orphan: parent died first; reparented to PID 1 (or a subreaper)
│   ├── Why zombies cannot be killed (they are already dead) and how to clear them
│   ├── Uninterruptible sleep (D state): causes and diagnosis
│   ├── Why PID 1 must reap children (and why containers need an init like tini)
│   └── Detecting: ps -eo pid,ppid,stat,cmd | grep ' Z'
│
├── 6. CPU Scheduling Theory                            [OS][DS/ALGO]
│   ├── CPU burst vs I/O burst; CPU-bound vs I/O-bound processes
│   ├── Schedulers: long-term, medium-term, short-term; the dispatcher
│   ├── Context switch: what is saved/restored and why it costs time
│   ├── Preemptive vs non-preemptive scheduling
│   ├── Metrics: CPU utilisation, throughput, turnaround, waiting, response time
│   ├── Algorithms
│   │   ├── FCFS (and the convoy effect)
│   │   ├── SJF / SRTF (optimal average waiting time, needs burst prediction)
│   │   ├── Round Robin (time quantum trade-offs)
│   │   ├── Priority scheduling (starvation and aging)
│   │   ├── Multilevel Queue and Multilevel Feedback Queue (MLFQ)
│   │   └── Lottery / stride scheduling (awareness)
│   ├── Hands-on: draw Gantt charts and compute averages by hand for each algorithm
│   └── Data structures behind schedulers: queues, heaps, red-black trees
│
├── 7. Scheduling in Linux                              [OS][PERF]
│   ├── Scheduling classes and policies
│   │   ├── SCHED_OTHER / SCHED_NORMAL — default time-sharing
│   │   ├── SCHED_BATCH, SCHED_IDLE — low-priority work
│   │   ├── SCHED_FIFO, SCHED_RR — real-time policies
│   │   └── SCHED_DEADLINE — earliest-deadline-first
│   ├── The fair scheduler
│   │   ├── CFS concepts: virtual runtime (vruntime), weights, red-black tree
│   │   └── EEVDF (replaced CFS from kernel 6.6) — verify version-specific details
│   ├── Priorities: nice values (-20 to 19), renice, nice
│   ├── Real-time priorities and chrt
│   ├── I/O priority: ionice and I/O scheduling classes
│   ├── CPU affinity and topology: taskset, lscpu, numactl, NUMA basics
│   ├── Per-CPU run queues and load balancing between cores
│   ├── Observing scheduling: vmstat (r, b, cs), pidstat -w (voluntary vs involuntary switches), /proc/<pid>/sched
│   └── Interrupts and softirqs competing with processes for CPU time
│
├── 8. Threads                                          [OS: multithreading]
│   ├── Process vs thread (shared address space, separate stacks/registers)
│   ├── Kernel threads vs user threads; 1:1 vs M:N models
│   ├── Linux model: threads are tasks created by clone() with sharing flags
│   ├── TID vs PID; /proc/<pid>/task/
│   ├── Viewing threads: ps -eLf, top -H
│   ├── Kernel threads in ps output ([kthreadd], [ksoftirqd/N], [kworker/...])
│   ├── pthreads basics: create, join, detach
│   └── Thread-local storage; why threads are cheaper than processes but riskier
│
├── 9. Inter-Process Communication (IPC)                [OS][CN]
│   ├── Anonymous pipes (the shell `|`)
│   ├── Named pipes (FIFOs): mkfifo
│   ├── Signals as minimal IPC
│   ├── Shared memory: POSIX shm, /dev/shm, mmap
│   ├── Message queues and semaphores (POSIX and System V): ipcs, ipcrm
│   ├── Unix domain sockets (e.g. /var/run/docker.sock): ss -x
│   ├── Network sockets as IPC across machines (preview Module 6)
│   └── Comparison: speed, direction, scope, and persistence of each mechanism
│
├── 10. Concurrency Fundamentals                        [OS][DS/ALGO]
│   ├── Concurrency vs parallelism
│   ├── Race conditions and shared mutable state
│   ├── Critical section problem; three requirements (mutual exclusion, progress, bounded waiting)
│   ├── Hardware support: atomic operations, test-and-set, compare-and-swap (CAS)
│   ├── Synchronisation primitives
│   │   ├── Mutex / lock
│   │   ├── Spinlock (and when spinning beats sleeping)
│   │   ├── Semaphores (binary and counting)
│   │   ├── Condition variables and monitors
│   │   └── futex — the Linux building block under pthread mutexes
│   ├── Classic problems
│   │   ├── Producer–consumer (bounded buffer)
│   │   ├── Readers–writers
│   │   └── Dining philosophers
│   ├── Lock-free ideas and memory ordering (awareness only)
│   └── File locking between processes: flock, lockf, lockfiles (and their pitfalls)
│
├── 11. Deadlock, Livelock & Starvation                 [OS][DM][DBMS]
│   ├── The four Coffman conditions (mutual exclusion, hold-and-wait, no preemption, circular wait)
│   ├── Resource allocation graph and cycle detection (graph theory)
│   ├── Strategies: prevention, avoidance (Banker's algorithm), detection, recovery
│   ├── Livelock and starvation: how they differ from deadlock
│   ├── Priority inversion and priority inheritance (Mars Pathfinder case study)
│   ├── Deadlocks in databases (preview of DBMS transactions)
│   └── Diagnosing a hung process: strace, /proc/<pid>/stack and wchan, gdb attach (awareness)
│
├── 12. Resource Limits & Control                       [OS][PERF]
│   ├── ulimit (soft vs hard limits), prlimit, /etc/security/limits.conf
│   ├── Key limits: open files (NOFILE), processes (NPROC), core size, stack size
│   ├── File descriptors: 0/1/2, descriptor table, "Too many open files" errors
│   ├── System-wide ceilings: fs.file-max, kernel.pid_max, kernel.threads-max
│   ├── Core dumps: core_pattern, coredumpctl
│   └── Fork bomb concept and defence (NPROC limits, systemd TasksMax)
│
├── 13. systemd Process Management                      [OS]
│   ├── Service types: simple, forking, oneshot, notify, exec
│   ├── Restart policies and timers: Restart=, RestartSec=, StartLimitBurst
│   ├── Stopping: KillMode, KillSignal, TimeoutStopSec, ExecStop
│   ├── Resource directives: Nice=, CPUAffinity=, CPUQuota=, MemoryMax=, TasksMax=
│   ├── Slices and per-service cgroups: systemd-cgls, systemd-cgtop
│   ├── Running one-off processes under control: systemd-run
│   └── Scheduling jobs: cron, anacron, at, systemd timers (with flock to prevent overlap)
│
├── 14. Debugging & Performance Triage for Processes    [PERF][OS]
│   ├── Method: is it CPU, memory, I/O, or lock contention?
│   ├── High load but low CPU usage (D-state / I/O wait)
│   ├── Runaway process hunting: top, ps sorted output, pidstat
│   ├── Attach and observe: strace -p, strace -c, lsof -p, perf top (awareness)
│   ├── Context-switch storms and CPU throttling signs
│   └── Postmortem: reading a core dump or journal entry after a crash
│
├── 15. Tie-Backs to Containers & Orchestration         [OS][SE]
│   ├── PID namespace: why the container's main process is PID 1
│   ├── SIGTERM → grace period → SIGKILL in `docker stop` and Kubernetes terminationGracePeriodSeconds
│   ├── Zombie reaping in containers (docker run --init, tini)
│   ├── CPU requests/limits → CFS weights (shares) and quota; CPU throttling
│   ├── cpuset and CPU pinning (docker --cpuset-cpus, Kubernetes CPU manager awareness)
│   └── Health checks and restart policies as supervised-process logic
│
└── 16. Module 3 Capstone Checkpoint
    ├── Task: Write a small program (C or Python) that forks a child, execs a command in it, and waits for the exit status
    ├── Task: Deliberately create a zombie, observe it in ps, then make the parent reap it
    ├── Task: Write a service that traps SIGTERM, finishes its current work and exits cleanly; run it under systemd and verify graceful stop
    ├── Task: Demonstrate a race condition on a shared counter with threads, then fix it with a mutex and compare results
    ├── Task: Reproduce a two-lock deadlock, detect it, and fix it by enforcing a lock ordering
    ├── Task: Build a Round Robin / FCFS / SJF simulator and compare average waiting time on the same workload
    └── Task: Use nice, taskset and a systemd CPUQuota to prove how a CPU hog is throttled while a high-priority task stays responsive
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | Program vs process, PID/PPID, process tree | Basic | [OS] | `ps, pstree, echo $$` |
| 2 | Process states and the state diagram | Basic | [OS] | `ps -eo pid,stat,cmd`, `top` |
| 3 | Process Control Block and address space layout | Basic/Intermediate | [OS] | `/proc/<pid>/status`, `/proc/<pid>/maps` |
| 4 | Inspecting processes: ps, top, htop | Basic | [OS][PERF] | `ps aux, top, htop` |
| 5 | Load average meaning | Intermediate | [PERF] | `uptime, cat /proc/loadavg` |
| 6 | fork / exec / wait / exit | Intermediate | [OS] | `strace -f`, man 2 fork |
| 7 | Copy-on-write and clone() | Advanced | [OS] | man 2 clone |
| 8 | Job control and background processes | Basic | [OS] | `&, jobs, fg, bg, nohup, disown` |
| 9 | Sessions, process groups, TTY, daemons | Intermediate | [OS] | `ps -eo pid,pgid,sid,tty,cmd`, `setsid` |
| 10 | tmux / screen for remote work | Basic | — | `tmux, screen` |
| 11 | Signals and key signal meanings | Basic/Intermediate | [OS] | `kill -l, kill -TERM, pkill` |
| 12 | Signal handling and trap in shell | Intermediate | [OS] | `trap 'cleanup' TERM INT` |
| 13 | Graceful shutdown pattern | Intermediate/Advanced | [OS][SE] | `systemctl stop`, `docker stop` |
| 14 | Zombies, orphans, reaping, subreaper | Intermediate | [OS] | `ps -eo pid,ppid,stat,cmd` |
| 15 | D-state (uninterruptible sleep) diagnosis | Advanced | [OS][PERF] | `/proc/<pid>/wchan`, `/proc/<pid>/stack` |
| 16 | Scheduler types, context switch, metrics | Intermediate | [OS] | `vmstat 1, pidstat -w` |
| 17 | FCFS, SJF/SRTF, Round Robin, Priority, MLFQ | Intermediate | [OS][DS/ALGO] | pen-and-paper Gantt charts |
| 18 | nice, renice, chrt, ionice | Intermediate | [OS][PERF] | `nice -n 10, renice, chrt -f 50, ionice -c3` |
| 19 | Linux scheduling classes and fair scheduler (CFS → EEVDF) | Advanced | [OS][PERF] | `/proc/<pid>/sched`, `chrt -m` |
| 20 | CPU affinity and NUMA | Advanced | [OS][PERF] | `taskset, lscpu, numactl --hardware` |
| 21 | Threads vs processes, kernel threads | Intermediate | [OS] | `ps -eLf, top -H, ls /proc/<pid>/task` |
| 22 | pthreads basics | Intermediate | [OS] | `gcc -pthread`, man 7 pthreads |
| 23 | Pipes and FIFOs | Basic/Intermediate | [OS] | `mkfifo`, shell pipe operator, `ls -l /proc/self/fd` |
| 24 | Shared memory, message queues, semaphores | Advanced | [OS] | `ipcs, ipcrm, ls /dev/shm` |
| 25 | Unix domain sockets and network sockets as IPC | Intermediate | [OS][CN] | `ss -x, ss -tulpn` |
| 26 | Race conditions and critical sections | Intermediate | [OS][DS/ALGO] | thread demo in C/Python |
| 27 | Mutex, spinlock, semaphore, condition variable | Advanced | [OS][DS/ALGO] | pthread API, man 7 futex |
| 28 | Producer–consumer, readers–writers, dining philosophers | Advanced | [OS][DS/ALGO] | exercises |
| 29 | Deadlock: Coffman conditions, RAG, Banker's algorithm | Advanced | [OS][DM] | exercises on paper |
| 30 | Priority inversion and inheritance | Advanced | [OS] | case study |
| 31 | File locking between processes | Intermediate | [OS] | `flock, lockf` |
| 32 | Deadlocks in databases (preview) | Advanced | [DBMS][OS] | conceptual |
| 33 | ulimit, prlimit, limits.conf, fd exhaustion | Intermediate | [OS][PERF] | `ulimit -a, prlimit, lsof -p` |
| 34 | System-wide ceilings and core dumps | Advanced | [OS][PERF] | `sysctl kernel.pid_max, coredumpctl` |
| 35 | systemd service types and restart/stop behaviour | Intermediate | [OS] | `Type=, Restart=, KillMode=` |
| 36 | systemd resource control and cgroups preview | Advanced | [OS][PERF] | `CPUQuota=, MemoryMax=, systemd-cgls` |
| 37 | cron, anacron, at, systemd timers | Basic/Intermediate | — | `crontab -e, systemctl list-timers` |
| 38 | Triage: CPU vs memory vs I/O vs lock contention | Advanced | [PERF][OS] | `top, vmstat, pidstat, strace -p` |
| 39 | Containers: PID 1, SIGTERM, zombies, CPU throttling | Advanced | [OS][SE] | `docker run --init`, `--cpus` |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 Process Basics
- [ ] What exactly does the kernel store in a PCB, and where can you see part of it from userspace? **[OS]**
- [ ] Why is "fork then exec" split into two syscalls instead of one "spawn" call?
- [ ] How does copy-on-write make fork() cheap?
- [ ] What does the D state mean, and why can't even SIGKILL remove a process stuck in it?

### 3.2 Signals & Lifecycle
- [ ] Why can't SIGKILL and SIGSTOP be caught, and what does that guarantee to the system?
- [ ] What happens to a child process's exit status if the parent never calls wait()?
- [ ] Why do many daemons reload their config on SIGHUP?
- [ ] What happens inside a container if the main process ignores SIGTERM?

### 3.3 Scheduling
- [ ] For a given set of burst times, which algorithm gives the lowest average waiting time, and why? **[OS][DS/ALGO]**
- [ ] What is the convoy effect and how does Round Robin avoid it?
- [ ] How does aging fix starvation in priority scheduling?
- [ ] What is vruntime, and why does a sleeping process get to run soon after it wakes? **[OS]**
- [ ] Why is a high load average with low CPU usage a sign of I/O trouble rather than CPU trouble? **[PERF]**

### 3.4 Threads & IPC
- [ ] What do threads share, and what do they keep private?
- [ ] Why does Linux not distinguish between threads and processes at the kernel level?
- [ ] When would you choose a Unix domain socket over a pipe or shared memory?

### 3.5 Concurrency & Deadlock
- [ ] Why does `counter++` from two threads lose updates even on a single-core CPU?
- [ ] When is a spinlock better than a mutex, and when is it a disaster?
- [ ] Which Coffman condition is easiest to break in practice, and how (lock ordering)? **[OS][DM]**
- [ ] How does a cycle in a resource allocation graph relate to deadlock? **[DM]**
- [ ] What was the cause of the Mars Pathfinder resets, and what fixed it?

### 3.6 Tie-Back Questions
- [ ] How do Kubernetes CPU limits turn into scheduler behaviour on the node, and why can that cause throttling even when the node looks idle?
- [ ] Why does a process run as PID 1 in a container behave differently from the same process on a normal host?
- [ ] How does `terminationGracePeriodSeconds` relate to what you learned about SIGTERM and SIGKILL?

---

## 4. Capstone Checklist
- [ ] Wrote a fork/exec/wait program and traced it with `strace -f`
- [ ] Created and cleaned up a zombie process, and explained it using ps and /proc
- [ ] Built a service that handles SIGTERM gracefully under systemd, with Restart and stop-timeout settings verified
- [ ] Showed a race condition, fixed it with a mutex, and compared outputs
- [ ] Reproduced and fixed a deadlock using lock ordering
- [ ] Wrote a scheduling simulator (FCFS, SJF, Round Robin) and compared average waiting times
- [ ] Demonstrated nice/taskset/CPUQuota effects with a CPU-hog test
- [ ] Diagnosed a "high load, low CPU" situation using vmstat and /proc/<pid>/wchan
- [ ] One-paragraph summary, in your own words: "What happens, step by step, from typing a command in the shell to that command's process running, being scheduled on a CPU, and being reaped after it exits?"

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 3 from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
