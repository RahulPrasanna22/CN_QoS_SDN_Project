from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink


class QoSTopology(Topo):
    def build(self):
        s1 = self.addSwitch('s1')
        h1 = self.addHost('h1', ip='10.0.0.1/24')
        h2 = self.addHost('h2', ip='10.0.0.2/24')
        h3 = self.addHost('h3', ip='10.0.0.3/24')
        self.addLink(h1, s1, bw=10, delay='5ms', cls=TCLink)
        self.addLink(h2, s1, bw=10, delay='5ms', cls=TCLink)
        self.addLink(h3, s1, bw=10, delay='5ms', cls=TCLink)


def run():
    topo = QoSTopology()
    net = Mininet(
        topo=topo,
        controller=RemoteController('c0', ip='127.0.0.1', port=6633),
        link=TCLink
    )
    net.start()
    info("\n*** Topology started. Hosts: h1=10.0.0.1, h2=10.0.0.2, h3=10.0.0.3\n")
    CLI(net)
    net.stop()


if __name__ == '__main__':
    setLogLevel('info')
    run()

