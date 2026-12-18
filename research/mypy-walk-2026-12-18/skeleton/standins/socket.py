from __future__ import annotations
# probe stand-in: throwing stub, not an implementation

AF_ALG: int = 38

AF_APPLETALK: int = 5

AF_ASH: int = 18

AF_ATMPVC: int = 8

AF_ATMSVC: int = 20

AF_AX25: int = 3

AF_BRIDGE: int = 7

AF_CAN: int = 29

AF_DECnet: int = 12

AF_ECONET: int = 19

AF_INET: int = 2

AF_INET6: int = 10

AF_IPX: int = 4

AF_IRDA: int = 23

AF_KEY: int = 15

AF_LLC: int = 26

AF_NETBEUI: int = 13

AF_NETLINK: int = 16

AF_NETROM: int = 6

AF_PACKET: int = 17

AF_PPPOX: int = 24

AF_RDS: int = 21

AF_ROSE: int = 11

AF_ROUTE: int = 16

AF_SECURITY: int = 14

AF_SNA: int = 22

AF_TIPC: int = 30

AF_UNIX: int = 1

AF_UNSPEC: int = 0

AF_VSOCK: int = 40

AF_WANPIPE: int = 25

AF_X25: int = 9

AI_ADDRCONFIG: int = 32

AI_ALL: int = 16

AI_CANONNAME: int = 2

AI_NUMERICHOST: int = 4

AI_NUMERICSERV: int = 1024

AI_PASSIVE: int = 1

AI_V4MAPPED: int = 8

ALG_OP_DECRYPT: int = 0

ALG_OP_ENCRYPT: int = 1

ALG_OP_SIGN: int = 2

ALG_OP_VERIFY: int = 3

ALG_SET_AEAD_ASSOCLEN: int = 4

ALG_SET_AEAD_AUTHSIZE: int = 5

ALG_SET_IV: int = 2

ALG_SET_KEY: int = 1

ALG_SET_OP: int = 3

ALG_SET_PUBKEY: int = 6

class AddressFamily:
    pass

class AddressInfo:
    pass

CAN_BCM: int = 2

CAN_BCM_CAN_FD_FRAME: int = 2048

CAN_BCM_RX_ANNOUNCE_RESUME: int = 256

CAN_BCM_RX_CHANGED: int = 12

CAN_BCM_RX_CHECK_DLC: int = 64

CAN_BCM_RX_DELETE: int = 6

CAN_BCM_RX_FILTER_ID: int = 32

CAN_BCM_RX_NO_AUTOTIMER: int = 128

CAN_BCM_RX_READ: int = 7

CAN_BCM_RX_RTR_FRAME: int = 1024

CAN_BCM_RX_SETUP: int = 5

CAN_BCM_RX_STATUS: int = 10

CAN_BCM_RX_TIMEOUT: int = 11

CAN_BCM_SETTIMER: int = 1

CAN_BCM_STARTTIMER: int = 2

CAN_BCM_TX_ANNOUNCE: int = 8

CAN_BCM_TX_COUNTEVT: int = 4

CAN_BCM_TX_CP_CAN_ID: int = 16

CAN_BCM_TX_DELETE: int = 2

CAN_BCM_TX_EXPIRED: int = 9

CAN_BCM_TX_READ: int = 3

CAN_BCM_TX_RESET_MULTI_IDX: int = 512

CAN_BCM_TX_SEND: int = 4

CAN_BCM_TX_SETUP: int = 1

CAN_BCM_TX_STATUS: int = 8

CAN_EFF_FLAG: int = 2147483648

CAN_EFF_MASK: int = 536870911

CAN_ERR_FLAG: int = 536870912

CAN_ERR_MASK: int = 536870911

CAN_ISOTP: int = 6

CAN_J1939: int = 7

CAN_RAW: int = 1

CAN_RAW_ERR_FILTER: int = 2

CAN_RAW_FD_FRAMES: int = 5

CAN_RAW_FILTER: int = 1

CAN_RAW_JOIN_FILTERS: int = 6

CAN_RAW_LOOPBACK: int = 3

CAN_RAW_RECV_OWN_MSGS: int = 4

CAN_RTR_FLAG: int = 1073741824

CAN_SFF_MASK: int = 2047

def CMSG_LEN(*args, **kwargs):
    raise NotImplementedError('socket.CMSG_LEN')

