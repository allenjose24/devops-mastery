# Module 6B — Linux Networking Internals, Security & Troubleshooting (Basics to Advanced)

> Part of: DevOps Mastery Roadmap — Phase 1 (Linux + OS + Networking)
> Learning mode: Basic → Intermediate → Advanced, in one continuous ladder
> Module 6 is split in two files. **6A** covered theory and protocols. **6B (this file)** covers how Linux implements networking: configuration, sockets, the kernel stack, netfilter, namespaces, packet analysis, tuning, security, troubleshooting, and the bridge to containers, Kubernetes and cloud networks.
> Tags: **[OS]** = Operating Systems theory · **[CN]** = Networking · **[SEC]** = Security · **[PERF]** = Performance · **[DS/ALGO]** = Data Structures & Algorithms · **[DM]** = Discrete Math / Formal Models · **[SE]** = Software Engineering

---

## 0. How to use this file
This is a **topic map**, not a tutorial. For every leaf node:
1. Learn the concept (man page, kernel docs, article).
2. Run the related command(s) yourself on a real Linux VM.
3. Write one line in your own words explaining "why this exists."
4. Check it off.

**Safety rules for this module (read before any firewall or routing work):**
- Practise firewall, routing and interface changes on a **VM with console access**, never over your only SSH session to a remote server. A wrong rule can lock you out permanently.
- When testing firewall rules remotely, use a timed rollback (for example schedule `at` or `systemd-run --on-active` to flush the rules after a few minutes) and keep a second session open.
- Do not scan or capture traffic on networks you don't own or have permission to test.

**Prerequisites:** Module 6A (all protocols), Module 1 (systemd, /proc, sysctl), Module 2 (capabilities such as CAP_NET_BIND_SERVICE and CAP_NET_ADMIN), Module 3 (file descriptors, signals, softirq context), Module 4 (kernel memory for socket buffers).

**Version notes (verify against current docs while teaching):**
- iptables vs nftables: modern distributions ship nftables as the backend, often with `iptables-nft` compatibility. Check each distro's default and tooling.
- Network configuration tooling differs by distro: Netplan (Ubuntu), NetworkManager (RHEL family and desktops), systemd-networkd, ifupdown (older Debian). RHEL 9 moved away from legacy `/etc/sysconfig/network-scripts`; verify per release.
- kube-proxy modes (iptables, IPVS, and the newer nftables mode) and their maturity differ by Kubernetes version.
- NetworkPolicy only works if the installed CNI plugin enforces it.
- `nc` has multiple incompatible variants (OpenBSD netcat, ncat, traditional); flags differ.
- `tcp_tw_recycle` no longer exists in Linux; do not teach it.

---

## 1. Mindmap Overview

