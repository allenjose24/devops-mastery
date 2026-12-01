# Module 6A — Networking Fundamentals → Protocols (Basics to Advanced)

> Part of: DevOps Mastery Roadmap — Phase 1 (Linux + OS + Networking)
> Learning mode: Basic → Intermediate → Advanced, in one continuous ladder
> Module 6 is split in two files so each stays complete and renderable. **6A (this file)** covers the theory and the protocols. **6B** covers the Linux networking stack, firewalls, namespaces, troubleshooting, and container/Kubernetes/cloud networking.
> Tags: **[OS]** = Operating Systems theory · **[CN]** = Networking · **[SEC]** = Security · **[PERF]** = Performance · **[DS/ALGO]** = Data Structures & Algorithms · **[DM]** = Discrete Math / Formal Models · **[DBMS]** = Databases · **[SE]** = Software Engineering

---

## 0. How to use this file
This is a **topic map**, not a tutorial. For every leaf node:
1. Learn the concept (RFC summary, article, docs, man page).
2. Run the related command(s) yourself on a real Linux box/VM, and watch the packets with `tcpdump` wherever a protocol is involved.
3. Write one line in your own words explaining "why this exists."
4. Check it off.

**Safety rule:** run captures, scans and tunnel experiments only on machines and networks you own or have permission to test. Port scanning and packet capture on networks you don't control can be against policy or law.

**Prerequisites:** Module 1 (systemd, /proc), Module 2 (capabilities: binding ports below 1024), Module 3 (file descriptors, signals), Module 4 (kernel memory used by socket buffers). Networking is where every earlier module shows up again: sockets are file descriptors, buffers are kernel memory, and servers are processes.

**Version notes (verify against current docs while teaching):**
- TLS 1.3 is the current standard; TLS 1.0/1.1 are deprecated. Certificate maximum lifetimes are shrinking industry-wide, so check current CA/Browser Forum and Let's Encrypt policy before quoting numbers.
- HTTP/3 runs over QUIC (UDP); support differs across servers, proxies and load balancers.
- `tcp_tw_recycle` was removed from Linux (4.12) because it broke clients behind NAT; do not teach it as a tuning option.
- Default Linux congestion control is CUBIC; BBR is available as a module on most kernels.
- Cloud networking limits and feature names (AWS VPC, NAT Gateway, load balancer types) change; confirm against current provider docs.

---

## 1. Mindmap Overview

