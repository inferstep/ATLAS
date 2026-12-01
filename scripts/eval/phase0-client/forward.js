// The client container has no network. This process gives the client one
// address for the model, 127.0.0.1:8080, and sends each connection to the
// socket of the relay, which phase0.py mounts at /relay/sock.
const net = require("node:net");

net.createServer((client) => {
  const relay = net.connect("/relay/sock");
  client.pipe(relay).pipe(client);
  client.on("error", () => relay.destroy());
  relay.on("error", () => client.destroy());
}).listen(8080, "127.0.0.1");
