// Loaded only in the disposable Next process. Reject outgoing sockets.
const net = require("node:net");
const dns = require("node:dns");

function loopback(host) {
  return host === "127.0.0.1" || host === "::1" || host === "localhost";
}

const originalConnect = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  const first = args[0];
  const options = first && typeof first === "object" ? first : null;
  const host = options?.host ?? options?.hostname ?? (typeof args[1] === "string" ? args[1] : "localhost");
  if (options?.path || loopback(host)) return originalConnect.apply(this, args);
  throw new Error("FIN_E2E_EXTERNAL_NETWORK_BLOCKED");
};

const originalLookup = dns.lookup;
dns.lookup = function (hostname, ...rest) {
  if (!loopback(hostname)) throw new Error("FIN_E2E_EXTERNAL_DNS_BLOCKED");
  return originalLookup.call(this, hostname, ...rest);
};