```
MODULE 6B: LINUX NETWORKING INTERNALS, SECURITY & TROUBLESHOOTING
│
├── 1. Interfaces & Configuration on Linux                 [OS][CN]
│   ├── The iproute2 suite
│   │   ├── ip link — interfaces (up/down, MTU, MAC, type)
│   │   ├── ip addr — addresses (add/remove, scope, lifetime)
│   │   ├── ip route — routes (add/del, default, metrics, get)
│   │   ├── ip neigh — ARP/NDP cache
│   │   ├── ip rule — policy routing and multiple routing tables
│   │   └── ip netns — namespaces (preview in section 5)
│   ├── Legacy net-tools mapping: ifconfig, route, arp, netstat → ip, ss
│   ├── Predictable interface names (enp0s3, ens5, eth0 history)
│   ├── Configuration managers
│   │   ├── Netplan (YAML) — Ubuntu
│   │   ├── NetworkManager and nmcli — RHEL family/desktops
│   │   ├── systemd-networkd — .network and .netdev files
│   │   ├── ifupdown — /etc/network/interfaces (legacy Debian)
│   │   └── Runtime-only (ip) vs persistent configuration
│   ├── Static vs DHCP configuration; DNS settings via resolvectl / resolv.conf
│   ├── Hostname management: hostnamectl, /etc/hostname, /etc/hosts
│   ├── Hardware layer: ethtool (speed, duplex, link, offloads, ring sizes, statistics)
│   ├── Virtual interface types: bridge, bond, VLAN sub-interface, dummy, macvlan, ipvlan, tun/tap, veth, vxlan, wireguard
│   ├── IP forwarding (net.ipv4.ip_forward) — turning a host into a router
│   ├── rp_filter (reverse path filtering) and asymmetric routing
│   ├── ARP-related sysctls (arp_ignore, arp_announce — awareness)
│   └── Wireless awareness: iw, wpa_supplicant, nmcli device wifi
│
├── 2. Sockets & the Socket API                            [OS][CN]
│   ├── Sockets as file descriptors (ties to Module 3)
│   ├── Address families: AF_INET, AF_INET6, AF_UNIX, AF_NETLINK, AF_PACKET
│   ├── Socket types: SOCK_STREAM, SOCK_DGRAM, SOCK_RAW
│   ├── Server lifecycle: socket → bind → listen → accept → read/write → close
│   ├── Client lifecycle: socket → connect → read/write → close; shutdown() vs close()
│   ├── Listen backlog: SYN queue vs accept queue; somaxconn; tcp_max_syn_backlog; overflow symptoms
│   ├── Socket options: SO_REUSEADDR, SO_REUSEPORT, SO_KEEPALIVE, TCP_NODELAY, SO_LINGER
│   ├── Blocking vs non-blocking sockets
│   ├── I/O multiplexing: select, poll, epoll — the C10K problem and event loops
│   ├── Modern async I/O: io_uring (awareness)
│   ├── Socket buffers: SO_SNDBUF/SO_RCVBUF, tcp_rmem/tcp_wmem, autotuning
│   ├── Ephemeral ports: ip_local_port_range and port exhaustion
│   ├── Privileged ports (<1024) and CAP_NET_BIND_SERVICE   (ties to Module 2)
│   ├── Hands-on: write a minimal TCP echo server/client in Python and C; trace it with strace
│   └── Reading `ss` output: -t -u -l -n -p -a -o -i -e -s, state filters, Recv-Q/Send-Q meaning
│
├── 3. Kernel Network Stack Internals                      [OS][PERF]
│   ├── Receive path: NIC → DMA ring buffer → hard IRQ → softirq (NET_RX) → NAPI polling → sk_buff → IP → TCP/UDP → socket queue → process wakeup
│   ├── Transmit path: socket → TCP → IP → qdisc → driver → NIC
│   ├── sk_buff: the packet structure and copy-avoidance ideas
│   ├── Interrupts and multi-queue NICs: RSS, RPS, RFS, XPS, IRQ affinity, irqbalance
│   ├── Offloads: checksum offload, TSO, GSO, GRO, LRO (and why captures look "too big")
│   ├── Ring buffers: ethtool -g / -G
│   ├── Where packets get dropped: NIC, ring buffer, softnet backlog, socket buffer, qdisc, netfilter
│   ├── Counters: ip -s link, ethtool -S, /proc/net/dev, /proc/net/softnet_stat, nstat, netstat -s
│   ├── /proc/net/* tour: tcp, udp, route, arp, snmp, netstat, sockstat, nf_conntrack
│   ├── Traffic control: qdiscs (pfifo_fast, fq_codel, fq, htb, tbf), tc basics
│   ├── Bufferbloat and why fq_codel matters
│   ├── netem: injecting delay, loss, jitter and reordering for testing
│   ├── Netlink: how ip and other tools talk to the kernel
│   └── Fast-path technologies: XDP, eBPF, DPDK — awareness
│
├── 4. Netfilter, iptables & nftables                      [SEC][CN]
│   ├── Netfilter hooks: PREROUTING, INPUT, FORWARD, OUTPUT, POSTROUTING — packet flow diagram
│   ├── Tables: filter, nat, mangle, raw, security
│   ├── Chains, rules, targets: ACCEPT, DROP, REJECT, LOG, DNAT, SNAT, MASQUERADE, REDIRECT
│   ├── Rule ordering, default policies, first-match behaviour
│   ├── DROP vs REJECT (timeouts vs immediate "connection refused")
│   ├── Connection tracking (conntrack)
│   │   ├── States: NEW, ESTABLISHED, RELATED, INVALID
│   │   ├── conntrack -L / -S / -C and nf_conntrack_max
│   │   └── "nf_conntrack: table full, dropping packet" and its causes
│   ├── Matching: protocol, ports, interfaces, addresses, multiport, state, limit, hashlimit, comment, ipset
│   ├── Persistence: iptables-save/restore, iptables-persistent, nftables.service
│   ├── nftables: tables, chains, rules, sets, maps, verdicts; nft list ruleset
│   ├── iptables-nft compatibility; auditing which backend is active
│   ├── Front-ends: ufw, firewalld (zones, services, rich rules)
│   ├── Baseline host firewall: default deny inbound, allow established, allow SSH, allow required services, egress considerations
│   ├── NAT in practice: masquerade for a subnet, DNAT port forward, hairpin cases
│   ├── Logging and rate limiting for diagnosis and abuse control
│   ├── How Docker and kube-proxy program iptables (DOCKER chain, KUBE-SERVICES, KUBE-SVC, KUBE-SEP)
│   ├── IPVS mode (awareness)
│   └── Safe change practice: test with timed rollback, flush dangers, order of persistence
│
├── 5. Network Namespaces & Virtual Networking             [OS][CN]
│   ├── Network namespace: isolated interfaces, routes, ARP table, iptables, sockets
│   ├── ip netns add/exec/list/delete; /var/run/netns
│   ├── veth pairs: virtual cables between namespaces
│   ├── Linux bridge: ip link add type bridge; bridge fdb, bridge vlan (awareness)
│   ├── Building a mini container network by hand: two namespaces + bridge + veth
│   ├── Routing between namespaces; enabling forwarding
│   ├── Giving a namespace internet access with masquerade NAT
│   ├── macvlan and ipvlan (awareness); tun/tap
│   ├── VXLAN: overlay networks over UDP; MTU overhead
│   ├── WireGuard as a kernel interface
│   ├── How Docker's docker0 bridge works: veth pair per container, bridge, iptables masquerade, port publishing via DNAT
│   ├── Docker network modes: bridge, host, none, container:<id>, user-defined bridge (with embedded DNS), overlay (awareness)
│   ├── CNI concept: a plugin that wires a pod into a network
│   └── Open vSwitch (awareness)
│
├── 6. Packet Capture & Analysis                           [CN][SEC]
│   ├── tcpdump essentials: -i, -nn, -c, -w, -r, -s, -A, -X, -e, -v
│   ├── BPF capture filters: host, net, port, portrange, proto, tcp flags, and/or/not
│   ├── Capturing inside a namespace or on a veth/bridge interface
│   ├── Wireshark/tshark: display filters, follow stream, statistics, expert info
│   ├── Reading a TCP conversation: handshake, ACK patterns, retransmissions, duplicate ACKs, RST, zero window, window scaling
│   ├── Analysing DNS, HTTP and TLS handshakes (ClientHello/ServerHello, SNI)
│   ├── Decrypting TLS in a lab using key logs (awareness)
│   ├── Capturing at scale: ring buffers, snaplen, performance cost
│   └── Privacy, legality and data handling of captures
│
├── 7. Troubleshooting Method & Toolkit                    [CN][PERF]
│   ├── Layered method: link → IP → routing → transport → name resolution → application → TLS
│   ├── Toolbox
│   │   ├── Link/IP: ip link, ip addr, ethtool, arping
│   │   ├── Reachability/path: ping, traceroute, tracepath, mtr, ip route get
│   │   ├── Sockets: ss, lsof -i, nc/ncat
│   │   ├── Names: dig, getent hosts, resolvectl query
│   │   ├── HTTP/TLS: curl -v, curl -w, openssl s_client
│   │   ├── Throughput/latency: iperf3, netperf (awareness), ping statistics
│   │   ├── Kernel counters: nstat, netstat -s, conntrack
│   │   └── Packets: tcpdump, tshark
│   ├── Port scanning awareness: nmap (authorised use only)
│   ├── Interpreting failure signatures
│   │   ├── "Connection refused" — host reachable, nothing listening (RST)
│   │   ├── "Connection timed out" — packets dropped silently or no route
│   │   ├── "Connection reset by peer" — peer or middlebox sent RST
│   │   ├── "No route to host" / "Network is unreachable" — routing/ARP issue
│   │   └── "Name or service not known" — resolver failure
│   ├── Classic faults
│   │   ├── MTU black hole / PMTUD failure
│   │   ├── Asymmetric routing and rp_filter drops
│   │   ├── DROP rules vs REJECT rules
│   │   ├── DNS slowness (search domains, ndots, unreachable nameserver)
│   │   ├── TIME_WAIT pile-up and ephemeral port exhaustion
│   │   ├── CLOSE_WAIT leaks (application not closing sockets)
│   │   ├── Listen-queue overflow and SYN drops
│   │   ├── conntrack table full
│   │   ├── Duplicate IPs and ARP conflicts
│   │   ├── Intermittent packet loss: NIC errors, bad cable, congestion, bufferbloat
│   │   ├── Idle-timeout mismatches between clients, load balancers and servers
│   │   └── TLS failures: expired cert, wrong SAN, missing intermediate, SNI mismatch, protocol mismatch, clock skew
│   └── Writing a networking incident runbook
│
├── 8. Performance & Kernel Tuning for Networking          [PERF][OS]
│   ├── Method first: measure → find the bottleneck → change one thing → re-measure
│   ├── Key sysctls
│   │   ├── net.core.somaxconn, net.core.netdev_max_backlog, rmem_max/wmem_max
│   │   ├── net.ipv4.tcp_rmem/tcp_wmem, tcp_congestion_control, default_qdisc
│   │   ├── net.ipv4.tcp_max_syn_backlog, tcp_syncookies
│   │   ├── net.ipv4.tcp_tw_reuse (outbound connections only) and what TIME_WAIT really is
│   │   ├── net.ipv4.tcp_fin_timeout (affects orphaned FIN_WAIT_2, not TIME_WAIT)
│   │   ├── net.ipv4.tcp_keepalive_time/intvl/probes
│   │   ├── net.ipv4.ip_local_port_range
│   │   └── net.netfilter.nf_conntrack_max and conntrack timeouts
│   ├── Buffer sizing from BDP for long fat networks
│   ├── Congestion control selection: CUBIC vs BBR, with fq qdisc
│   ├── MTU/jumbo frame decisions and end-to-end consistency
│   ├── NIC tuning: ring sizes, offloads, IRQ affinity, RSS queues
│   ├── Benchmarking: iperf3 (TCP/UDP, parallel streams, reverse mode), latency percentiles
│   ├── Connection reuse, keepalive and pooling at the application layer
│   ├── Making sysctl changes persistent (/etc/sysctl.d/) and reviewing them
│   └── Risks of cargo-cult tuning
│
├── 9. Network Security Fundamentals                       [SEC][CN]
│   ├── Attack classes: sniffing, ARP spoofing, MITM, DNS spoofing/cache poisoning, IP spoofing, port scanning, SYN flood, volumetric DDoS, amplification/reflection
│   ├── Defences: default-deny firewalling, rp_filter, SYN cookies, rate limiting, TLS everywhere, DNSSEC awareness, segmentation
│   ├── Attack surface audit: ss -tulpn, listening services, binding to 0.0.0.0 vs 127.0.0.1
│   ├── Egress control and why it matters (exfiltration, command-and-control)
│   ├── Bastion hosts and SSH exposure; fail2ban awareness (hardening continues in Module 9)
│   ├── IPv6 firewall parity (ip6tables / nftables inet family)
│   ├── Zero trust awareness; mTLS between services
│   ├── Detection awareness: IDS/IPS, flow logs
│   └── Cloud equivalents: security groups, NACLs, VPC flow logs
│
├── 10. Containers, Kubernetes & Cloud Networking          [OS][SE][CN]
│   ├── Docker networking recap: bridge + NAT + embedded DNS (127.0.0.11) + port publishing
│   ├── Kubernetes networking model
│   │   ├── Every pod gets its own IP; pods reach each other without NAT
│   │   ├── CNI plugins and approaches: overlay (VXLAN), routed (BGP), eBPF (Calico, Flannel, Cilium — awareness)
│   │   ├── Services: ClusterIP, NodePort, LoadBalancer, ExternalName, headless
│   │   ├── kube-proxy: iptables, IPVS, nftables modes
│   │   ├── Endpoints / EndpointSlices
│   │   ├── Ingress and Gateway API
│   │   ├── CoreDNS: cluster DNS, search domains, ndots:5 and its latency side-effects
│   │   ├── NetworkPolicy (and the requirement for enforcement support)
│   │   └── Service mesh awareness: sidecar proxies, mTLS (preview)
│   ├── Overlay networks and MTU overhead
│   ├── AWS networking fundamentals (preview of Phase 4)
│   │   ├── VPC, subnets, route tables, Internet Gateway, NAT Gateway
│   │   ├── Security groups (stateful) vs NACLs (stateless)
│   │   ├── ENIs, Elastic IPs, VPC endpoints, peering, Transit Gateway (awareness)
│   │   ├── Elastic Load Balancing types (ALB, NLB, GWLB)
│   │   ├── Route 53 and DNS in the cloud (awareness)
│   │   └── EKS VPC CNI idea: pod IPs from VPC subnets (awareness)
│   ├── Azure VNet equivalents (awareness)
│   └── Mapping each concept back to the Linux primitive underneath (namespaces, veth, bridge, iptables, routing)
│
└── 11. Module 6B Capstone Checkpoint
    ├── Task: Reproduce every command of `ifconfig`, `route` and `netstat` using `ip` and `ss`; create a quick-reference table
    ├── Task: Configure a static IP and a secondary address persistently using the config manager of your distro
    ├── Task: Write a TCP echo server and client in Python; trace socket, bind, listen, accept with strace; observe states with ss
    ├── Task: Fill a listen queue deliberately and observe the overflow counters in nstat
    ├── Task: Build a mini container network by hand: two namespaces, a bridge, veth pairs, routing, and masquerade NAT for internet access
    ├── Task: Write a baseline host firewall in nftables (default deny, allow established, SSH, one web port) with a timed rollback; verify with a scan from another VM
    ├── Task: Implement a DNAT port forward and a masquerade rule; verify with tcpdump on both sides
    ├── Task: Capture and annotate a TCP handshake, a retransmission (use tc netem to cause loss) and a TLS ClientHello with SNI
    ├── Task: Use tc netem to add latency and loss, then measure its effect with iperf3 and curl timing
    ├── Task: Reproduce a "connection refused", a "timed out" (DROP rule) and a "reset" and prove which is which with tcpdump
    ├── Task: Reproduce conntrack pressure (lower nf_conntrack_max), observe the log message, then fix it
    ├── Task: Demonstrate an MTU problem with ping -M do, fix it, and explain PMTUD
    ├── Task: Inspect how Docker published a port (list the iptables/nft rules and the veth/bridge setup) and map it to what you built by hand
    └── Task: Write a networking incident runbook covering "service unreachable", "slow responses" and "intermittent timeouts"
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | iproute2 basics: link, addr, route, neigh | Basic | [OS][CN] | `ip -br a, ip route, ip neigh` |
| 2 | Mapping legacy tools to modern ones | Basic | [OS] | `ifconfig → ip a`, `netstat → ss` |
| 3 | Interface naming and hardware info | Basic | [OS][CN] | `ip link, ethtool eth0, lspci` |
| 4 | Persistent configuration managers | Intermediate | [OS] | `/etc/netplan/*.yaml`, `nmcli`, `/etc/systemd/network/` |
| 5 | Static vs DHCP and DNS settings | Intermediate | [CN] | `resolvectl status`, `hostnamectl` |
| 6 | Virtual interface types | Intermediate/Advanced | [OS][CN] | `ip link add type bridge, ip link add type veth` |
| 7 | IP forwarding and rp_filter | Intermediate | [OS][CN] | `sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter` |
| 8 | Policy routing and multiple tables | Advanced | [CN] | `ip rule, ip route show table all` |
| 9 | Socket lifecycle and API | Intermediate | [OS][CN] | `strace -e socket,bind,listen,accept,connect` |
| 10 | Address families and socket types | Intermediate | [OS][CN] | man 7 socket |
| 11 | Listen backlog: SYN and accept queues | Advanced | [OS][CN][PERF] | `ss -ltn, nstat -az TcpExtListenOverflows` |
| 12 | Socket options in practice | Advanced | [OS][CN] | man 7 tcp |
| 13 | select, poll, epoll and the C10K problem | Advanced | [OS][PERF] | `strace -e epoll_wait` |
| 14 | Socket buffers and autotuning | Advanced | [OS][PERF] | `sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem` |
| 15 | Ephemeral port range and exhaustion | Advanced | [OS][PERF] | `sysctl net.ipv4.ip_local_port_range` |
| 16 | Privileged ports and CAP_NET_BIND_SERVICE | Intermediate | [SEC][OS] | `setcap cap_net_bind_service=+ep`, `getcap` |
| 17 | Reading ss output | Intermediate | [CN][OS] | `ss -tulpn, ss -tan state established, ss -ti` |
| 18 | Receive and transmit path through the kernel | Advanced | [OS][PERF] | `/proc/interrupts, /proc/net/softnet_stat` |
| 19 | NAPI, softirq, IRQ affinity, RSS/RPS/RFS | Advanced | [OS][PERF] | `cat /proc/softirqs`, `ethtool -l` |
| 20 | Offloads: TSO, GSO, GRO | Advanced | [OS][PERF] | `ethtool -k eth0` |
| 21 | Ring buffers and drop locations | Advanced | [OS][PERF] | `ethtool -g eth0, ethtool -S eth0` |
| 22 | Interface and protocol counters | Intermediate/Advanced | [PERF][CN] | `ip -s link, nstat -az, netstat -s` |
| 23 | tc and qdiscs | Advanced | [OS][PERF] | `tc qdisc show, tc -s qdisc` |
| 24 | netem for fault injection | Advanced | [PERF][CN] | `tc qdisc add dev eth0 root netem delay 100ms loss 1%` |
| 25 | XDP, eBPF, DPDK (awareness) | Advanced | [OS][PERF] | conceptual |
| 26 | Netfilter hooks and packet flow | Intermediate/Advanced | [SEC][CN] | conceptual diagram |
| 27 | iptables tables, chains, targets | Intermediate | [SEC][CN] | `iptables -L -n -v, iptables -t nat -L -n` |
| 28 | DROP vs REJECT | Intermediate | [SEC][CN] | `iptables -A INPUT -p tcp --dport 8080 -j REJECT` |
| 29 | Connection tracking | Advanced | [CN][OS] | `conntrack -L, conntrack -S` |
| 30 | conntrack exhaustion | Advanced | [PERF][CN] | `sysctl net.netfilter.nf_conntrack_max` |
| 31 | nftables syntax, sets and maps | Advanced | [SEC][CN] | `nft list ruleset, nft add rule` |
| 32 | iptables vs nftables backends | Intermediate | [SEC][OS] | `iptables --version, update-alternatives --display iptables` |
| 33 | ufw and firewalld | Intermediate | [SEC] | `ufw status verbose, firewall-cmd --list-all` |
| 34 | Baseline host firewall design | Intermediate/Advanced | [SEC] | `nft -f /etc/nftables.conf` |
| 35 | NAT: masquerade, SNAT, DNAT in practice | Intermediate/Advanced | [CN][SEC] | `iptables -t nat -A POSTROUTING -j MASQUERADE` |
| 36 | Rate limiting and logging rules | Advanced | [SEC] | `-m limit --limit 5/min -j LOG` |
| 37 | Safe firewall changes with timed rollback | Intermediate | [SEC] | `systemd-run --on-active=5m nft flush ruleset` |
| 38 | Docker and kube-proxy rule chains | Advanced | [OS][SE][CN] | `iptables -t nat -L DOCKER -n, iptables -t nat -L KUBE-SERVICES -n` |
| 39 | Network namespaces | Intermediate | [OS][CN] | `ip netns add/exec/list` |
| 40 | veth pairs and bridges | Intermediate/Advanced | [OS][CN] | `ip link add veth0 type veth peer name veth1, bridge link` |
| 41 | Hand-built container network | Advanced | [OS][CN] | combined namespace, veth, bridge, NAT lab |
| 42 | macvlan, ipvlan, tun/tap (awareness) | Advanced | [OS][CN] | `ip link add type macvlan` |
| 43 | VXLAN and overlay MTU | Advanced | [CN] | `ip -d link show vxlan0` |
| 44 | Docker network modes and docker0 | Intermediate | [OS][SE][CN] | `docker network ls, docker network inspect bridge` |
| 45 | CNI concept | Advanced | [SE][CN] | `/etc/cni/net.d/`, `/opt/cni/bin/` |
| 46 | tcpdump essentials | Basic/Intermediate | [CN] | `tcpdump -nn -i any port 53` |
| 47 | BPF capture filters | Intermediate | [CN][DM] | `tcpdump 'host 10.0.0.5 and tcp port 443'` |
| 48 | Wireshark/tshark analysis | Intermediate | [CN] | `tshark -r file.pcap -Y "tcp.analysis.retransmission"` |
| 49 | Reading TCP problems in captures | Advanced | [CN][PERF] | retransmission, dup-ack, zero window |
| 50 | TLS handshake in captures | Advanced | [SEC][CN] | `tshark -Y "tls.handshake.type == 1"` |
| 51 | Layered troubleshooting method | Basic/Intermediate | [CN] | `ping, ip route get, ss, dig, curl -v` |
| 52 | Failure signatures: refused vs timeout vs reset | Intermediate | [CN] | `nc -vz host port`, `tcpdump` |
| 53 | MTU black holes and PMTUD | Advanced | [CN][PERF] | `ping -M do -s 1472, tracepath` |
| 54 | Asymmetric routing and rp_filter | Advanced | [CN][SEC] | `sysctl net.ipv4.conf.all.rp_filter, ip route get` |
| 55 | TIME_WAIT, CLOSE_WAIT and port exhaustion | Advanced | [CN][OS][PERF] | `ss -s, ss -tan state close-wait` |
| 56 | DNS slowness diagnosis | Intermediate/Advanced | [CN][PERF] | `dig +stats, resolvectl statistics` |
| 57 | Throughput and latency testing | Intermediate | [PERF][CN] | `iperf3 -s, iperf3 -c host -P 4` |
| 58 | Key networking sysctls | Advanced | [PERF][OS] | `sysctl -a with grep net.ipv4.tcp` |
| 59 | BDP-based buffer sizing | Advanced | [PERF][CN] | calculation exercises |
| 60 | Congestion control and qdisc selection | Advanced | [PERF][CN] | `sysctl net.ipv4.tcp_congestion_control net.core.default_qdisc` |
| 61 | Persisting and reviewing sysctl changes | Intermediate | [OS] | `/etc/sysctl.d/*.conf, sysctl --system` |
| 62 | Attack classes and defences overview | Intermediate | [SEC][CN] | conceptual |
| 63 | Attack surface audit | Basic/Intermediate | [SEC] | `ss -tulpn` |
| 64 | Egress filtering and IPv6 parity | Advanced | [SEC] | `nft list ruleset` |
| 65 | Kubernetes networking model | Advanced | [SE][CN] | `kubectl get svc,ep,endpointslices` |
| 66 | Kubernetes Services and kube-proxy modes | Advanced | [SE][CN][OS] | `kubectl get svc, iptables-save` |
| 67 | CoreDNS, ndots and pod resolv.conf | Advanced | [CN][SE] | `kubectl exec pod -- cat /etc/resolv.conf` |
| 68 | NetworkPolicy and enforcement | Advanced | [SEC][SE] | `kubectl get networkpolicy` |
| 69 | AWS VPC, SGs vs NACLs, gateways | Intermediate/Advanced | [CN][SE][SEC] | AWS console/CLI (preview) |
| 70 | Mapping cloud and K8s concepts to Linux primitives | Advanced | [OS][CN] | concept-map exercise |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 Interfaces & Configuration
- [ ] What is the difference between a change made with `ip` and one made through Netplan/NetworkManager?
- [ ] What does enabling `net.ipv4.ip_forward` turn a Linux machine into?
- [ ] What does `rp_filter` drop, and how can it silently break asymmetric routing? **[CN][SEC]**
- [ ] What is the difference between a bridge, a bond, a VLAN sub-interface and a veth pair?

### 3.2 Sockets
- [ ] What is the sequence of system calls in a TCP server, and which ones can block? **[OS]**
- [ ] What is the difference between the SYN queue and the accept queue, and what does a full accept queue look like in `ss` and `nstat`?
- [ ] Why does `epoll` scale better than `select` for thousands of connections? **[OS][DS/ALGO]**
- [ ] What do Recv-Q and Send-Q mean for a LISTEN socket versus an ESTABLISHED socket?
- [ ] What causes ephemeral port exhaustion, and why is it more likely behind NAT or a proxy?
- [ ] Why do you need a capability, not root, to bind port 80? **[SEC][OS]**

### 3.3 Kernel Stack
- [ ] Describe the path of an incoming packet from the NIC to a waiting process. **[OS]**
- [ ] What is NAPI, and why does it switch from interrupts to polling under load?
- [ ] What are GRO and TSO, and why does tcpdump sometimes show packets larger than the MTU?
- [ ] At which points in the stack can a packet be dropped, and which counter shows each one?
- [ ] What problem does `fq_codel` address compared with a plain FIFO queue?
- [ ] How does `netem` let you reproduce a bad network on a good one?

### 3.4 Netfilter & Firewalls
- [ ] In which order does a forwarded packet traverse the netfilter hooks and tables? **[SEC][CN]**
- [ ] Why is the order of rules important, and what does the default policy do?
- [ ] What is the practical difference between DROP and REJECT for a client and for troubleshooting?
- [ ] What does conntrack track, and why can a busy NAT box run out of entries?
- [ ] Why should you allow ESTABLISHED,RELATED early in an INPUT chain?
- [ ] How do iptables and nftables relate on a modern distribution, and how can you tell which one is active?
- [ ] How would you roll out a firewall change to a remote server without risking a lockout?
- [ ] Which iptables chains does Docker add, and what does each do for a published port?

### 3.5 Namespaces & Virtual Networking
- [ ] What exactly is isolated by a network namespace, and what is shared with the host? **[OS]**
- [ ] How does a veth pair connect two namespaces, and why is a bridge needed for more than two?
- [ ] How does a container reach the internet through docker0, in terms of routing and NAT?
- [ ] How does a published port (`-p 8080:80`) reach the container?
- [ ] Why does VXLAN reduce the usable MTU?
- [ ] What does a CNI plugin actually do when a pod starts?

### 3.6 Packet Analysis & Troubleshooting
- [ ] What does a retransmission, a duplicate ACK and a zero-window look like in a capture, and what does each imply? **[CN][PERF]**
- [ ] How do you tell "connection refused" from "timed out" from "reset" using tcpdump?
- [ ] How can you prove an MTU black hole exists, and what is the fix?
- [ ] What would you check first if only large responses hang?
- [ ] A service shows many CLOSE_WAIT sockets; where is the bug?
- [ ] What would you check if DNS is intermittently slow only inside a Kubernetes pod?
- [ ] Why can `ping` work while `curl` fails?
- [ ] How do you distinguish a firewall problem from a routing problem from an application problem?

### 3.7 Tuning
- [ ] Why does the bandwidth-delay product determine the needed socket buffer size? **[PERF]**
- [ ] When does BBR help over CUBIC, and what is the role of the `fq` qdisc?
- [ ] What does `tcp_tw_reuse` do, and why doesn't `tcp_fin_timeout` change TIME_WAIT?
- [ ] How can idle-timeout mismatches between a load balancer and a server cause random resets?
- [ ] Why is "copy a sysctl list from a blog" a bad tuning strategy?

### 3.8 Security
- [ ] How do SYN flood, ARP spoofing and DNS spoofing each work, and which control addresses each? **[SEC]**
- [ ] What does binding a service to `127.0.0.1` instead of `0.0.0.0` change for exposure?
- [ ] Why does egress filtering matter, and why is it often missing?
- [ ] Why is it dangerous to firewall IPv4 carefully and forget IPv6?

### 3.9 Containers, Kubernetes & Cloud
- [ ] What does Kubernetes require of the pod network ("no NAT between pods"), and how do different CNIs satisfy it? **[SE][CN]**
- [ ] What is the difference between ClusterIP, NodePort and LoadBalancer in terms of what actually gets programmed on nodes? **[OS]**
- [ ] How does kube-proxy turn a Service into iptables or IPVS rules?
- [ ] Why does `ndots:5` cause extra DNS queries for external names?
- [ ] How do NetworkPolicies relate to the firewall concepts here, and what happens if the CNI doesn't enforce them?
- [ ] What is the difference between security groups and NACLs (statefulness, scope, rule evaluation)? **[SEC]**
- [ ] Which Linux primitive underlies each of: a container's network, a Docker port publish, a Kubernetes Service, an overlay network?

### 3.10 Tie-Back Questions
- [ ] Which parts of Module 3 (softirqs, file descriptors) and Module 4 (kernel memory, OOM) explain network buffer behaviour and packet-drop symptoms?
- [ ] Which parts of Module 2 (capabilities, MAC policies) decide who can configure networking or bind ports?
- [ ] How does this module prepare you for Module 7 (containers from first principles)?

---

## 4. Capstone Checklist
- [ ] Built a legacy-to-iproute2 quick-reference table from real command output
- [ ] Configured persistent addressing with the distro's config manager
- [ ] Wrote and traced a TCP echo server/client; observed socket states with ss
- [ ] Overflowed a listen queue and read the counters
- [ ] Built a hand-made container network (namespaces, bridge, veth, routing, NAT)
- [ ] Wrote a baseline nftables host firewall with timed rollback and verified it
- [ ] Implemented DNAT and masquerade and verified with captures
- [ ] Captured a handshake, a retransmission (via netem) and a TLS ClientHello with SNI
- [ ] Measured the effect of added latency and loss with iperf3 and curl timing
- [ ] Reproduced and proved refused / timed out / reset
- [ ] Triggered and fixed conntrack pressure
- [ ] Demonstrated and fixed an MTU/PMTUD problem
- [ ] Mapped a Docker-published port to the underlying rules, bridge and veth
- [ ] Wrote a networking incident runbook
- [ ] One-paragraph summary, in your own words: "A client outside the cluster calls a Kubernetes Service backed by a pod on another node. Trace the packet through every Linux component (routing, netfilter/IPVS, NAT, bridge/veth or overlay, namespace) in both directions."

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 6B from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