def CMSG_SPACE(*args, **kwargs):
    raise NotImplementedError('socket.CMSG_SPACE')

EAGAIN: int = 11

EAI_ADDRFAMILY: int = -9

EAI_AGAIN: int = -3

EAI_BADFLAGS: int = -1

EAI_FAIL: int = -4

EAI_FAMILY: int = -6

EAI_MEMORY: int = -10

EAI_NODATA: int = -5

EAI_NONAME: int = -2

EAI_OVERFLOW: int = -12

EAI_SERVICE: int = -8

EAI_SOCKTYPE: int = -7

EAI_SYSTEM: int = -11

EBADF: int = 9

ETHERTYPE_ARP: int = 2054

ETHERTYPE_IP: int = 2048

ETHERTYPE_IPV6: int = 34525

ETHERTYPE_VLAN: int = 33024

ETH_P_ALL: int = 3

EWOULDBLOCK: int = 11

INADDR_ALLHOSTS_GROUP: int = 3758096385

INADDR_ANY: int = 0

INADDR_BROADCAST: int = 4294967295

INADDR_LOOPBACK: int = 2130706433

INADDR_MAX_LOCAL_GROUP: int = 3758096639

INADDR_NONE: int = 4294967295

INADDR_UNSPEC_GROUP: int = 3758096384

IOCTL_VM_SOCKETS_GET_LOCAL_CID: int = 1977

IPPORT_RESERVED: int = 1024

IPPORT_USERRESERVED: int = 5000

IPPROTO_AH: int = 51

IPPROTO_DSTOPTS: int = 60

IPPROTO_EGP: int = 8

IPPROTO_ESP: int = 50

IPPROTO_FRAGMENT: int = 44

IPPROTO_GRE: int = 47

IPPROTO_HOPOPTS: int = 0

IPPROTO_ICMP: int = 1

IPPROTO_ICMPV6: int = 58

IPPROTO_IDP: int = 22

IPPROTO_IGMP: int = 2

IPPROTO_IP: int = 0

IPPROTO_IPIP: int = 4

IPPROTO_IPV6: int = 41

IPPROTO_NONE: int = 59

IPPROTO_PIM: int = 103

IPPROTO_PUP: int = 12

IPPROTO_RAW: int = 255

IPPROTO_ROUTING: int = 43

IPPROTO_RSVP: int = 46

IPPROTO_SCTP: int = 132

IPPROTO_TCP: int = 6

IPPROTO_TP: int = 29

IPPROTO_UDP: int = 17

IPPROTO_UDPLITE: int = 136

IPV6_CHECKSUM: int = 7

IPV6_DSTOPTS: int = 59

IPV6_HOPLIMIT: int = 52

IPV6_HOPOPTS: int = 54

IPV6_JOIN_GROUP: int = 20

IPV6_LEAVE_GROUP: int = 21

IPV6_MULTICAST_HOPS: int = 18

IPV6_MULTICAST_IF: int = 17

IPV6_MULTICAST_LOOP: int = 19

IPV6_NEXTHOP: int = 9

IPV6_PKTINFO: int = 50

IPV6_RECVDSTOPTS: int = 58

IPV6_RECVHOPLIMIT: int = 51

IPV6_RECVHOPOPTS: int = 53

IPV6_RECVPKTINFO: int = 49

IPV6_RECVRTHDR: int = 56

IPV6_RECVTCLASS: int = 66

IPV6_RTHDR: int = 57

IPV6_RTHDRDSTOPTS: int = 55

IPV6_RTHDR_TYPE_0: int = 0

IPV6_TCLASS: int = 67

IPV6_UNICAST_HOPS: int = 16

IPV6_V6ONLY: int = 26

IP_ADD_MEMBERSHIP: int = 35

IP_ADD_SOURCE_MEMBERSHIP: int = 39

IP_BLOCK_SOURCE: int = 38

IP_DEFAULT_MULTICAST_LOOP: int = 1

IP_DEFAULT_MULTICAST_TTL: int = 1

IP_DROP_MEMBERSHIP: int = 36

IP_DROP_SOURCE_MEMBERSHIP: int = 40

IP_HDRINCL: int = 3

IP_MAX_MEMBERSHIPS: int = 20

IP_MULTICAST_IF: int = 32

IP_MULTICAST_LOOP: int = 34