```
MODULE 6A: NETWORKING FUNDAMENTALS → PROTOCOLS
│
├── 1. Networking Foundations & Models                     [CN]
│   ├── Why layering: separation of concerns, interoperability
│   ├── OSI 7-layer model vs TCP/IP model (4 or 5 layers) — mapping table
│   ├── Encapsulation and decapsulation; PDUs
│   │   └── Frame (L2) → Packet (L3) → Segment/Datagram (L4) → Data (L7)
│   ├── Switching styles: circuit vs packet switching
│   ├── Network scopes: LAN, WAN, MAN, internet, intranet
│   ├── Communication patterns: unicast, broadcast, multicast, anycast
│   ├── Standards bodies: IETF (RFCs), IEEE 802, IANA, ICANN
│   ├── Performance vocabulary: bandwidth, throughput, latency (RTT), jitter, packet loss
│   ├── Bandwidth-delay product (BDP) and why long fat networks need big windows   [PERF]
│   └── Where each layer lives: NIC/driver, kernel stack, user-space application
│
├── 2. Physical & Data Link Layer                          [CN][OS]
│   ├── Media awareness: copper, fibre, wireless; duplex and speed negotiation
│   ├── Ethernet frame: preamble, destination MAC, source MAC, EtherType, payload, FCS
│   ├── MAC addresses: structure, OUI, unicast/multicast/broadcast
│   ├── MTU and jumbo frames; frame size limits
│   ├── Devices: hub vs bridge vs switch
│   ├── Collision domains vs broadcast domains
│   ├── Switch operation: MAC learning, CAM table, flooding, forwarding
│   ├── Spanning Tree Protocol (awareness: loop prevention)
│   ├── VLANs: 802.1Q tagging, access vs trunk ports, inter-VLAN routing
│   ├── Link aggregation / bonding: LACP (awareness)
│   ├── Wi-Fi (802.11) basics: SSID, channels, WPA2/WPA3 (awareness)
│   ├── ARP: request/reply, ARP cache, gratuitous ARP, proxy ARP
│   ├── ARP spoofing and why it works                         [SEC]
│   └── IPv6 neighbour discovery (NDP) replaces ARP
│
├── 3. IPv4 Addressing & Subnetting                        [CN][DM]
│   ├── Dotted-decimal and binary representation; bitwise AND with the mask
│   ├── Historical classes A/B/C vs modern CIDR
│   ├── Subnet mask and prefix length notation (/24 etc.)
│   ├── Network address, broadcast address, usable host range
│   ├── Private ranges (RFC 1918): 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16
│   ├── Special ranges: loopback 127.0.0.0/8, link-local 169.254.0.0/16, CGNAT 100.64.0.0/10, multicast 224.0.0.0/4
│   ├── Subnetting by hand: splitting a block, counting hosts, VLSM
│   ├── Supernetting and route summarisation
│   ├── Cloud CIDR planning: avoiding overlap with peers, VPNs and on-prem
│   └── Tools: ipcalc, sipcalc, python ipaddress module
│
├── 4. IPv6                                                [CN]
│   ├── 128-bit addresses, hex notation, zero compression rules
│   ├── Address types: global unicast, link-local (fe80::/10), unique local (fc00::/7), multicast, loopback
│   ├── SLAAC vs DHCPv6; router advertisements
│   ├── Dual-stack and transition mechanisms (awareness)
│   ├── Why there is no NAT-for-scarcity in IPv6, and what replaces it
│   └── Operational pitfalls: forgotten IPv6 firewall rules, AAAA records, dual-stack surprises   [SEC]
│
├── 5. IP Layer & Routing                                  [CN][DS/ALGO]
│   ├── IPv4 header fields: version, IHL, TOS/DSCP, length, ID, flags, fragment offset, TTL, protocol, checksum, addresses
│   ├── TTL and loop prevention
│   ├── Fragmentation, DF bit, Path MTU Discovery (PMTUD), MTU black holes
│   ├── ICMP: echo, destination unreachable (including "fragmentation needed"), time exceeded, redirect
│   │   └── Why blindly blocking ICMP breaks networks
│   ├── Routing table concepts: destination, next hop, interface, metric
│   ├── Longest-prefix match (and the trie data structure behind fast lookups)
│   ├── Default gateway, connected routes, static routes
│   ├── Dynamic routing awareness: RIP, OSPF (link-state, Dijkstra), BGP (path-vector, autonomous systems)
│   ├── Why BGP matters: internet routing, CDNs, anycast, outage case studies
│   ├── ECMP and policy routing (awareness)
│   ├── Tools: ping, traceroute (how TTL increments reveal hops), tracepath, mtr
│   └── Reading `ip route` and `ip route get`
│
├── 6. Transport Layer: UDP & Ports                        [CN][OS]
│   ├── Ports: well-known, registered, ephemeral; /etc/services
│   ├── Sockets and the 5-tuple (protocol, src IP, src port, dst IP, dst port)
│   ├── Multiplexing and demultiplexing
│   ├── UDP: header, connectionless, no reliability/ordering/congestion control
│   ├── UDP use cases: DNS, DHCP, NTP, streaming, QUIC, games
│   └── Why a UDP "connection refused" shows up as ICMP port unreachable
│
├── 7. Transport Layer: TCP Deep Dive                      [CN][OS][PERF]
│   ├── Segment header: ports, sequence/ack numbers, flags (SYN, ACK, FIN, RST, PSH, URG), window, options
│   ├── Three-way handshake and what each side allocates
│   ├── Connection teardown: four-way FIN exchange, half-close, RST
│   ├── TCP state machine
│   │   ├── LISTEN, SYN_SENT, SYN_RECV
│   │   ├── ESTABLISHED
│   │   ├── FIN_WAIT_1, FIN_WAIT_2, CLOSE_WAIT, LAST_ACK, CLOSING
│   │   └── TIME_WAIT (2×MSL) — purpose and side effects
│   ├── Reliability: cumulative ACKs, retransmission timeout (RTO), RTT estimation
│   ├── Fast retransmit and duplicate ACKs; SACK; timestamps
│   ├── Flow control: receive window, window scaling, zero-window probes
│   ├── Congestion control: slow start, congestion avoidance, AIMD, cwnd, ssthresh
│   ├── Algorithms: Reno, CUBIC, BBR — idea and trade-offs
│   ├── Nagle's algorithm and delayed ACKs (and their latency interaction)
│   ├── MSS vs MTU; TCP keepalive
│   ├── SYN flood and SYN cookies                             [SEC]
│   ├── Head-of-line blocking in TCP
│   ├── TCP Fast Open (awareness)
│   ├── QUIC: UDP-based, encrypted by default, stream multiplexing, connection migration (awareness)
│   └── Reading TCP behaviour in packet captures (handshake, retransmit, RST, zero window)
│
├── 8. DNS                                                 [CN][DS/ALGO]
│   ├── The hierarchical namespace: root, TLD, second-level, subdomains
│   ├── Roles: stub resolver, recursive resolver, authoritative server, root servers
│   ├── Resolution walk: iterative queries; caching and TTL; negative caching
│   ├── Record types: A, AAAA, CNAME, MX, NS, SOA, TXT, PTR, SRV, CAA
│   ├── Zones, delegation, glue records; zone transfers (awareness)
│   ├── Transport: UDP 53 with TCP fallback; EDNS0; DoT and DoH (awareness)
│   ├── DNSSEC (awareness: signed records, chain of trust)                 [SEC]
│   ├── Linux client side: /etc/resolv.conf, /etc/nsswitch.conf, systemd-resolved, resolvectl
│   ├── Tools: dig (+short, +trace, @server), nslookup, host, getent hosts
│   ├── Operational DNS: split-horizon, DNS-based load balancing, failover, TTL planning, propagation myths
│   ├── Local resolvers/forwarders: dnsmasq, unbound, CoreDNS (awareness)
│   └── Common failures: search domains and ndots, stale cache, wrong delegation, CNAME at zone apex
│
├── 9. Host Configuration & Support Protocols              [CN]
│   ├── DHCP: DORA exchange (Discover, Offer, Request, Acknowledge), leases, options, relay agents
│   ├── NTP and chrony: why time sync matters (TLS validity, Kerberos, logs, distributed systems)
│   ├── Hostnames, FQDNs, /etc/hosts
│   ├── mDNS / LLMNR (awareness)
│   ├── SMTP/IMAP/POP3 and FTP/SFTP — awareness-level protocol map
│   └── Syslog over the network (awareness)
│
├── 10. SSH In Depth                                       [SEC][CN]
│   ├── Protocol layers: transport, user authentication, connection
│   ├── Host keys, known_hosts, trust on first use, fingerprint verification
│   ├── Authentication: password vs public key; ssh-keygen (key types), authorized_keys
│   ├── ssh-agent and agent forwarding (convenience vs risk)
│   ├── Client configuration: ~/.ssh/config (Host, HostName, User, IdentityFile, ProxyJump)
│   ├── Port forwarding: local (-L), remote (-R), dynamic SOCKS (-D)
│   ├── Jump hosts / bastions with ProxyJump
│   ├── Connection multiplexing: ControlMaster, ControlPersist
│   ├── File transfer: scp, sftp, rsync over SSH
│   ├── Server basics: sshd_config overview (full hardening is Module 9)
│   └── Diagnostics: ssh -v, sshd debug mode, journalctl for sshd
│
├── 11. HTTP & the Web                                     [CN][SE]
│   ├── URL anatomy: scheme, host, port, path, query, fragment
│   ├── HTTP/1.0 vs 1.1 (persistent connections, Host header, chunked transfer)
│   ├── HTTP/2 (binary framing, multiplexing, header compression)
│   ├── HTTP/3 (over QUIC)
│   ├── Request and response structure: methods, status code classes, headers, bodies
│   ├── Idempotency and safe methods
│   ├── Caching headers: Cache-Control, ETag, Expires; CDN behaviour
│   ├── Cookies, sessions and statelessness
│   ├── CORS (awareness), content negotiation, compression
│   ├── Forward proxy vs reverse proxy vs gateway
│   ├── Health-check endpoints and status-code semantics (200, 301/302, 401/403, 404, 429, 500, 502, 503, 504)
│   ├── WebSockets, gRPC, and long-lived connections (awareness)
│   └── curl mastery: -v, -I, -X, -H, --data, -L, -k, -w timing variables, --resolve, --connect-to; wget
│
├── 12. TLS & PKI                                          [SEC][CN]
│   ├── Building blocks: symmetric encryption, asymmetric encryption, hashes, MACs, digital signatures
│   ├── Key exchange and forward secrecy (ECDHE)
│   ├── X.509 certificates: subject, issuer, validity, SANs, key usage, extensions
│   ├── Chain of trust: root CA → intermediate CA → leaf; trust stores
│   ├── TLS 1.2 vs TLS 1.3 handshake flow; session resumption; 0-RTT (awareness of risks)
│   ├── Cipher suites; SNI; ALPN
│   ├── Revocation: CRL, OCSP, OCSP stapling (awareness)
│   ├── HSTS and mixed content (awareness)
│   ├── Mutual TLS (mTLS) and service-to-service identity
│   ├── Automated issuance: ACME, Let's Encrypt, certbot
│   ├── Certificate expiry as a classic production outage; monitoring for it
│   ├── openssl toolkit: s_client, x509 -text, req (CSR), genpkey/genrsa, verify
│   ├── Building a private CA and issuing a server certificate with SANs
│   └── Trust store locations on Linux (/etc/ssl/certs, update-ca-certificates / update-ca-trust)
│
├── 13. NAT & Middleboxes                                  [CN][SEC]
│   ├── Why NAT exists; SNAT, DNAT, PAT/masquerade
│   ├── NAT translation tables and connection tracking idea
│   ├── Port forwarding; hairpin NAT
│   ├── Carrier-grade NAT (CGNAT)
│   ├── How NAT breaks end-to-end reachability; NAT traversal awareness (STUN/TURN)
│   ├── Stateless vs stateful firewalls
│   ├── Proxies, IDS/IPS, WAF (awareness); DMZ and network segmentation
│   └── Security groups vs NACLs in clouds (preview in 6B)
│
├── 14. Load Balancing & Reverse Proxies                   [CN][DS/ALGO][SE]
│   ├── Layer 4 vs layer 7 load balancing
│   ├── Algorithms: round robin, weighted, least connections, IP hash, consistent hashing
│   ├── Health checks (active vs passive); connection draining
│   ├── Sticky sessions and session persistence
│   ├── TLS termination vs TLS passthrough vs re-encryption
│   ├── Reverse proxy roles: routing, caching, rate limiting, compression, authentication
│   ├── Software: nginx, HAProxy basics (config structure, upstreams, health checks)
│   ├── DNS-based balancing, anycast and global load balancing (awareness)
│   ├── High availability: VRRP / keepalived and virtual IPs (awareness)
│   └── AWS awareness: ALB vs NLB vs Gateway LB vs Classic
│
├── 15. VPNs & Tunnels                                     [CN][SEC]
│   ├── Tunnelling concept: encapsulating packets inside packets
│   ├── Site-to-site vs client (remote-access) VPNs; full vs split tunnel
│   ├── WireGuard: keys, peers, AllowedIPs, wg-quick
│   ├── IPsec (IKE, ESP) and OpenVPN — awareness
│   ├── GRE, IP-in-IP, VXLAN (preview of Kubernetes overlay networks)
│   ├── SSH tunnels as poor-man's VPNs
│   └── MTU reduction caused by encapsulation
│
├── 16. Network Design Thinking for DevOps                 [CN][SE][SEC]
│   ├── Public vs private subnets; bastion hosts; egress via NAT
│   ├── Segmentation and least-exposure design; defence in depth
│   ├── CIDR planning for growth
│   ├── High availability across zones; failure domains
│   ├── Latency and bandwidth budgeting; cross-zone and cross-region costs
│   └── Reading and drawing network diagrams
│
└── 17. Module 6A Capstone Checkpoint
    ├── Task: Given a /16 block, design a VLSM plan for five subnets with stated host counts; verify each with ipcalc
    ├── Task: Write a small script that checks whether an IP belongs to a CIDR using bitwise AND, then compare with the ipaddress module
    ├── Task: Capture `curl http://example.com` with tcpdump; annotate the ARP/DNS/TCP handshake/HTTP request/response/teardown in order
    ├── Task: Run dig +trace for a domain; draw the delegation chain; then run a local caching resolver and watch TTLs count down
    ├── Task: Use nc and ss to produce connections in ESTABLISHED, TIME_WAIT and CLOSE_WAIT states, and explain how each arose
    ├── Task: Compute the bandwidth-delay product for a given link and explain the window size needed to fill it
    ├── Task: Create a private CA, issue a server certificate with SANs, serve it, verify with curl --cacert, and inspect the handshake with openssl s_client
    ├── Task: Set up key-only SSH, a ProxyJump through a bastion, and one local, one remote and one dynamic port forward
    ├── Task: Configure nginx or HAProxy as a layer 7 load balancer in front of two backends, with health checks; kill one backend and observe failover
    ├── Task: Bring up a WireGuard tunnel between two VMs and verify traffic with tcpdump
    └── Task: Write the full "what happens when you type a URL and press Enter" answer, naming every protocol and layer involved
