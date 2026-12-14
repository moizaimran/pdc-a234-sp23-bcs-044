"""Part-II: Bully leader election over XML-RPC.
Run 5 copies:  python node.py --id 0 ... python node.py --id 4
Each node listens on 127.0.0.1:(9000+id). Hosts can be changed in PEERS for a real LAN."""
import argparse, threading, time, datetime, http.client, xmlrpc.client, os
from xmlrpc.server import SimpleXMLRPCServer
from socketserver import ThreadingMixIn

N_NODES = 5
BASE_PORT = 9000
PEERS = {i: ("127.0.0.1", BASE_PORT + i) for i in range(N_NODES)}
HEARTBEAT_EVERY = 1.0      # seconds between heartbeats
MAX_MISSES = 3             # missed heartbeats before starting an election
RPC_TIMEOUT = 0.8          # seconds to wait for any single RPC
COORD_WAIT = 3.0           # how long to wait for COORDINATOR after a higher node answered OK
LOG_FILE = os.environ.get("ELECTION_LOG", "election_log.txt")

class TimeoutTransport(xmlrpc.client.Transport):
    def make_connection(self, host):
        return http.client.HTTPConnection(host, timeout=RPC_TIMEOUT)

class ThreadedServer(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True

class Node:
    def __init__(self, nid):
        self.id = nid
        self.leader = None
        self.lock = threading.Lock()
        self.in_election = False
        self.got_ok = threading.Event()
        self.got_coord = threading.Event()

    # ---------- logging ----------
    def log(self, msg):
        ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"{ts} node{self.id}: {msg}"
        print(line, flush=True)
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")

    def call(self, peer, method, *args):
        host, port = PEERS[peer]
        proxy = xmlrpc.client.ServerProxy(f"http://{host}:{port}", transport=TimeoutTransport(), allow_none=True)
        return getattr(proxy, method)(*args)

    # ---------- RPC handlers (messages received) ----------
    def rpc_heartbeat(self, sender):
        return self.id == self.leader

    def rpc_election(self, sender):
        self.log(f"RECV ELECTION from node{sender} -> SEND OK to node{sender}")
        if self.leader == self.id:          # already leader: just re-announce to the sender
            threading.Thread(target=self.announce_to, args=(sender,), daemon=True).start()
            return "OK"
        threading.Thread(target=self.start_election, args=(f"ELECTION from node{sender}",), daemon=True).start()
        return "OK"

    def rpc_coordinator(self, leader):
        self.log(f"RECV COORDINATOR from node{leader} (new leader = node{leader})")
        with self.lock:
            self.leader = leader
            self.in_election = False
        self.got_coord.set()
        return True

    # ---------- Bully algorithm ----------
    def start_election(self, reason):
        with self.lock:
            if self.in_election:
                return
            self.in_election = True
            self.leader = None
        self.got_ok.clear(); self.got_coord.clear()
        self.log(f"START ELECTION (reason: {reason})")
        for peer in range(self.id + 1, N_NODES):
            self.log(f"SEND ELECTION to node{peer}")
            try:
                if self.call(peer, "election", self.id) == "OK":
                    self.log(f"RECV OK from node{peer}")
                    self.got_ok.set()
            except Exception:
                self.log(f"no reply from node{peer} (down)")
        if not self.got_ok.is_set():
            self.become_leader()
            return
        # A higher node took over; wait for its COORDINATOR message
        if not self.got_coord.wait(COORD_WAIT):
            with self.lock:
                self.in_election = False
            self.start_election("no COORDINATOR received after OK")

    def announce_to(self, peer):
        try:
            self.call(peer, "coordinator", self.id)
            self.log(f"SEND COORDINATOR to node{peer}")
        except Exception:
            pass

    def become_leader(self):
        with self.lock:
            self.leader = self.id
            self.in_election = False
        self.log("DECLARE SELF LEADER")
        for peer in range(N_NODES):
            if peer == self.id:
                continue
            try:
                self.call(peer, "coordinator", self.id)
                self.log(f"SEND COORDINATOR to node{peer}")
            except Exception:
                self.log(f"SEND COORDINATOR to node{peer} failed (down)")

    # ---------- heartbeat / failure detector ----------
    def heartbeat_loop(self):
        misses = 0
        time.sleep(1.0 + 0.2 * self.id)        # let peers come up
        if self.leader is None:
            self.start_election("startup")
        while True:
            time.sleep(HEARTBEAT_EVERY)
            leader = self.leader
            if leader is None or leader == self.id or self.in_election:
                misses = 0
                continue
            try:
                self.call(leader, "heartbeat", self.id)
                misses = 0
            except Exception:
                misses += 1
                self.log(f"missed heartbeat from leader node{leader} ({misses}/{MAX_MISSES})")
                if misses >= MAX_MISSES:
                    misses = 0
                    self.log(f"LEADER node{leader} DETECTED AS FAILED")
                    threading.Thread(target=self.start_election, args=(f"leader node{leader} failed",), daemon=True).start()

    def serve(self):
        host, port = PEERS[self.id]
        server = ThreadedServer((host, port), logRequests=False, allow_none=True)
        server.register_function(self.rpc_heartbeat, "heartbeat")
        server.register_function(self.rpc_election, "election")
        server.register_function(self.rpc_coordinator, "coordinator")
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
        self.log(f"UP on {host}:{port}")
        server.serve_forever()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, required=True)
    Node(ap.parse_args().id).serve()