IP_MULTICAST_TTL: int = 33

IP_OPTIONS: int = 4

IP_PKTINFO: int = 8

IP_RECVOPTS: int = 6

IP_RECVRETOPTS: int = 7

IP_RECVTOS: int = 13

IP_RETOPTS: int = 7

IP_TOS: int = 1

IP_TRANSPARENT: int = 19

IP_TTL: int = 2

IP_UNBLOCK_SOURCE: int = 37

class IntEnum:
    pass

class IntFlag:
    pass

J1939_EE_INFO_NONE: int = 0

J1939_EE_INFO_TX_ABORT: int = 1

J1939_FILTER_MAX: int = 512

J1939_IDLE_ADDR: int = 254

J1939_MAX_UNICAST_ADDR: int = 253

J1939_NLA_BYTES_ACKED: int = 1

J1939_NLA_PAD: int = 0

J1939_NO_ADDR: int = 255

J1939_NO_NAME: int = 0

J1939_NO_PGN: int = 262144

J1939_PGN_ADDRESS_CLAIMED: int = 60928

J1939_PGN_ADDRESS_COMMANDED: int = 65240

J1939_PGN_MAX: int = 262143

J1939_PGN_PDU1_MAX: int = 261888

J1939_PGN_REQUEST: int = 59904

MSG_CMSG_CLOEXEC: int = 1073741824

MSG_CONFIRM: int = 2048

MSG_CTRUNC: int = 8

MSG_DONTROUTE: int = 4

MSG_DONTWAIT: int = 64

MSG_EOR: int = 128

MSG_ERRQUEUE: int = 8192

MSG_FASTOPEN: int = 536870912

MSG_MORE: int = 32768

MSG_NOSIGNAL: int = 16384

MSG_OOB: int = 1

MSG_PEEK: int = 2

MSG_TRUNC: int = 32

MSG_WAITALL: int = 256

class MsgFlag:
    pass

NETLINK_CRYPTO: int = 21

NETLINK_DNRTMSG: int = 14

NETLINK_FIREWALL: int = 3

NETLINK_IP6_FW: int = 13

NETLINK_NFLOG: int = 5

NETLINK_ROUTE: int = 0

NETLINK_USERSOCK: int = 2

NETLINK_XFRM: int = 6

NI_DGRAM: int = 16

NI_IDN: int = 32

NI_MAXHOST: int = 1025

NI_MAXSERV: int = 32

NI_NAMEREQD: int = 8

NI_NOFQDN: int = 4

NI_NUMERICHOST: int = 1

NI_NUMERICSERV: int = 2

PACKET_BROADCAST: int = 1

PACKET_FASTROUTE: int = 6

PACKET_HOST: int = 0

PACKET_LOOPBACK: int = 5

PACKET_MULTICAST: int = 2

PACKET_OTHERHOST: int = 3

PACKET_OUTGOING: int = 4

PF_CAN: int = 29

PF_PACKET: int = 17

PF_RDS: int = 21

SCM_CREDENTIALS: int = 2

SCM_J1939_DEST_ADDR: int = 1

SCM_J1939_DEST_NAME: int = 2

SCM_J1939_ERRQUEUE: int = 4

SCM_J1939_PRIO: int = 3

SCM_RIGHTS: int = 1

SHUT_RD: int = 0

SHUT_RDWR: int = 2

SHUT_WR: int = 1

SOCK_CLOEXEC: int = 524288

SOCK_DGRAM: int = 2

SOCK_NONBLOCK: int = 2048

SOCK_RAW: int = 3

SOCK_RDM: int = 4

SOCK_SEQPACKET: int = 5

SOCK_STREAM: int = 1

SOL_ALG: int = 279

SOL_CAN_BASE: int = 100

SOL_CAN_RAW: int = 101

SOL_IP: int = 0

SOL_SOCKET: int = 1

SOL_TCP: int = 6

SOL_TIPC: int = 271

SOL_UDP: int = 17

SOMAXCONN: int = 128

SO_ACCEPTCONN: int = 30

SO_BINDTODEVICE: int = 25

SO_BINDTOIFINDEX: int = 62

SO_BROADCAST: int = 6

SO_DEBUG: int = 1

SO_DOMAIN: int = 39

SO_DONTROUTE: int = 5

SO_ERROR: int = 4

SO_INCOMING_CPU: int = 49