```

---

## 2. Detailed Topic Table (Basic → Intermediate → Advanced)

| # | Topic | Level | Tag | Key Commands / Files |
|---|-------|-------|-----|----------------------|
| 1 | OSI vs TCP/IP layering, encapsulation | Basic | [CN] | conceptual, `tcpdump -e` to see frames |
| 2 | Latency, bandwidth, throughput, jitter, loss | Basic | [CN][PERF] | `ping`, `mtr` |
| 3 | Bandwidth-delay product | Intermediate | [PERF][CN] | calculation exercises |
| 4 | Unicast, broadcast, multicast, anycast | Basic | [CN] | conceptual |
| 5 | Ethernet frames and MAC addresses | Basic | [CN] | `ip link`, `ip -s link` |
| 6 | MTU and jumbo frames | Intermediate | [CN][PERF] | `ip link show`, `ping -M do -s 1472` |
| 7 | Switches, MAC learning, collision vs broadcast domains | Intermediate | [CN] | `bridge fdb show` |
| 8 | VLANs and 802.1Q trunking | Intermediate | [CN] | `ip -d link show`, conceptual |
| 9 | STP and link aggregation (awareness) | Advanced | [CN] | conceptual |
| 10 | ARP mechanics and cache | Basic/Intermediate | [CN] | `ip neigh`, `arping` |
| 11 | ARP spoofing and countermeasures | Advanced | [SEC][CN] | conceptual |
| 12 | IPv4 addressing, CIDR, masks | Basic | [CN][DM] | `ipcalc`, `sipcalc` |
| 13 | Subnetting and VLSM by hand | Intermediate | [CN][DM] | pen-and-paper, `ipcalc` |
| 14 | Private, loopback, link-local, CGNAT ranges | Basic | [CN] | `ip addr` |
| 15 | Route summarisation and CIDR planning | Advanced | [CN] | exercises |
| 16 | IPv6 addressing, SLAAC, NDP | Intermediate/Advanced | [CN] | `ip -6 addr`, `ip -6 route` |
| 17 | IP header fields and TTL | Intermediate | [CN] | `tcpdump -v` |
| 18 | Fragmentation and PMTUD | Advanced | [CN][PERF] | `ping -M do -s`, `tracepath` |
| 19 | ICMP types and why not to block them | Intermediate | [CN] | `ping`, `tcpdump icmp` |
| 20 | Routing tables and longest-prefix match | Intermediate | [CN][DS/ALGO] | `ip route`, `ip route get` |
| 21 | Static vs dynamic routing; OSPF and BGP concepts | Advanced | [CN][DS/ALGO] | conceptual |
| 22 | traceroute and mtr internals | Intermediate | [CN] | `traceroute, tracepath, mtr -rw` |
| 23 | Ports, sockets, 5-tuple | Basic | [CN][OS] | `ss -tulpn`, `/etc/services` |
| 24 | UDP behaviour and use cases | Basic | [CN] | `nc -u`, `tcpdump udp` |
| 25 | TCP header and flags | Intermediate | [CN] | `tcpdump -nn -S` |
| 26 | Three-way handshake and teardown | Basic/Intermediate | [CN] | `tcpdump -nn 'tcp[tcpflags] & tcp-syn != 0'` |
| 27 | TCP state machine in practice | Intermediate/Advanced | [CN][OS] | `ss -tan state time-wait` |
| 28 | Retransmission, RTO, SACK, fast retransmit | Advanced | [CN][PERF] | `ss -ti`, `nstat -az` |
| 29 | Flow control and window scaling | Advanced | [CN][PERF] | `ss -ti`, `sysctl net.ipv4.tcp_window_scaling` |
| 30 | Congestion control: slow start, AIMD, CUBIC, BBR | Advanced | [CN][PERF] | `sysctl net.ipv4.tcp_congestion_control` |
| 31 | Nagle, delayed ACK, keepalive | Advanced | [CN][PERF] | `ss -o`, `sysctl net.ipv4.tcp_keepalive_time` |
| 32 | SYN flood and SYN cookies | Advanced | [SEC][CN] | `sysctl net.ipv4.tcp_syncookies` |
| 33 | QUIC and HTTP/3 (awareness) | Advanced | [CN] | `curl --http3` where available |
| 34 | DNS hierarchy and resolution | Basic/Intermediate | [CN][DS/ALGO] | `dig +trace` |
| 35 | DNS record types and TTL | Basic | [CN] | `dig A, dig MX, dig TXT` |
| 36 | Client-side DNS config on Linux | Intermediate | [CN][OS] | `/etc/resolv.conf`, `resolvectl status` |
| 37 | DNS operational patterns and failure modes | Advanced | [CN][SE] | `dig @server`, `dig +norecurse` |
| 38 | DNSSEC and DoT/DoH (awareness) | Advanced | [SEC][CN] | `dig +dnssec` |
| 39 | DHCP DORA and leases | Intermediate | [CN] | `journalctl -u systemd-networkd`, `dhclient -v` |
| 40 | NTP/chrony and time dependence | Intermediate | [CN][SEC] | `chronyc tracking`, `timedatectl` |
| 41 | SSH authentication and host keys | Basic/Intermediate | [SEC][CN] | `ssh-keygen`, `~/.ssh/authorized_keys` |
| 42 | ssh_config and ProxyJump | Intermediate | [SEC][CN] | `~/.ssh/config` |
| 43 | SSH port forwarding (L, R, D) | Intermediate/Advanced | [SEC][CN] | `ssh -L, -R, -D` |
| 44 | SSH multiplexing and agent forwarding risks | Advanced | [SEC] | `ControlMaster auto` |
| 45 | HTTP methods, status codes, headers | Basic | [CN][SE] | `curl -v` |
| 46 | HTTP/1.1 vs HTTP/2 vs HTTP/3 | Intermediate | [CN][PERF] | `curl --http2 -I` |
| 47 | Caching, cookies, CORS (awareness) | Intermediate | [SE][CN] | `curl -I`, browser devtools |
| 48 | curl timing and debugging | Intermediate | [CN][PERF] | `curl -w "%{time_namelookup} %{time_connect} %{time_appconnect} %{time_total}\n" -o /dev/null -s URL` |
| 49 | Crypto building blocks | Intermediate | [SEC] | `openssl dgst`, `openssl enc` (awareness) |
| 50 | X.509 certificates and chain of trust | Intermediate | [SEC][CN] | `openssl x509 -in cert.pem -text -noout` |
| 51 | TLS 1.2 vs 1.3 handshake and forward secrecy | Advanced | [SEC][CN] | `openssl s_client -connect host:443 -tls1_3` |
| 52 | SNI, ALPN, mTLS | Advanced | [SEC][CN] | `openssl s_client -servername` |
| 53 | Private CA and CSR workflow | Advanced | [SEC] | `openssl req, openssl x509 -req, openssl verify` |
| 54 | ACME and certificate lifecycle | Intermediate | [SEC][SE] | `certbot` |
| 55 | Certificate expiry monitoring | Intermediate | [SEC][SE] | `openssl x509 -enddate -noout` |
| 56 | SNAT, DNAT, PAT, masquerade | Intermediate | [CN][SEC] | conceptual here, hands-on in 6B |
| 57 | NAT traversal and CGNAT effects | Advanced | [CN] | conceptual |
| 58 | Stateful vs stateless filtering | Intermediate | [SEC][CN] | conceptual here, hands-on in 6B |
| 59 | L4 vs L7 load balancing | Intermediate | [CN][SE] | conceptual |
| 60 | Balancing algorithms and consistent hashing | Advanced | [DS/ALGO][CN] | exercises |
| 61 | nginx / HAProxy reverse proxy basics | Intermediate | [CN][SE] | `/etc/nginx/nginx.conf`, `/etc/haproxy/haproxy.cfg` |
| 62 | TLS termination vs passthrough | Advanced | [SEC][CN] | config exercises |
| 63 | VRRP/keepalived and virtual IPs (awareness) | Advanced | [CN] | `keepalived` |
| 64 | VPN concepts: WireGuard, IPsec, OpenVPN | Intermediate/Advanced | [CN][SEC] | `wg show, wg-quick up wg0` |
| 65 | Tunnels: GRE, VXLAN, IP-in-IP (preview) | Advanced | [CN] | `ip link add type vxlan` (preview) |
| 66 | Network design: public/private subnets, bastions | Intermediate | [CN][SE][SEC] | diagram exercises |
| 67 | Packet capture for protocol study | Intermediate | [CN] | `tcpdump -nn -i any` |

---

## 3. Concept Deep-Dive Questions (fill in as you learn)

### 3.1 Foundations & Link Layer
- [ ] What does each layer of the TCP/IP model add to a packet, and which layer's header is removed at each hop? **[CN]**
- [ ] What is the difference between latency, bandwidth and throughput, and how can a link have high bandwidth and still feel slow?
- [ ] How does a switch learn where devices are, and what happens to a frame whose destination MAC it hasn't seen?
- [ ] What is the difference between a collision domain and a broadcast domain?
- [ ] How does ARP resolve an IP to a MAC, and why can anyone on the LAN lie in an ARP reply? **[SEC]**
- [ ] What problem do VLANs solve, and what is the difference between access and trunk ports?

### 3.2 IP Addressing & Routing
- [ ] How do you decide whether two hosts are on the same subnet using the mask? **[DM]**
- [ ] How many usable hosts are in a /26, and how do you derive that without a calculator?
- [ ] Why do RFC 1918 addresses need NAT to reach the internet?
- [ ] How does longest-prefix match choose between 10.0.0.0/8 and 10.1.2.0/24, and what data structure makes this fast? **[DS/ALGO]**
- [ ] What does TTL protect against, and how does traceroute abuse it?
- [ ] Why does blocking all ICMP break Path MTU Discovery? **[CN]**
- [ ] What is the difference between an IGP (OSPF) and BGP in terms of what they optimise?

### 3.3 Transport Layer
- [ ] What does the three-way handshake establish, and why are three messages needed instead of two?
- [ ] Why does TIME_WAIT exist, and which side ends up in it? **[CN][OS]**
- [ ] What is CLOSE_WAIT, and why does a pile of them point at an application bug rather than a network problem?
- [ ] How do the receive window and the congestion window each limit sending, and who controls each?
- [ ] What is the difference between slow start and congestion avoidance, and what triggers a drop back? **[CN][PERF]**
- [ ] How do CUBIC and BBR differ in their view of congestion (loss-based vs model-based)?
- [ ] Why can Nagle's algorithm combined with delayed ACK add tens of milliseconds to small requests?
- [ ] What is a SYN flood, and how do SYN cookies defend without keeping state? **[SEC]**
- [ ] What problem does QUIC solve that TCP cannot, and why is it built on UDP?
- [ ] Why can a UDP service return "connection refused" even though UDP has no connections?

### 3.4 DNS & Host Services
- [ ] Walk through every server contacted when resolving a name that isn't cached, from the stub resolver to the authoritative server.
- [ ] What does the TTL on a DNS record really control, and why is "DNS propagation" mostly a caching story?
- [ ] Why can't you put a CNAME at a zone apex?
- [ ] What does `dig +trace` do differently from a normal `dig`?
- [ ] How do search domains and `ndots` change what a short hostname resolves to?
- [ ] What are the four steps of DHCP, and what happens when a lease expires?
- [ ] Why does a clock that is wrong by a few minutes break TLS and Kerberos? **[SEC]**

### 3.5 SSH, HTTP & TLS
- [ ] What does the SSH host key protect against, and what does "trust on first use" mean? **[SEC]**
- [ ] Explain local, remote and dynamic port forwarding with one concrete use for each.
- [ ] Why is agent forwarding to an untrusted host risky?
- [ ] What changed between HTTP/1.1, HTTP/2 and HTTP/3 and what problem did each fix? **[PERF]**
- [ ] What is the difference between a 502, 503 and 504, and which component is usually at fault?
- [ ] Why is `Cache-Control` more reliable than guessing about caching?
- [ ] Describe the TLS 1.3 handshake step by step; what does the client verify about the server's certificate? **[SEC]**
- [ ] What is forward secrecy, and what attack does it make useless?
- [ ] How does a client decide to trust a certificate chain, and where is the trust root stored on Linux?
- [ ] What is the difference between a CA-signed certificate and a self-signed one in a real deployment?
- [ ] What breaks when a certificate's SAN doesn't match the hostname, even if the CN does?

### 3.6 NAT, Load Balancing & VPNs
- [ ] How does PAT let hundreds of private hosts share one public IP, and what state does the NAT device keep?
- [ ] What breaks when two ends are both behind NAT, and how do STUN/TURN help?
- [ ] When would you choose a layer 4 load balancer over layer 7, and vice versa?
- [ ] What problem does consistent hashing solve compared with plain `hash mod N`? **[DS/ALGO]**
- [ ] What is the difference between TLS termination and passthrough, and what do you lose with passthrough?
- [ ] How does WireGuard decide where to send a packet using AllowedIPs?
- [ ] Why does tunnelling reduce the effective MTU, and what symptoms does that produce?

### 3.7 Tie-Back Questions
- [ ] Which Module 3 concepts (file descriptors, signals, processes) reappear when you open a socket?
- [ ] How do the kernel memory and OOM ideas from Module 4 relate to TCP receive and send buffers?
- [ ] Which pieces of Module 2 (capabilities, sudo, SELinux/AppArmor) control who can bind to a port?

---

## 4. Capstone Checklist
- [ ] Designed and verified a VLSM plan for five subnets
- [ ] Wrote a bitwise CIDR-membership check and compared with a library
- [ ] Captured and annotated a full `curl` request: ARP, DNS, TCP handshake, HTTP, teardown
- [ ] Traced DNS delegation with `dig +trace` and observed caching with a local resolver
- [ ] Produced ESTABLISHED, TIME_WAIT and CLOSE_WAIT connections on purpose and explained each
- [ ] Computed a bandwidth-delay product and the window size it requires
- [ ] Built a private CA, issued a SAN certificate, verified it with curl and openssl
- [ ] Configured key-only SSH with a bastion and all three kinds of port forwarding
- [ ] Built an nginx/HAProxy layer 7 load balancer with health checks and tested failover
- [ ] Brought up a WireGuard tunnel and verified it with tcpdump
- [ ] Wrote the complete "type a URL and press Enter" explanation
- [ ] One-paragraph summary, in your own words: "When I run `curl https://example.com`, list every protocol and every address lookup that happens, in order, and what each one achieves."

---

## 5. Portability Note
This file is self-contained and reusable: upload it into any fresh Claude conversation that has a topic-map teaching skill installed and ask it to teach Module 6A from this file, one section at a time, to reproduce this curriculum with consistent depth regardless of prior chat history.
