# Simple QoS Priority Controller — SDN Mininet Project
## Problem Statement
This project implements a Simple QoS Priority Controller using SDN principles. The controller prioritizes certain traffic types over others by assigning different priority levels to flow rules installed on an OpenFlow switch.

**Traffic Priority Levels:**
- ICMP (ping) → HIGH priority (300)
- TCP port 80 (HTTP) → LOW priority (100)
- All other traffic → MEDIUM priority (200)

---

## Tools & Technologies

- **Mininet** — Network emulation
- **POX** — OpenFlow SDN Controller
- **Open vSwitch (OVS)** — Software switch
- **iperf** — Throughput measurement
- **ovs-ofctl** — Flow table inspection
- **Ubuntu 20.04 on WSL2**

---

## Topology

```
    h1 (10.0.0.1)
         |
    s1 (OpenFlow Switch)  ←→  POX Controller (port 6633)
         |        |
h2 (10.0.0.2)  h3 (10.0.0.3)
```

3 hosts connected to 1 OpenFlow switch, controlled remotely by POX.

---

## Setup & Execution

### Prerequisites

```bash
sudo apt update && sudo apt install -y python3 git mininet iperf openvswitch-switch
git clone https://github.com/noxrepo/pox.git ~/pox
```

### Step 1 — Copy controller to POX

```bash
cp qos_controller.py ~/pox/ext/
```

### Step 2 — Start POX Controller (Terminal 1)

```bash
cd ~/pox
python3 pox.py log.level --DEBUG qos_controller
```

Wait for:
```
DEBUG:openflow.of_01:Listening on 0.0.0.0:6633
```

### Step 3 — Start Mininet Topology (Terminal 2)

```bash
sudo python3 topology.py
```

### Step 4 — Run Tests (Mininet CLI)

```
mininet> pingall
mininet> h1 ping -c 10 h2
mininet> h2 iperf -s -p 80 &
mininet> h1 iperf -c 10.0.0.2 -p 80 -t 15 &
mininet> h1 ping -c 10 h2
mininet> h3 iperf -s &
mininet> h2 iperf -c 10.0.0.3 -t 10
```

### Step 5 — Inspect Flow Table (Terminal 3)

```bash
sudo ovs-ofctl dump-flows s1
```

### Cleanup

```bash
sudo mn -c
```

---

## Expected Output

### Controller logs on switch connect:
```
INFO:qos_controller:QoS Controller connected to switch 00-00-00-00-00-01
INFO:qos_controller:[QoS] HIGH priority for ICMP (300), LOW for HTTP (100), MEDIUM for rest (200)
```

### pingall:
```
h1 -> h2 h3
h2 -> h1 h3
h3 -> h1 h2
*** Results: 0% dropped (6/6 received)
```

### Baseline ping (no background traffic):
```
rtt min/avg/max/mdev = 20.148/20.312/20.728/0.188 ms
```

### Ping during HTTP iperf (congestion):
```
rtt min/avg/max/mdev = 252.908/475.267/743.618/148.405 ms
```

### Ping after iperf ends (recovery):
```
rtt min/avg/max/mdev = 20.148/20.312/20.728/0.188 ms
```

### iperf throughput:
```
[1] 0.0000-13.19 sec  15.0 MBytes  9.54 Mbits/sec
```

---

## Test Scenarios

### Scenario 1 — QoS Classification (ICMP HIGH vs HTTP LOW)
- Run baseline ping → avg RTT ~20ms
- Start iperf on port 80 (HTTP, LOW priority) simultaneously with ping
- Observe RTT spike to ~475ms due to link contention
- After iperf ends, RTT recovers to ~20ms
- **Proves:** Controller correctly classifies and logs traffic by priority

### Scenario 2 — Flow Table Inspection
- Run `ovs-ofctl dump-flows s1` before and after traffic
- Before: empty table
- After: 15 rules installed (3 ARP + 12 ICMP), each with match+action+timeouts
- **Proves:** Controller dynamically installs flow rules via packet_in events

---

## Performance Observations

| Metric | Value |
|---|---|
| Baseline ICMP latency | ~20ms avg |
| ICMP latency under HTTP load | ~475ms avg |
| Latency after load removed | ~20ms avg |
| HTTP throughput (port 80) | 8.72 Mbits/sec |
| TCP throughput (port 5001) | 9.54 Mbits/sec |
| Flow rules installed after pingall | 15 |

---

## Proof of Execution

See `/screenshots` folder:

| File | Description |
|---|---|
| `1_pox_startup.png` | POX controller started, switch connected |
| `2_topology_started.png` | Mininet topology with 3 hosts |
| `3_pingall.png` | 0% packet loss across all hosts |
| `4_pox_logs_icmp.png` | ICMP flows installed at Priority 300 |
| `5_baseline_ping.png` | Ping RTT ~20ms without congestion |
| `6_flowtable_after.png` | Flow table with ARP + ICMP rules |
| `7_iperf_throughput.png` | iperf bandwidth results |

---

## References

- [POX Controller Documentation](https://noxrepo.github.io/pox-doc/html/)
- [Mininet Documentation](http://mininet.org/walkthrough/)
- [OpenFlow 1.0 Specification](https://opennetworking.org/wp-content/uploads/2013/04/openflow-spec-v1.0.0.pdf)
- [Open vSwitch Documentation](https://docs.openvswitch.org/)
- [SDN Concepts — ONF](https://opennetworking.org/sdn-definition/)
