// The client container has no network. This process gives the client one
// address for the model on 127.0.0.1, and sends each connection to the
// socket of the relay, which phase0.py mounts at /relay/sock. RELAY_PORT
// names another port than 8080.
const net = require("node:net");

net.createServer((client) => {
  const relay = net.connect("/relay/sock");
  client.pipe(relay).pipe(client);
  client.on("error", () => relay.destroy());
  relay.on("error", () => client.destroy());
}).listen(Number(process.env.RELAY_PORT || 8080), "127.0.0.1");