SO_J1939_ERRQUEUE: int = 4

SO_J1939_FILTER: int = 1

SO_J1939_PROMISC: int = 2

SO_J1939_SEND_PRIO: int = 3

SO_KEEPALIVE: int = 9

SO_LINGER: int = 13

SO_MARK: int = 36

SO_OOBINLINE: int = 10

SO_PASSCRED: int = 16

SO_PASSSEC: int = 34

SO_PEERCRED: int = 17

SO_PEERSEC: int = 31

SO_PRIORITY: int = 12

SO_PROTOCOL: int = 38

SO_RCVBUF: int = 8

SO_RCVLOWAT: int = 18

SO_RCVTIMEO: int = 20

SO_REUSEADDR: int = 2

SO_REUSEPORT: int = 15

SO_SNDBUF: int = 7

SO_SNDLOWAT: int = 19

SO_SNDTIMEO: int = 21

SO_TYPE: int = 3

SO_VM_SOCKETS_BUFFER_MAX_SIZE: int = 2

SO_VM_SOCKETS_BUFFER_MIN_SIZE: int = 1

SO_VM_SOCKETS_BUFFER_SIZE: int = 0

class SocketIO:
    pass

class SocketKind:
    pass

class SocketType:
    pass

TCP_CONGESTION: int = 13

TCP_CORK: int = 3

TCP_DEFER_ACCEPT: int = 9

TCP_FASTOPEN: int = 23

TCP_INFO: int = 11

TCP_KEEPCNT: int = 6

TCP_KEEPIDLE: int = 4

TCP_KEEPINTVL: int = 5

TCP_LINGER2: int = 8

TCP_MAXSEG: int = 2

TCP_MD5SIG: int = 14

TCP_NODELAY: int = 1

TCP_QUEUE_SEQ: int = 21

TCP_QUICKACK: int = 12

TCP_REPAIR: int = 19

TCP_REPAIR_OPTIONS: int = 22

TCP_REPAIR_QUEUE: int = 20

TCP_SYNCNT: int = 7

TCP_THIN_DUPACK: int = 17

TCP_THIN_LINEAR_TIMEOUTS: int = 16

TCP_TIMESTAMP: int = 24

TCP_USER_TIMEOUT: int = 18

TCP_WINDOW_CLAMP: int = 10

TIPC_ADDR_ID: int = 3

TIPC_ADDR_NAME: int = 2

TIPC_ADDR_NAMESEQ: int = 1

TIPC_CFG_SRV: int = 0

TIPC_CLUSTER_SCOPE: int = 2

TIPC_CONN_TIMEOUT: int = 130

TIPC_CRITICAL_IMPORTANCE: int = 3

TIPC_DEST_DROPPABLE: int = 129

TIPC_HIGH_IMPORTANCE: int = 2

TIPC_IMPORTANCE: int = 127

TIPC_LOW_IMPORTANCE: int = 0

TIPC_MEDIUM_IMPORTANCE: int = 1

TIPC_NODE_SCOPE: int = 3

TIPC_PUBLISHED: int = 1

TIPC_SRC_DROPPABLE: int = 128

TIPC_SUBSCR_TIMEOUT: int = 3

TIPC_SUB_CANCEL: int = 4

TIPC_SUB_PORTS: int = 1

TIPC_SUB_SERVICE: int = 2

TIPC_TOP_SRV: int = 1

TIPC_WAIT_FOREVER: int = -1

TIPC_WITHDRAWN: int = 2

TIPC_ZONE_SCOPE: int = 1

UDPLITE_RECV_CSCOV: int = 11

UDPLITE_SEND_CSCOV: int = 10

VMADDR_CID_ANY: int = 4294967295

VMADDR_CID_HOST: int = 2

VMADDR_PORT_ANY: int = 4294967295

VM_SOCKETS_INVALID_VERSION: int = 4294967295

class _GiveupOnSendfile(Exception):
    pass

_LOCALHOST: str = '127.0.0.1'

_LOCALHOST_V6: str = '::1'

def _fallback_socketpair(*args, **kwargs):
    raise NotImplementedError('socket._fallback_socketpair')

def _intenum_converter(*args, **kwargs):
    raise NotImplementedError('socket._intenum_converter')

def close(*args, **kwargs):
    raise NotImplementedError('socket.close')

