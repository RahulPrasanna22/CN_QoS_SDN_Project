"""
Simple QoS Priority Controller (POX)
=====================================
Assigns priority levels to traffic types:
  - ICMP (ping)  → HIGH priority  (queue 1)
  - TCP port 80  → LOW  priority  (queue 2)
  - All others   → MEDIUM priority (queue 0 / default)

Measures: flow rule installation, packet_in events, latency via ping.
"""

from pox.core import core
from pox.lib.util import dpid_to_str
import pox.openflow.libopenflow_01 as of
from pox.lib.packet.ethernet import ethernet
from pox.lib.packet.ipv4 import ipv4
from pox.lib.packet.icmp import icmp
from pox.lib.packet.tcp import tcp

log = core.getLogger()

# Priority levels (higher number = higher priority in OpenFlow)
PRIORITY_HIGH   = 300   # ICMP
PRIORITY_MEDIUM = 200   # Default / unknown
PRIORITY_LOW    = 100   # HTTP (TCP port 80)

# Idle timeout for installed flow rules (seconds)
FLOW_IDLE_TIMEOUT = 30
FLOW_HARD_TIMEOUT = 60


class QoSController(object):

    def __init__(self, connection):
        self.connection = connection
        self.mac_to_port = {}   # MAC learning table
        connection.addListeners(self)
        log.info("QoS Controller connected to switch %s", dpid_to_str(connection.dpid))
        self._install_default_rules()

    def _install_default_rules(self):
        """
        Pre-install static QoS priority rules for known traffic types.
        These sit at higher priority than the learning-switch rules.
        """
        # Rule 1: HIGH priority for ICMP (ping traffic)
        msg = of.ofp_flow_mod()
        msg.match.dl_type = 0x0800     # IPv4
        msg.match.nw_proto = 1         # ICMP protocol number
        msg.priority = PRIORITY_HIGH
        msg.idle_timeout = 0           # permanent
        msg.hard_timeout = 0
        # No output action here — forwarding handled by learning switch rules
        # This rule just marks/prioritises; real queuing needs OVS queue config
        log.info("[QoS] Installed HIGH priority rule for ICMP")
        self.connection.send(msg)

        # Rule 2: LOW priority for HTTP (TCP port 80)
        msg = of.ofp_flow_mod()
        msg.match.dl_type = 0x0800
        msg.match.nw_proto = 6         # TCP
        msg.match.tp_dst = 80
        msg.priority = PRIORITY_LOW
        msg.idle_timeout = 0
        msg.hard_timeout = 0
        log.info("[QoS] Installed LOW priority rule for TCP port 80 (HTTP)")
        self.connection.send(msg)

    def _get_priority(self, packet):
        """Inspect packet and return the appropriate QoS priority."""
        ip_pkt = packet.find('ipv4')
        if ip_pkt:
            if ip_pkt.protocol == ipv4.ICMP_PROTOCOL:
                return PRIORITY_HIGH, "ICMP (HIGH)"
            tcp_pkt = packet.find('tcp')
            if tcp_pkt:
                if tcp_pkt.dstport == 80 or tcp_pkt.srcport == 80:
                    return PRIORITY_LOW, "HTTP TCP-80 (LOW)"
                return PRIORITY_MEDIUM, "TCP (MEDIUM)"
        return PRIORITY_MEDIUM, "Other (MEDIUM)"

    def _handle_PacketIn(self, event):
        packet = event.parsed
        if not packet.parsed:
            log.warning("Ignoring incomplete packet")
            return

        in_port = event.port
        dpid = event.connection.dpid

        # MAC learning
        self.mac_to_port[packet.src] = in_port

        priority, traffic_type = self._get_priority(packet)

        # Determine output port
        if packet.dst in self.mac_to_port:
            out_port = self.mac_to_port[packet.dst]
        else:
            out_port = of.OFPP_FLOOD

        # Install a flow rule (only for unicast, not floods)
        if out_port != of.OFPP_FLOOD:
            msg = of.ofp_flow_mod()
            msg.match = of.ofp_match.from_packet(packet, in_port)
            msg.idle_timeout = FLOW_IDLE_TIMEOUT
            msg.hard_timeout = FLOW_HARD_TIMEOUT
            msg.priority = priority
            msg.actions.append(of.ofp_action_output(port=out_port))
            msg.data = event.ofp
            self.connection.send(msg)
            log.info("[FLOW INSTALLED] %s → port %d | Traffic: %s | Priority: %d",
                     dpid_to_str(dpid), out_port, traffic_type, priority)
        else:
            # Flood for unknown destinations
            msg = of.ofp_packet_out()
            msg.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))
            msg.data = event.ofp
            msg.in_port = in_port
            self.connection.send(msg)
            log.info("[FLOOD] %s | Traffic: %s | Priority: %d",
                     dpid_to_str(dpid), traffic_type, priority)


class QoSLaunch(object):
    """Launches QoSController for every new switch connection."""

    def __init__(self):
        core.openflow.addListenerByName("ConnectionUp", self._handle_ConnectionUp)

    def _handle_ConnectionUp(self, event):
        QoSController(event.connection)


def launch():
    log.info("Starting Simple QoS Priority Controller...")
    QoSLaunch()