def create_connection(*args, **kwargs):
    raise NotImplementedError('socket.create_connection')

def create_server(*args, **kwargs):
    raise NotImplementedError('socket.create_server')

def dup(*args, **kwargs):
    raise NotImplementedError('socket.dup')

class error(Exception):
    pass

def fromfd(*args, **kwargs):
    raise NotImplementedError('socket.fromfd')

class gaierror(Exception):
    pass

def getaddrinfo(*args, **kwargs):
    raise NotImplementedError('socket.getaddrinfo')

def getdefaulttimeout(*args, **kwargs):
    raise NotImplementedError('socket.getdefaulttimeout')

def getfqdn(*args, **kwargs):
    raise NotImplementedError('socket.getfqdn')

def gethostbyaddr(*args, **kwargs):
    raise NotImplementedError('socket.gethostbyaddr')

def gethostbyname(*args, **kwargs):
    raise NotImplementedError('socket.gethostbyname')

def gethostbyname_ex(*args, **kwargs):
    raise NotImplementedError('socket.gethostbyname_ex')

def gethostname(*args, **kwargs):
    raise NotImplementedError('socket.gethostname')

def getnameinfo(*args, **kwargs):
    raise NotImplementedError('socket.getnameinfo')

def getprotobyname(*args, **kwargs):
    raise NotImplementedError('socket.getprotobyname')

def getservbyname(*args, **kwargs):
    raise NotImplementedError('socket.getservbyname')

def getservbyport(*args, **kwargs):
    raise NotImplementedError('socket.getservbyport')

def has_dualstack_ipv6(*args, **kwargs):
    raise NotImplementedError('socket.has_dualstack_ipv6')

has_ipv6: bool = True

class herror(Exception):
    pass

def htonl(*args, **kwargs):
    raise NotImplementedError('socket.htonl')

def htons(*args, **kwargs):
    raise NotImplementedError('socket.htons')

def if_indextoname(*args, **kwargs):
    raise NotImplementedError('socket.if_indextoname')

def if_nameindex(*args, **kwargs):
    raise NotImplementedError('socket.if_nameindex')

def if_nametoindex(*args, **kwargs):
    raise NotImplementedError('socket.if_nametoindex')

def inet_aton(*args, **kwargs):
    raise NotImplementedError('socket.inet_aton')

def inet_ntoa(*args, **kwargs):
    raise NotImplementedError('socket.inet_ntoa')

def inet_ntop(*args, **kwargs):
    raise NotImplementedError('socket.inet_ntop')

def inet_pton(*args, **kwargs):
    raise NotImplementedError('socket.inet_pton')

def ntohl(*args, **kwargs):
    raise NotImplementedError('socket.ntohl')

def ntohs(*args, **kwargs):
    raise NotImplementedError('socket.ntohs')

def recv_fds(*args, **kwargs):
    raise NotImplementedError('socket.recv_fds')

def send_fds(*args, **kwargs):
    raise NotImplementedError('socket.send_fds')

def setdefaulttimeout(*args, **kwargs):
    raise NotImplementedError('socket.setdefaulttimeout')

def sethostname(*args, **kwargs):
    raise NotImplementedError('socket.sethostname')

class socket:
    def __init__(self, family: int = -1, type: int = -1) -> None:
        raise NotImplementedError('socket.socket')

    def recv(self, size: int) -> bytes:
        raise NotImplementedError('socket.recv')

    def sendall(self, data: bytes) -> None:
        raise NotImplementedError('socket.sendall')

    def close(self) -> None:
        raise NotImplementedError('socket.close')

    def setsockopt(self, level: int, optname: int, value: int) -> None:
        raise NotImplementedError('socket.setsockopt')

    def settimeout(self, value: float | None) -> None:
        raise NotImplementedError('socket.settimeout')

    def connect(self, address: str) -> None:
        raise NotImplementedError('socket.connect')

    def bind(self, address: str) -> None:
        raise NotImplementedError('socket.bind')

    def listen(self, backlog: int) -> None:
        raise NotImplementedError('socket.listen')

    def accept(self) -> tuple[socket, str]:
        raise NotImplementedError('socket.accept')

    def getsockname(self) -> str:
        raise NotImplementedError('socket.getsockname')

def socketpair(*args, **kwargs):
    raise NotImplementedError('socket.socketpair')

class timeout(Exception):
    pass
